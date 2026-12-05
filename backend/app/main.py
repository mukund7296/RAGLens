import asyncio
import json
import time
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import config, db, tracing
from .ingest import chunk_text, extract_text
from .llm import friendly_error, stream_answer
from .retrieval import retrieve
from .scoring import score_answer
from .store import Store

app = FastAPI(title="RAGLens")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

store: Store
_tasks: set = set()
_score_gate = asyncio.Semaphore(1)  # score one answer at a time so scoring never floods the free-tier limit


@app.on_event("startup")
def startup() -> None:
    global store
    db.init()
    store = Store(f"{config.DATA_DIR}/chroma")


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


class AskBody(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


@app.get("/api/health")
def health():
    return {"ok": True, "provider": config.PROVIDER, "gen_model": config.GEN_MODEL, "judge_model": config.JUDGE_MODEL,
            "reranker": config.USE_RERANKER, "langfuse": tracing.ENABLED}


@app.post("/api/documents")
async def upload(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "File is larger than 20 MB.")
    text = extract_text(file.filename, data)
    chunks = chunk_text(text)
    if not chunks:
        raise HTTPException(422, "No readable text found in this file.")
    n = await asyncio.to_thread(store.add_document, file.filename, chunks)
    return {"name": file.filename, "chunks": n}


@app.get("/api/documents")
def documents():
    return store.list_documents()


@app.delete("/api/documents/{name}")
def delete_document(name: str):
    store.delete_document(name)
    return {"deleted": name}


async def _score_in_background(tx: dict) -> None:
    try:
        async with _score_gate:
            scores, tokens = await score_answer(tx["question"], tx["answer"], tx["sources"])
        db.set_scores(tx["id"], scores, tokens)
        await asyncio.to_thread(tracing.log_transaction, tx, scores)
    except Exception as e:
        db.set_scores(tx["id"], {"error": {"score": None, "reason": str(e)}}, 0, status="error")


@app.post("/api/ask")
async def ask(body: AskBody):
    tx_id = uuid.uuid4().hex[:12]

    async def events():
        t0 = time.perf_counter()
        try:
            r = await asyncio.to_thread(retrieve, store, body.question)
            timings = dict(r["timings"], embed_cache_hit=r["embed_cache_hit"], reranked=r["reranked"])
            timings["retrieval_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            yield sse("meta", {"id": tx_id, "sources": r["sources"], "timings": timings})

            usage: dict = {}
            answer = ""
            if not r["sources"]:
                answer = "No documents are indexed yet. Upload a document first."
                yield sse("token", {"t": answer})
            else:
                g0, first = time.perf_counter(), None
                async for tok in stream_answer(body.question, r["sources"], usage):
                    if first is None:
                        first = time.perf_counter()
                        timings["ttft_ms"] = round((first - g0) * 1000, 1)
                    answer += tok
                    yield sse("token", {"t": tok})
                timings["generation_ms"] = round((time.perf_counter() - g0) * 1000, 1)
            timings["total_ms"] = round((time.perf_counter() - t0) * 1000, 1)

            tx = {"id": tx_id, "question": body.question, "answer": answer,
                  "sources": r["sources"], "timings": timings, "usage": usage}
            db.insert(tx)
            task = asyncio.create_task(_score_in_background(tx))
            _tasks.add(task)
            task.add_done_callback(_tasks.discard)
            yield sse("done", {"id": tx_id, "timings": timings, "usage": usage})
        except Exception as e:
            yield sse("error", {"message": friendly_error(e)})

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/transactions")
def transactions(limit: int = 100):
    return db.recent(min(limit, 500))


@app.get("/api/transactions/{tx_id}")
def transaction(tx_id: str):
    tx = db.get(tx_id)
    if not tx:
        raise HTTPException(404, "Transaction not found.")
    return tx


@app.get("/api/stats")
def stats():
    return db.stats()

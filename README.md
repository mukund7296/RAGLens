# RAGLens

A RAG question-answering app that scores every answer live (faithfulness, answer relevance,
context precision, citation accuracy, safety) and shows where the time went.

## Run it

Backend (terminal 1):
```
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # put your key in .env, then: export $(grep -v '^#' .env | xargs)
uvicorn app.main:app --reload --port 8000
```
Frontend (terminal 2):
```
cd frontend
npm install
npm run dev                 # http://localhost:5173
```
Upload a PDF or text file, ask a question. The answer streams first; scores fill in a few seconds later.
The first start downloads Chroma's small default embedding model.

Free option: set `RAGLENS_PROVIDER=gemini` and `GEMINI_API_KEY` (key from aistudio.google.com). Use `anthropic` for Claude.

## How it works
1. Sentence-aware chunking, stored in ChromaDB (vectors) and an in-memory BM25 index (keywords).
2. Hybrid retrieval: vector top 20 + BM25 top 20, merged by Reciprocal Rank Fusion, optional cross-encoder rerank
   (`RAGLENS_RERANKER=1`, needs `pip install sentence-transformers`), top 5 go to the LLM.
3. The answer streams with `[n]` citations. Per-stage timings are recorded.
4. A background task asks a cheaper judge model to score the answer; results are saved to SQLite and polled by the UI.
5. If `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` are set, each answer and its scores are sent to Langfuse.

## Test
```
cd backend && python -m pytest
```

## Honest limits of this first version
- Scores come from an LLM judge: treat them as estimates, and spot-check them against your own judgement.
- Context recall and answer correctness need reference answers, so they belong to the experiments page (next step), not live scoring.
- Not yet tested end to end against live Claude or Langfuse. The unit tests cover chunking, fusion, context precision and safety checks.
  Check `tracing.py` against your installed Langfuse SDK version.
- Model names are set in `.env`; change them if your account uses different ones. The Gemini path is checked for imports only, not against the live API.
- Token counts are shown, not prices, because prices change.

## Next
Experiments page (test set + side-by-side configs), judge calibration with human labels, semantic cache, Docker.

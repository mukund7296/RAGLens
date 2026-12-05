import re
import threading
from collections import Counter

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from rank_bm25 import BM25Okapi

_TOKEN = re.compile(r"\w+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class Store:
    def __init__(self, path: str):
        self.client = chromadb.PersistentClient(path=path)
        self.col = self.client.get_or_create_collection("chunks", metadata={"hnsw:space": "cosine"})
        self.embed_fn = DefaultEmbeddingFunction()
        self._lock = threading.Lock()
        self._bm25 = None
        self._rows: list[dict] = []
        self._qcache: dict[str, list[float]] = {}

    # ---- writes -------------------------------------------------------
    def add_document(self, name: str, chunks: list[str]) -> int:
        self.delete_document(name)
        if not chunks:
            return 0
        embs = self.embed_fn(chunks)
        self.col.upsert(
            ids=[f"{name}::{i}" for i in range(len(chunks))],
            documents=chunks,
            embeddings=[[float(x) for x in e] for e in embs],
            metadatas=[{"doc": name, "chunk": i} for i in range(len(chunks))],
        )
        self._bm25 = None
        return len(chunks)

    def delete_document(self, name: str) -> None:
        self.col.delete(where={"doc": name})
        self._bm25 = None

    def list_documents(self) -> list[dict]:
        data = self.col.get(include=["metadatas"])
        counts = Counter(m["doc"] for m in data["metadatas"])
        return [{"name": n, "chunks": c} for n, c in sorted(counts.items())]

    # ---- reads --------------------------------------------------------
    def embed_query(self, q: str) -> tuple[list[float], bool]:
        if q in self._qcache:
            return self._qcache[q], True
        vec = [float(x) for x in self.embed_fn([q])[0]]
        if len(self._qcache) > 500:
            self._qcache.clear()
        self._qcache[q] = vec
        return vec, False

    def vector_search(self, vec: list[float], k: int) -> list[dict]:
        n = self.col.count()
        if n == 0:
            return []
        res = self.col.query(
            query_embeddings=[vec], n_results=min(k, n),
            include=["documents", "metadatas", "distances"],
        )
        out = []
        for i, cid in enumerate(res["ids"][0]):
            out.append({
                "id": cid, "text": res["documents"][0][i],
                "doc": res["metadatas"][0][i]["doc"], "chunk": res["metadatas"][0][i]["chunk"],
                "vector_score": round(1 - res["distances"][0][i], 4),
            })
        return out

    def _ensure_bm25(self) -> None:
        with self._lock:
            if self._bm25 is not None:
                return
            data = self.col.get(include=["documents", "metadatas"])
            self._rows = [
                {"id": i, "text": d, "doc": m["doc"], "chunk": m["chunk"]}
                for i, d, m in zip(data["ids"], data["documents"], data["metadatas"])
            ]
            self._bm25 = BM25Okapi([tokenize(r["text"]) for r in self._rows]) if self._rows else None

    def bm25_search(self, query: str, k: int) -> list[dict]:
        self._ensure_bm25()
        if not self._bm25:
            return []
        scores = self._bm25.get_scores(tokenize(query))
        top = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [dict(self._rows[i], bm25_score=round(float(scores[i]), 4)) for i in top if scores[i] > 0]

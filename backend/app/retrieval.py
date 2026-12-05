import time

from . import config

_reranker = None


def rrf(result_lists: list[list[dict]], k: int = 60) -> list[dict]:
    """Reciprocal Rank Fusion: merge ranked lists without tuning score scales."""
    scores: dict[str, float] = {}
    items: dict[str, dict] = {}
    for lst in result_lists:
        for rank, item in enumerate(lst):
            scores[item["id"]] = scores.get(item["id"], 0.0) + 1.0 / (k + rank + 1)
            items.setdefault(item["id"], {}).update(item)
    ranked = sorted(scores, key=scores.get, reverse=True)
    return [dict(items[i], rrf_score=round(scores[i], 5)) for i in ranked]


def _rerank(query: str, candidates: list[dict]) -> list[dict]:
    global _reranker
    if _reranker is None:
        from sentence_transformers import CrossEncoder  # optional dependency
        _reranker = CrossEncoder(config.RERANK_MODEL)
    scores = _reranker.predict([(query, c["text"]) for c in candidates])
    for c, s in zip(candidates, scores):
        c["rerank_score"] = round(float(s), 4)
    return sorted(candidates, key=lambda c: c["rerank_score"], reverse=True)


def retrieve(store, query: str) -> dict:
    """Hybrid retrieval. Returns sources plus a per-stage timing breakdown (ms)."""
    t = {}
    s = time.perf_counter()
    vec, cache_hit = store.embed_query(query)
    t["embed_ms"] = round((time.perf_counter() - s) * 1000, 1)

    s = time.perf_counter()
    vec_hits = store.vector_search(vec, config.FETCH_K)
    t["vector_ms"] = round((time.perf_counter() - s) * 1000, 1)

    s = time.perf_counter()
    kw_hits = store.bm25_search(query, config.FETCH_K)
    t["bm25_ms"] = round((time.perf_counter() - s) * 1000, 1)

    fused = rrf([vec_hits, kw_hits])

    s = time.perf_counter()
    reranked = False
    if config.USE_RERANKER and fused:
        try:
            fused = _rerank(query, fused[: config.FETCH_K])
            reranked = True
        except Exception as e:  # missing dependency etc.: fall back to RRF order
            print(f"[raglens] reranker unavailable, using RRF order: {e}")
    t["rerank_ms"] = round((time.perf_counter() - s) * 1000, 1)

    sources = fused[: config.FINAL_K]
    for i, src in enumerate(sources, 1):
        src["n"] = i
    return {"sources": sources, "timings": t, "embed_cache_hit": cache_hit, "reranked": reranked}

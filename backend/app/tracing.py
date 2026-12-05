"""Optional Langfuse tracing. Does nothing unless LANGFUSE_* env vars are set.
Written for the Langfuse Python SDK v3; check names against your installed version."""
import os

ENABLED = bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def log_transaction(tx: dict, scores: dict) -> None:
    if not ENABLED:
        return
    try:
        from langfuse import get_client

        lf = get_client()
        with lf.start_as_current_span(name="rag-answer", input=tx["question"]) as span:
            span.update(output=tx["answer"], metadata={
                "timings": tx["timings"], "usage": tx["usage"],
                "sources": [s["id"] for s in tx["sources"]],
            })
            trace_id = lf.get_current_trace_id()
        for name, s in scores.items():
            if s.get("score") is not None:
                lf.create_score(trace_id=trace_id, name=name, value=float(s["score"]), comment=s.get("reason", ""))
        lf.flush()
    except Exception as e:
        print(f"[raglens] langfuse logging failed: {e}")

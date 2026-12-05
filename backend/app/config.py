import os

PROVIDER = os.getenv("RAGLENS_PROVIDER", "anthropic").lower()   # "anthropic" or "gemini"
_DEFAULTS = {
    "anthropic": ("claude-sonnet-5-5", "claude-haiku-5-5"),
    "gemini": ("gemini-3.5-flash", "gemini-3.5-flash"),
}
if PROVIDER not in _DEFAULTS:
    raise SystemExit(f"RAGLENS_PROVIDER must be 'anthropic' or 'gemini', got '{PROVIDER}'")

GEN_MODEL = os.getenv("RAGLENS_GEN_MODEL", _DEFAULTS[PROVIDER][0])
JUDGE_MODEL = os.getenv("RAGLENS_JUDGE_MODEL", _DEFAULTS[PROVIDER][1])
DATA_DIR = os.getenv("RAGLENS_DATA_DIR", "./data")
USE_RERANKER = os.getenv("RAGLENS_RERANKER", "0") == "1"
RERANK_MODEL = os.getenv("RAGLENS_RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
FETCH_K = int(os.getenv("RAGLENS_FETCH_K", "20"))   # candidates per retriever
FINAL_K = int(os.getenv("RAGLENS_FINAL_K", "5"))    # chunks sent to the LLM

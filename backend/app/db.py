import json
import os
import sqlite3
import threading
import time

from . import config

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None
JSON_COLS = ("sources", "timings", "scores", "usage")


def init() -> None:
    global _conn
    os.makedirs(config.DATA_DIR, exist_ok=True)
    _conn = sqlite3.connect(os.path.join(config.DATA_DIR, "raglens.db"), check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    _conn.execute("""CREATE TABLE IF NOT EXISTS tx (
        id TEXT PRIMARY KEY, ts REAL, question TEXT, answer TEXT,
        sources TEXT, timings TEXT, scores TEXT, usage TEXT, status TEXT)""")
    _conn.commit()


def _row(r: sqlite3.Row) -> dict:
    d = dict(r)
    for c in JSON_COLS:
        d[c] = json.loads(d[c]) if d[c] else None
    return d


def insert(tx: dict) -> None:
    with _lock:
        _conn.execute(
            "INSERT OR REPLACE INTO tx VALUES (?,?,?,?,?,?,?,?,?)",
            (tx["id"], time.time(), tx["question"], tx["answer"], json.dumps(tx["sources"]),
             json.dumps(tx["timings"]), None, json.dumps(tx["usage"]), "scoring"),
        )
        _conn.commit()


def set_scores(tx_id: str, scores: dict, judge_tokens: int, status: str = "done") -> None:
    with _lock:
        row = _conn.execute("SELECT usage FROM tx WHERE id=?", (tx_id,)).fetchone()
        usage = json.loads(row["usage"]) if row and row["usage"] else {}
        usage["judge_tokens"] = judge_tokens
        _conn.execute("UPDATE tx SET scores=?, usage=?, status=? WHERE id=?",
                      (json.dumps(scores), json.dumps(usage), status, tx_id))
        _conn.commit()


def get(tx_id: str) -> dict | None:
    with _lock:
        r = _conn.execute("SELECT * FROM tx WHERE id=?", (tx_id,)).fetchone()
    return _row(r) if r else None


def recent(limit: int = 100) -> list[dict]:
    with _lock:
        rows = _conn.execute("SELECT * FROM tx ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
    return [_row(r) for r in rows]


def stats() -> dict:
    txs = [t for t in recent(1000) if t["scores"]]
    out = {"count": len(recent(100000)), "scored": len(txs), "averages": {}}
    for m in ("faithfulness", "relevance", "context_precision", "citation_accuracy", "safety"):
        vals = [t["scores"][m]["score"] for t in txs if t["scores"].get(m, {}).get("score") is not None]
        out["averages"][m] = round(sum(vals) / len(vals), 2) if vals else None
    totals = [t["timings"].get("total_ms") for t in txs if t["timings"].get("total_ms")]
    out["avg_total_ms"] = round(sum(totals) / len(totals)) if totals else None
    return out

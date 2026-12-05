import io
import re

from pypdf import PdfReader

_SENT = re.compile(r"(?<=[.!?])\s+")


def extract_text(filename: str, data: bytes) -> str:
    if filename.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    return data.decode("utf-8", errors="ignore")


def chunk_text(text: str, max_chars: int = 800, overlap_sents: int = 1) -> list[str]:
    """Sentence-aware chunks: never cut mid-sentence, repeat the last
    sentence(s) of a chunk at the start of the next one for context."""
    text = re.sub(r"\s+", " ", text).strip()
    sents = [s.strip() for s in _SENT.split(text) if s.strip()]
    chunks, cur, size = [], [], 0
    for s in sents:
        if cur and size + len(s) > max_chars:
            chunks.append(" ".join(cur))
            cur = cur[-overlap_sents:] if overlap_sents else []
            size = sum(len(x) + 1 for x in cur)
        cur.append(s)
        size += len(s) + 1
    if cur:
        chunks.append(" ".join(cur))
    return chunks

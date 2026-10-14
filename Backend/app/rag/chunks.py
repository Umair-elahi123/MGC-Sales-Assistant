from __future__ import annotations

import re
from functools import lru_cache

from Backend.app.config import DOC_NAMES, DOCS_DIR


def _split_sections(text: str) -> list[tuple[str, str]]:
    parts = re.split(r"(?m)^## ", text)
    out: list[tuple[str, str]] = []
    preamble = parts[0].strip()
    if preamble:
        # title / intro before first ##
        first = preamble.split("\n", 1)
        title = first[0].lstrip("# ").strip() or "Overview"
        body = first[1].strip() if len(first) > 1 else preamble
        out.append((title, body))
    for part in parts[1:]:
        lines = part.split("\n", 1)
        section = lines[0].strip()
        body = lines[1].strip() if len(lines) > 1 else ""
        out.append((section, body))
    return out


@lru_cache(maxsize=1)
def load_chunks() -> list[dict]:
    chunks: list[dict] = []
    for fname, document in DOC_NAMES.items():
        path = DOCS_DIR / fname
        text = path.read_text(encoding="utf-8")
        for section, body in _split_sections(text):
            chunks.append(
                {
                    "doc_id": fname,
                    "document": document,
                    "section": section,
                    "text": body,
                }
            )
    return chunks

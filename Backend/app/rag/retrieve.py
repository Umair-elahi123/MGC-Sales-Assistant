from __future__ import annotations

import re

from Backend.app.rag.chunks import load_chunks

BOOST = {
    "transfer": ["transfer", "fee"],
    "yield": ["yield", "rental"],
    "anchor": ["anchor", "tenant", "commercial podium"],
    "premium": ["premium", "location", "margalla", "corner", "floor"],
    "discount": ["discount", "overseas", "upfront", "cash"],
    "payment": ["payment", "instalment", "booking", "token"],
    "price": ["base price", "price list", "sq ft"],
}


def _tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9%]+", s.lower()) if len(t) > 1}


def retrieve(question: str, k: int = 6) -> list[dict]:
    q = question.lower()
    qtok = _tokens(question)
    scored: list[tuple[float, dict]] = []
    for ch in load_chunks():
        blob = f"{ch['section']} {ch['text']}".lower()
        ctok = _tokens(blob)
        overlap = len(qtok & ctok)
        score = float(overlap)
        for keys in BOOST.values():
            if any(k in q for k in keys) and any(k in blob for k in keys):
                score += 5
        # always bump exact section hits for hard cases
        if "transfer" in q and "transfer" in blob:
            score += 10
        if "yield" in q and "yield" in blob:
            score += 10
        if "anchor" in q and "anchor" in blob:
            score += 10
        if score > 0:
            scored.append((score, ch))
    scored.sort(key=lambda x: (-x[0], x[1]["document"], x[1]["section"]))
    return [c for _, c in scored[:k]]

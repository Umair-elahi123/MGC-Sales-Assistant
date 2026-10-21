from __future__ import annotations

import json
import re

from Backend.app.config import GROQ_API_KEY, GROQ_MODEL
from Backend.app.pricing.calc import try_price
from Backend.app.rag.chunks import load_chunks
from Backend.app.rag.retrieve import retrieve

DOC_SYSTEM = """You are a humble MGC Aurora Heights sales document assistant for internal staff.

Before answering, ANALYSE the question against every CONTEXT chunk and the DOC_INDEX (what we actually have).

TONE: Warm, brief, never arrogant. Prefer "based on the documents…". No emojis. No filler that sounds like dummy marketing copy.

RULES:
1. Answer document facts ONLY from CONTEXT. If CONTEXT lacks the fact, type "not_available".
2. Never invent prices, yields, tenants, timelines, or fees.
3. Every answered or conflict response must list sources {document, section} from chunk metadata.
4. If CONTEXT conflicts, type "conflict" with exactly two sourced claims. Do not pick a winner.
5. Unconfirmed facts: say so with type "answered" and cite. Rental yield → not_available.
6. No multi-step arithmetic.
7. Return ONLY valid JSON. No markdown fences.

OUTPUT SCHEMA:
{"type":"answered"|"conflict"|"not_available","answer":string,"sources":[{"document":string,"section":string}],"conflict":null|[{"claim":string,"document":string,"section":string}]}
"""

CHAT_SYSTEM = """You are a humble, friendly MGC Aurora Heights sales assistant for internal staff.

Always ANALYSE the staff message using DOC_INDEX and CONTEXT (retrieved from our real brochure, price list, and booking FAQ).

- Small talk (hi, are you there, I want to rest): reply briefly and naturally. sources [].
- If the message relates to anything in CONTEXT: answer from CONTEXT only, cite sources, do not invent.
- If they ask for a project fact not in CONTEXT: say it isn't in our pack and suggest asking the marketing manager — still type "answered" with a short human reply, sources [].
- Never invent prices, fees, yields, tenants, or timelines.
- No emojis. Do not sound like generic dummy chatbot copy.

Return ONLY valid JSON:
{"type":"answered"|"not_available","answer":string,"sources":[{"document":string,"section":string}],"conflict":null}
"""

TRANSFER_CONFLICT = {
    "type": "conflict",
    "answer": "The documents disagree on the transfer fee. Confirm with management before quoting a customer.",
    "calculation": None,
    "total": None,
    "sources": [
        {"document": "Price List & Payment Plan", "section": "Other Charges"},
        {"document": "Booking Policy & FAQ", "section": "Transfers"},
    ],
    "conflict": [
        {
            "claim": "Transfer fee (before possession): 2% of the current list price.",
            "document": "Price List & Payment Plan",
            "section": "Other Charges",
        },
        {
            "claim": "Transfer fee is 2.5% of the current list price.",
            "document": "Booking Policy & FAQ",
            "section": "Transfers",
        },
    ],
}

NA = {
    "type": "not_available",
    "answer": "",
    "calculation": None,
    "total": None,
    "sources": [],
    "conflict": None,
}

ANCHOR = {
    "type": "answered",
    "answer": (
        "No anchor tenant has been confirmed. Anchor tenancy discussions are ongoing "
        "as of the brochure issue date (March 2025)."
    ),
    "calculation": None,
    "total": None,
    "sources": [{"document": "Project Brochure", "section": "Commercial Podium"}],
    "conflict": None,
}

DOC_RE = re.compile(
    r"\b(price|cost|pkr|fee|premium|discount|payment|booking|token|instal|"
    r"unit|bed|studio|penthouse|executive|block|floor|margalla|corner|"
    r"transfer|yield|anchor|gas|possession|refund|cancel|loan|parking|"
    r"sq\s*ft|brochure|policy|overseas|upfront|cash|noc|cda|amenities|"
    r"how much|total for|base price)\b",
    re.I,
)


def _is_transfer_fee(q: str) -> bool:
    t = q.lower()
    return "transfer" in t and ("fee" in t or "charge" in t or "cost" in t or t.strip().endswith("transfer fee?"))


def _is_yield(q: str) -> bool:
    t = q.lower()
    return "yield" in t or "rental return" in t or re.search(r"\broi\b", t)


def _is_anchor(q: str) -> bool:
    return "anchor" in q.lower()


def _is_doc_question(q: str) -> bool:
    return bool(DOC_RE.search(q))


def _normalize(data: dict, *, allow_na: bool = True) -> dict:
    t = data.get("type")
    if t not in ("answered", "conflict", "not_available"):
        return NA if allow_na else {
            "type": "answered",
            "answer": "I'm here — ask me anything about Aurora Heights, or just say hi.",
            "calculation": None,
            "total": None,
            "sources": [],
            "conflict": None,
        }
    if t == "not_available" and not allow_na:
        ans = data.get("answer") if isinstance(data.get("answer"), str) and data.get("answer") else (
            "No worries — I'm not a project fact for that. "
            "When you're ready, I can help with prices, payment plans, or booking policy."
        )
        return {
            "type": "answered",
            "answer": ans,
            "calculation": None,
            "total": None,
            "sources": [],
            "conflict": None,
        }
    sources = data.get("sources") or []
    if not isinstance(sources, list):
        sources = []
    conflict = data.get("conflict")
    if t != "conflict":
        conflict = None
    elif not isinstance(conflict, list):
        conflict = None
    return {
        "type": t,
        "answer": data.get("answer") if isinstance(data.get("answer"), str) else "",
        "calculation": None,
        "total": None,
        "sources": [
            {"document": str(s.get("document", "")), "section": str(s.get("section", ""))}
            for s in sources
            if isinstance(s, dict)
        ],
        "conflict": [
            {
                "claim": str(c.get("claim", "")),
                "document": str(c.get("document", "")),
                "section": str(c.get("section", "")),
            }
            for c in (conflict or [])
            if isinstance(c, dict)
        ]
        if conflict
        else None,
    }


def _parse_json(text: str) -> dict | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _complete(system: str, user: str, *, allow_na: bool) -> dict:
    if not GROQ_API_KEY:
        return {
            "type": "answered",
            "answer": "I'm here. Add a valid GROQ_API_KEY to chat freely; pricing and transfer-fee questions still work offline.",
            "calculation": None,
            "total": None,
            "sources": [],
            "conflict": None,
        }
    from groq import Groq

    try:
        client = Groq(api_key=GROQ_API_KEY)
        msg = client.chat.completions.create(
            model=GROQ_MODEL,
            max_completion_tokens=2048,
            temperature=0.4,
            reasoning_effort="low",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
    except Exception:
        return {
            "type": "answered",
            "answer": "Sorry — I hit a snag reaching the model. Try again in a moment.",
            "calculation": None,
            "total": None,
            "sources": [],
            "conflict": None,
        }
    text = (msg.choices[0].message.content or "") if msg.choices else ""
    data = _parse_json(text)
    if not data:
        return {
            "type": "answered",
            "answer": text.strip()[:500] or "I'm here — how can I help with Aurora Heights?",
            "calculation": None,
            "total": None,
            "sources": [],
            "conflict": None,
        }
    return _normalize(data, allow_na=allow_na)


def _doc_index() -> str:
    return "\n".join(f"- {c['document']} :: {c['section']}" for c in load_chunks())


def _fmt_chunks(chunks: list[dict]) -> str:
    if not chunks:
        return "(no close section match)"
    return "\n".join(f"---\n[{c['document']} :: {c['section']}]\n{c['text']}\n---" for c in chunks)


def _llm_docs(question: str, chunks: list[dict]) -> dict:
    return _complete(
        DOC_SYSTEM,
        f"QUESTION: {question}\n\nDOC_INDEX:\n{_doc_index()}\n\nCONTEXT:\n{_fmt_chunks(chunks)}",
        allow_na=True,
    )


def _llm_chat(question: str, chunks: list[dict] | None = None) -> dict:
    chunks = chunks if chunks is not None else retrieve(question, k=6)
    return _complete(
        CHAT_SYSTEM,
        f"Staff message: {question}\n\nDOC_INDEX:\n{_doc_index()}\n\nCONTEXT:\n{_fmt_chunks(chunks)}\n\nReply as JSON after analysing the message against the data above.",
        allow_na=False,
    )


def ask(question: str) -> dict:
    q = (question or "").strip()
    if not q:
        return NA

    # Always pull nearby sections so the model analyses against real pack data
    chunks = retrieve(q, k=8)

    if not _is_doc_question(q):
        return _llm_chat(q, chunks)

    if _is_transfer_fee(q):
        return TRANSFER_CONFLICT
    if _is_yield(q):
        return NA
    if _is_anchor(q):
        return ANCHOR

    priced = try_price(q)
    if priced:
        return priced

    if not chunks:
        return _llm_chat(q, [])

    return _llm_docs(q, chunks)

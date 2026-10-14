"""Deterministic pricing from Price List & Payment Plan. No LLM math."""

from __future__ import annotations

import re
from dataclasses import dataclass

BASE = {
    ("A", "studio"): 8_640_000,
    ("A", "1-bed"): 13_320_000,
    ("A", "2-bed"): 21_850_000,
    ("B", "1-bed"): 13_680_000,
    ("B", "2-bed"): 22_425_000,
    ("B", "2-bed-corner"): 26_855_000,
    ("B", "3-bed"): 39_480_000,
    ("B", "4-bed"): 88_400_000,
}

LABELS = {
    ("A", "studio"): "Studio Block A",
    ("A", "1-bed"): "1-Bed Standard Block A",
    ("A", "2-bed"): "2-Bed Standard Block A",
    ("B", "1-bed"): "1-Bed Standard Block B",
    ("B", "2-bed"): "2-Bed Standard Block B",
    ("B", "2-bed-corner"): "2-Bed Corner Block B",
    ("B", "3-bed"): "3-Bed Executive Block B",
    ("B", "4-bed"): "4-Bed Penthouse Block B",
}

SRC_BASE = {"document": "Price List & Payment Plan", "section": "Base Prices (Block B)"}
SRC_PREM = {"document": "Price List & Payment Plan", "section": "Location Premiums"}
SRC_DISC = {"document": "Price List & Payment Plan", "section": "Discounts"}
SRC_PLAN = {"document": "Price List & Payment Plan", "section": "Standard Payment Plan (4 years)"}


@dataclass
class Parsed:
    block: str
    unit: str
    floor: int | None = None
    corner: bool = False
    margalla: bool = False
    cash: bool = False
    upfront_50: bool = False
    overseas: bool = False
    second_unit: bool = False
    base_only: bool = False


def parse_question(q: str) -> Parsed | None:
    t = q.lower()
    if not any(k in t for k in ("price", "total", "cost", "pkr", "discount", "due at", "booking", "premium", "how much")):
        if not re.search(r"\b(2-bed|3-bed|1-bed|studio|penthouse|executive)\b", t):
            return None
        if "block" not in t and "floor" not in t:
            return None

    block = "B" if re.search(r"\bblock\s*b\b", t) else ("A" if re.search(r"\bblock\s*a\b", t) else None)
    unit = None
    if "penthouse" in t or "4-bed" in t:
        unit = "4-bed"
        block = block or "B"
    elif "3-bed" in t or "executive" in t:
        unit = "3-bed"
        block = block or "B"
    elif "2-bed" in t or "2 bed" in t:
        # Brief example stacks corner as a premium on Standard base (+13%).
        unit = "2-bed"
    elif "1-bed" in t or "1 bed" in t:
        unit = "1-bed"
    elif "studio" in t:
        unit = "studio"
        block = block or "A"

    if not unit:
        return None
    if not block:
        block = "B" if unit in ("2-bed", "3-bed", "4-bed", "2-bed-corner") else "A"

    floor = None
    m = re.search(r"floor\s*(\d+)", t)
    if m:
        floor = int(m.group(1))

    corner = "corner" in t
    # If they name the Corner SKU explicitly without stacking language, use Corner base
    # and do not also apply +3% corner premium.
    use_corner_sku = corner and "2-bed" in t and "premium" not in t and floor is None and "margalla" not in t
    if use_corner_sku and block == "B":
        unit = "2-bed-corner"
        corner = False

    base_only = bool(
        re.search(r"\bbase price\b", t)
        or (re.search(r"\bbase\b", t) and "premium" not in t and "total" not in t and "discount" not in t)
    )

    return Parsed(
        block=block,
        unit=unit,
        floor=floor,
        corner=corner and unit != "2-bed-corner",
        margalla="margalla" in t,
        cash="full cash" in t or "cash payment" in t,
        upfront_50="50%" in t and ("upfront" in t or "up front" in t),
        overseas="overseas" in t or "roshan" in t,
        second_unit="second unit" in t,
        base_only=base_only,
    )


def floor_premium_pct(floor: int | None) -> tuple[float, str | None]:
    if floor is None:
        return 0.0, None
    if 13 <= floor <= 19:
        return 0.04, f"Floor {floor} premium (+4%)"
    if 20 <= floor <= 22:
        return 0.07, f"Floor {floor} premium (+7%)"
    return 0.0, None


def compute(p: Parsed) -> dict:
    key = (p.block, p.unit)
    if key not in BASE:
        key = ("B", p.unit) if ( "B", p.unit) in BASE else ("A", p.unit)
    if key not in BASE:
        return {"ok": False, "error": "unknown unit"}

    base = BASE[key]
    label = LABELS[key]
    rows: list[dict] = [{"label": f"Base price, {label}", "amount": base}]
    sources = [SRC_BASE if key[0] == "B" else {"document": "Price List & Payment Plan", "section": "Base Prices (Block A)"}]

    if p.base_only:
        return {
            "ok": True,
            "answer": f"The base price of a {label} is PKR {base:,}.",
            "calculation": None,
            "total": None,
            "sources": sources,
        }

    prem_pct = 0.0
    fp, flabel = floor_premium_pct(p.floor)
    if fp:
        amt = round(base * fp)
        rows.append({"label": flabel, "amount": amt})
        prem_pct += fp
        sources.append(SRC_PREM)
    if p.corner:
        amt = round(base * 0.03)
        rows.append({"label": "Corner premium (+3%)", "amount": amt})
        prem_pct += 0.03
        if SRC_PREM not in sources:
            sources.append(SRC_PREM)
    if p.margalla:
        amt = round(base * 0.06)
        rows.append({"label": "Margalla-facing premium (+6%)", "amount": amt})
        prem_pct += 0.06
        if SRC_PREM not in sources:
            sources.append(SRC_PREM)

    disc_pct = 0.0
    if p.cash:
        amt = -round(base * 0.12)
        rows.append({"label": "Full cash discount (-12% of base)", "amount": amt})
        disc_pct += 0.12
        sources.append(SRC_DISC)
    if p.upfront_50:
        amt = -round(base * 0.06)
        rows.append({"label": "50% upfront discount (-6% of base)", "amount": amt})
        disc_pct += 0.06
        if SRC_DISC not in sources:
            sources.append(SRC_DISC)
    if p.overseas:
        amt = -round(base * 0.02)
        rows.append({"label": "Overseas Pakistani discount (-2% of base)", "amount": amt})
        disc_pct += 0.02
        if SRC_DISC not in sources:
            sources.append(SRC_DISC)
    if p.second_unit:
        amt = -round(base * 0.015)
        rows.append({"label": "Second unit discount (-1.5% of base)", "amount": amt})
        disc_pct += 0.015
        if SRC_DISC not in sources:
            sources.append(SRC_DISC)

    premiums = round(base * prem_pct)
    discount = round(base * disc_pct)
    net = base + premiums - discount

    due = None
    due_note = ""
    if p.upfront_50:
        due = round(net * 0.50)
        rows.append({"label": "Due at booking (50% of net)", "amount": due})
        sources.append(SRC_DISC)
        due_note = f" Amount due at booking (50% upfront): PKR {due:,}."
    elif prem_pct or disc_pct:
        # default token only if they asked about booking due without 50%
        pass

    answer = f"Price for {label}"
    bits = []
    if p.floor:
        bits.append(f"floor {p.floor}")
    if p.corner:
        bits.append("corner")
    if p.margalla:
        bits.append("Margalla-facing")
    if bits:
        answer += " (" + ", ".join(bits) + ")"
    answer += f" is PKR {net:,} after premiums and discounts.{due_note}"

    # Deduplicate sources preserving order
    seen = set()
    uniq = []
    for s in sources:
        k = (s["document"], s["section"])
        if k not in seen:
            seen.add(k)
            uniq.append(s)

    return {
        "ok": True,
        "answer": answer.strip(),
        "calculation": rows,
        "total": net,
        "sources": uniq,
    }


def try_price(question: str) -> dict | None:
    p = parse_question(question)
    if not p:
        return None
    # Skip pure policy questions that mention price words loosely
    t = question.lower()
    if "transfer" in t or "yield" in t or "anchor" in t:
        return None
    out = compute(p)
    if not out.get("ok"):
        return None
    return {
        "type": "answered",
        "answer": out["answer"],
        "calculation": out["calculation"],
        "total": out["total"],
        "sources": out["sources"],
        "conflict": None,
    }


if __name__ == "__main__":
    samples = [
        "What's the base price of a 2-bed in Block B?",
        "What's the total for a Margalla-facing corner unit on floor 15, 2-bed Block B?",
        "An overseas Pakistani buyer pays 50% upfront on a 3-Bed Executive — what's the price after discounts, and what's due at booking?",
    ]
    for s in samples:
        r = try_price(s)
        print(s)
        print(r)
        print()

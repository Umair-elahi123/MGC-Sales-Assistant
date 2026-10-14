# MGC Sales Assistant — End-to-End Build Prompt

Copy everything below the line into Cursor / Claude. Attach or keep these paths in the workspace.

---

## ROLE

You are a senior Python engineer shipping a **90-minute take-home** for MGC Developments. Prefer the laziest solution that still passes the brief: few files, almost no comments, no frameworks beyond FastAPI + Anthropic + sklearn. Every line must be explainable on a call.

## NON-NEGOTIABLES

1. **Frontend is already built.** Do NOT redesign UI. Use and serve:
   `Frontend/index.html` (former v5). Set `MOCK_MODE = false`.
2. **Backend must match the frontend JSON contract exactly** (see API CONTRACT below). Wrong shape = broken UI.
3. **Claude does language + routing decisions. Python does all money math.** Never ask the LLM to multiply premiums or discounts.
4. **Ground every answer** in the three docs under `Backend/docs/`. Cite `document` + `section`. No source ⇒ wrong.
5. **Hard cases must pass** (brief grades these hardest):
   - Transfer fee → documents **disagree** (2% vs 2.5%) → `type: "conflict"`
   - Rental yield → not published → `type: "not_available"`
   - Anchor tenant → explicitly unconfirmed in brochure → answer that; do **not** invent an anchor
   - Pricing totals → deterministic Python; return `calculation` rows + `total`
6. Ignore the fake numbers inside the HTML mock answers — they are demo-only and **wrong** vs real docs.
7. No LangChain, no vector DB, no React, no auth, no Docker, no tests unless trivial.
8. Less code, less comments. Structure like a normal small service.

## WORKSPACE LAYOUT (create / keep exactly this)

```
MGC-Sales-Assistant/
├── README.md
├── BUILD_PROMPT.md          # this file (do not delete)
├── requirements.txt
├── .env.example             # ANTHROPIC_API_KEY=
├── .gitignore               # .env, __pycache__, artifacts/, .venv/
├── Frontend/
│   └── index.html           # EXISTING — only edit MOCK_MODE=false + LEAD_OPTIONS if needed
├── Backend/
│   ├── BRIEF.md             # assignment brief (reference)
│   ├── leads.csv
│   ├── docs/
│   │   ├── 01_mgc_aurora_heights_brochure.md
│   │   ├── 02_price_list_payment_plan.md
│   │   └── 03_booking_policy_faq.md
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py          # FastAPI: mount Frontend, /api/ask, /api/score
│   │   ├── config.py        # paths + ANTHROPIC_API_KEY + model name
│   │   ├── rag/
│   │   │   ├── chunks.py    # split each md by ## headings
│   │   │   ├── retrieve.py  # keyword / token overlap top-k
│   │   │   └── ask.py       # Claude call + JSON parse → UI shape
│   │   ├── pricing/
│   │   │   └── calc.py      # base + stacked % premiums + discounts + booking due
│   │   └── ml/
│   │       ├── train.py     # time split, train baseline, save joblib, print metrics
│   │       └── score.py     # load model, map UI lead → features → {score}
│   ├── sql/
│   │   ├── schema.sql
│   │   └── queries.sql
│   └── artifacts/           # model.joblib (gitignored ok; train creates it)
```

Serve static from repo `Frontend/`. Run app with cwd or path resolution so docs/leads resolve from `Backend/`.

## STACK

- Python 3.11+
- FastAPI + uvicorn
- `anthropic` SDK
- Model: **`claude-sonnet-4-5`** (temperature `0`). Fallback env `ANTHROPIC_MODEL`.
- pandas + scikit-learn + joblib
- SQLite dialect for SQL files (runnable in principle)

## API CONTRACT (Frontend/index.html)

### `POST /api/ask`

Request:

```json
{ "question": "string" }
```

Response — **exactly** one of these `type` values:

```json
{
  "type": "answered" | "conflict" | "not_available",
  "answer": "string",
  "calculation": [ { "label": "string", "amount": 123 } ] | null,
  "total": 123456 | null,
  "sources": [ { "document": "Price List & Payment Plan", "section": "Location Premiums" } ],
  "conflict": [
    { "claim": "...", "document": "...", "section": "..." },
    { "claim": "...", "document": "...", "section": "..." }
  ] | null
}
```

UI rules you must respect:

- `not_available` → UI shows fixed text *"This isn't in the documents. Ask the marketing manager."* — still return `type: "not_available"`; `answer` may be empty; `sources` usually `[]`.
- `conflict` → populate `conflict` with **two** claims + their sources; also set `answer` briefly stating disagreement; include `sources`.
- `answered` with pricing → fill `calculation` (line items; discounts negative) and `total` when you computed a total.
- `sources[].document` / `section` are shown as pills — use short human names matching real headings, e.g.
  - document: `Project Brochure` | `Price List & Payment Plan` | `Booking Policy & FAQ`
  - section: exact `##` heading text from the md file

### `POST /api/score`

Request (from `readLead()`):

```json
{
  "lead_source": "Facebook Ads",
  "city": "Islamabad",
  "budget_pkr": 25000000,
  "unit_type": "2-Bed",
  "overseas_pakistani": false,
  "contact_count": 2,
  "lead_created_date": "2025-09-01"
}
```

Response:

```json
{ "score": 0.0 }
```

`score` must be a float in `[0, 1]`.

Also: `GET /` serves `Frontend/index.html`. Enable CORS only if needed; prefer same-origin via FastAPI StaticFiles + mounting.

Update `LEAD_OPTIONS` in the HTML to real `leads.csv` values where they differ (sources, cities). Keep field **names** unchanged — they are the JSON keys.

## PART 1 — DOCUMENT ASSISTANT (Claude + Python)

### Retrieval (no embeddings)

1. On startup, load the three markdown files.
2. Split each file into chunks on `## ` headings. Each chunk: `{doc_id, document, section, text}`.
3. Retrieve top 4–8 chunks by simple token overlap / keyword score against the question. Always include chunks that match strong keywords: `transfer`, `yield`, `anchor`, `premium`, `discount`, `payment`, `booking`, unit types, block A/B.

### Router (Python, before or after Claude)

Detect intent with cheap rules (regex / keywords), not an agent framework:

| Intent | Action |
|--------|--------|
| `price_calc` | Parse unit/block/floor/corner/Margalla/discounts from question → `pricing.calc` → build `answered` + calculation + sources (no LLM math) |
| `conflict_transfer` | If question about transfer fee → return hardcoded `conflict` from the two known sections (optional tiny Claude paraphrase; numbers must stay 2% and 2.5%) |
| `not_in_docs` | yield / gas timeline invent / anything retrieve finds empty for factual ask → `not_available` |
| `grounded_qa` | Claude with retrieved chunks only |

You may let Claude classify intent into JSON **only if** pricing numbers still come from `calc.py`. Safer: keyword router in Python.

### Claude system prompt (use nearly verbatim)

```
You are MGC Aurora Heights sales document assistant for internal staff.

RULES:
1. Answer ONLY using CONTEXT chunks below. If CONTEXT lacks the fact, respond with type "not_available".
2. Never invent prices, yields, tenants, timelines, or fees.
3. Every answered or conflict response must list sources as {document, section} copied from chunk metadata.
4. If CONTEXT contains conflicting values for the same fact, type "conflict" with exactly two claims (claim A / claim B), each with its source. Do not pick a winner.
5. If a fact is explicitly unconfirmed / ongoing / "must not quote", say that clearly with type "answered" and cite the section (example: anchor tenant not confirmed; rental yield must go to marketing manager → prefer not_available for yield).
6. Do not perform multi-step arithmetic. If the user needs a computed total, say type "answered" with answer explaining that calculation is done by the pricing engine — OR (preferred) the host app will call the pricing engine and you will not be invoked.
7. Return ONLY valid JSON matching the schema. No markdown fences.

OUTPUT SCHEMA:
{
  "type": "answered" | "conflict" | "not_available",
  "answer": string,
  "sources": [{"document": string, "section": string}],
  "conflict": null | [{"claim": string, "document": string, "section": string}]
}
```

User message template:

```
QUESTION: {question}

CONTEXT:
---
[{document} :: {section}]
{text}
---
(repeat)
```

Parse JSON from the model. On parse failure → `not_available` or 500 with clear message. Temperature 0. Max tokens ~800.

### Pricing engine (`calc.py`) — source of truth from doc 02

Base prices (PKR):

**Block A:** Studio 8,640,000 | 1-Bed 13,320,000 | 2-Bed 21,850,000  

**Block B:** 1-Bed 13,680,000 | 2-Bed Standard 22,425,000 | 2-Bed Corner 26,855,000 | 3-Bed Executive 39,480,000 | 4-Bed Penthouse 88,400,000  

Location premiums (cumulative % of **base**):

- Floors 13–19: +4%
- Floors 20–22: +7%
- Corner: +3%
- Margalla-facing: +6%

Example (brief): Margalla-facing corner floor 15 → +4+3+6 = +13% over base.

Discounts apply to **base only**; premiums not discounted:

- Full cash: 12% of base
- 50% upfront: 6% of base
- Overseas (Roshan): +2% of base (stackable)
- Second unit: 1.5% (only if asked)

Net price formula:

```
premiums = base * (p_floor + p_corner + p_view)   # sum of percents, not compounded unless you document otherwise — use SUM of % as the brochure example (+13%)
gross = base + premiums
discount = base * (d1 + d2 + ...)
net = gross - discount
```

Payment plan default: booking/token **10%** of relevant amount. For “50% upfront” questions: due at booking = **50% of net** (after discounts), and cite payment/discount sections.

Return calculation rows like:

```json
[
  {"label": "Base price, 2-Bed Standard Block B", "amount": 22425000},
  {"label": "Floor 13–19 premium (+4%)", "amount": 897000},
  {"label": "Corner premium (+3%)", "amount": 672750},
  {"label": "Margalla-facing premium (+6%)", "amount": 1345500},
  {"label": "Overseas discount (−2% of base)", "amount": -447600},
  {"label": "50% upfront discount (−6% of base)", "amount": -1345500}
]
```

`total` = net (or include a final row “Due at booking” and set `total` to net — UI shows total separately; put due-at-booking as a calculation row and set `total` to net price).

**Must-handle questions from brief (verify numbers by hand):**

1. Base price 2-bed Block B → 22,425,000 (Standard). If ambiguous Standard vs Corner, state Standard base and cite.
2. Margalla corner floor 15, 2-bed Block B → use 2-Bed Standard base 22,425,000 + 13% = 25,340,250 (corner unit type exists separately — if question says "2-bed" + corner premium, use Standard base + corner premium OR Corner base; prefer: **"2-Bed Corner" base 26,855,000** if they say corner unit, then +4% floor +6% Margalla = +10% on corner base. Be consistent and cite. Document that choice in README one line.)
3. Overseas + 50% upfront on 3-Bed Executive → base 39,480,000; discounts 6%+2%=8% of base; premiums 0 if unspecified; net = base - 0.08*base; due = 0.5 * net.
4. Transfer fee → conflict 2% (Other Charges) vs 2.5% (Transfers).
5. Rental yield → not_available.
6. Anchor tenant → answered: not confirmed / discussions ongoing; source brochure Commercial Podium. (Frontend mock wrongly used conflict — **real docs → answered unconfirmed**, not conflict.)

## PART 2 — SQL

`Backend/sql/schema.sql` — minimal table for leads (one table OK). Sensible types, PK on `lead_id`, note unique on `crm_record_hash` or comment how to prevent dupes.

`Backend/sql/queries.sql`:

1. Conversion rate by `source`, best first, only sources with ≥200 leads.
2. Duplicate leads (same person entered twice by different agents — use `crm_record_hash` or matching fields); keep **one canonical row** per pair with deterministic rule (e.g. earliest `created_at`, then lowest `lead_id`); SQL comment on schema-level prevention.
3. Conversion by city with **in-query** normalization (`ISB`/`Islamabad`/`ISLAMABAD`, `Rwp`/`Rawalpindi`, `khi`/`Karachi`, etc.).

## PART 3 — ML

`python -m Backend.app.ml.train` (or `python Backend/app/ml/train.py` — pick one and document):

**Drop / do not use as features (leakage or ID):**

- `token_amount_received_pkr` (post-interest leakage)
- `crm_record_hash`, `lead_id`
- Be careful with heavy engagement if you argue it’s post-lead; for take-home, using early fields + `calls_made`/`whatsapp_replies`/`site_visits` is OK if you justify in README. Prefer: source, city, area, property_type, budget, bedrooms, is_overseas, referred, financing, agent_experience, first_response_minutes.

**Split:** sort by `created_at`; train on older ~80%, test on newer ~20%. Explain: production scores *future* leads; random split leaks future patterns.

**Model:** LogisticRegression or HistGradientBoostingClassifier — no tuning required.

**Report in README:**

- One metric (ROC-AUC or average precision) vs no-skill baseline (always predict rate / majority)
- Business number: on test set, if sales call **top 100** by predicted probability, how many `converted==1`?

`score.py` maps UI payload → model features:

- `lead_source` → `source` (normalize labels to csv)
- `budget_pkr` → `budget_pkr_lac` = budget_pkr / 100000
- `unit_type` → coarse `property_type` / bedrooms proxy
- `overseas_pakistani` → `is_overseas`
- `contact_count` → e.g. `calls_made` or sum proxy
- `lead_created_date` → optional recency feature consistent with training
- Missing training columns → median/mode defaults from train pickle

## PART 4 — WIRE UI

1. FastAPI serves `Frontend/index.html` at `/`
2. `MOCK_MODE = false` in that file
3. Both panels work: ask + score
4. README: how to run, Part 3 decisions, known gaps

```bash
cd MGC-Sales-Assistant
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # add key
python -m Backend.app.ml.train
uvicorn Backend.app.main:app --reload --app-dir .
```

(Adjust import path so it actually runs on Windows; fix packaging with a top-level run if needed — **running matters more than purity**.)

## README MUST INCLUDE

- Run steps
- Model + why Sonnet
- Where arithmetic lives
- How conflict / not_available work
- ML: drops, time split, metric, top-100 converts
- Anything unfinished

## BUILD ORDER (if time-boxed)

1. `calc.py` + unit sanity prints for the 3 arithmetic questions  
2. `chunks` + `retrieve` + `ask` + `/api/ask`  
3. Serve frontend, `MOCK_MODE=false`, verify 6 example chips  
4. `schema.sql` + `queries.sql`  
5. `train.py` + `/api/score`  
6. README  

Finishing 1+4 well beats rushing all four half-broken — but aim for all four.

## ACCEPTANCE CHECKLIST

- [ ] Base price 2-bed Block B grounded + sourced  
- [ ] Floor 15 Margalla corner total from Python, calculation table visible  
- [ ] Overseas 50% 3-Bed Executive: net + due at booking from Python  
- [ ] Transfer fee → `conflict` with 2% and 2.5%  
- [ ] Yield → `not_available`  
- [ ] Anchor → unconfirmed, sourced (not invented)  
- [ ] Score returns `{score: 0-1}` and ring updates  
- [ ] SQL three queries present  
- [ ] README runs on a clean machine with API key  

## OUT OF SCOPE

Visual redesign, splitting the HTML into components (optional only if file size blocks edits — prefer leave monolithic), deployment, auth, agent frameworks.

---

End of prompt. Implement now.

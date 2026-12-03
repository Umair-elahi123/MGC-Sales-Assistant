# MGC Sales Assistant

Internal sales helper for MGC Aurora Heights. One page covers three jobs:

1. Ask grounded questions from the brochure, price list, and booking FAQ  
2. Score a lead with a simple conversion model  
3. Keep pricing math in Python so the model never invents totals  

Built as the MGC Developments take-home.

**Repo:** https://github.com/Umair-elahi123/MGC-Sales-Assistant

---

## Run locally

From the repo root:

```bash
cd MGC-Sales-Assistant
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# add GROQ_API_KEY=... to .env

python -m Backend.app.ml.train
python -m Backend.sql.load_db
uvicorn Backend.app.main:app --reload
```

Open http://127.0.0.1:8000

Useful checks:

| What | Command / route |
|------|-----------------|
| Health | `GET /api/health` |
| Rebuild SQLite | `python -m Backend.sql.load_db` |
| SQL answers | `python -m Backend.sql.run_queries` |

The database is a local SQLite file at `Backend/data/leads.db`. No username or password. You can override the path with `MGC_LEADS_DB` if needed.

Free-form document chat needs `GROQ_API_KEY`. Pricing, transfer-fee conflict, yield, and anchor answers still work without it.

---

## What the app does

| Piece | Behavior |
|-------|----------|
| Ask | `POST /api/ask` — deterministic pricing first, otherwise Groq over retrieved doc chunks |
| Score | `POST /api/score` — sklearn logistic regression on CRM-style fields |
| Docs | `Backend/docs/*.md`, split on `##` headings |
| SQL | `Backend/sql/schema.sql` + `queries.sql` |

Money never goes through the LLM. `Backend/app/pricing/calc.py` owns the arithmetic. The Margalla-facing corner floor-15 example matches the price-list walkthrough: 2-Bed Standard Block B base plus stacked premiums.

Hard cases:

- Transfer fee → `conflict` (2% vs 2.5%)
- Rental yield → `not_available`
- Anchor tenant → not confirmed
- Pricing questions → `calculation` + `total`

---

## ML choices

### Dropped / cleaned

| Choice | Why |
|--------|-----|
| Dropped `token_amount_received_pkr` | Leakage — money already taken makes conversion look too easy |
| Dropped `crm_record_hash`, `lead_id` | Identifiers, not signals |
| Normalized `city` | Messy values like `ISB`, `Rwp`, `khi` → clean names |
| Imputed missing values | Most-frequent for categories, median for numbers, inside the pipeline |

### Features

`source`, normalized city, `area`, `property_type`, `budget_pkr_lac`, `bedrooms`, `first_response_minutes`, `calls_made`, `whatsapp_replies`, `site_visits`, `agent_experience_years`, plus overseas / referred / financing flags.

### Split

Sorted by `created_at`, older 80% for train, newer 20% for test. Sales scoring is forward-looking, so a random split would cheat.

### Model and result

Balanced `LogisticRegression` with one-hot encoding and median imputation. No tuning — baseline only.

After `python -m Backend.app.ml.train`:

| Metric | Value |
|--------|-------|
| ROC-AUC | 0.84 |
| No-skill baseline | 0.5 |
| Test convert rate | ~7.9% |
| Top 100 scored test leads | 47 convert |

---

## Honest gaps

- Retrieval is keyword-based. Fine for three short docs; no embeddings.
- The score form only exposes a few fields. Missing ones fall back to train medians/modes.
- Model artifacts and `leads.db` are gitignored. You need `train` + `load_db` before scoring works.
- No auth, tests, or CI — outside the brief.
- Ask history lives in browser `localStorage`.
- Live hosting is optional. Redeploy when your Railway workspace is ready and set `GROQ_API_KEY` (optional `GROQ_MODEL=openai/gpt-oss-120b`).

---

## SQL notes

- One `leads` table with `UNIQUE(crm_record_hash)` to stop future double entry
- Query 2 treats non-`-B` `lead_id` as canonical, then earliest `created_at`
- The loaded DB keeps historical duplicates so that query can still show them

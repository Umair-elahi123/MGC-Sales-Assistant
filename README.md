# MGC Sales Assistant

Take-home for MGC Developments: document Q&A grounded in Aurora Heights docs, SQL on messy leads, conversion scoring, one web page.

**Live demo:** [https://mgc-sales-assistant-production.up.railway.app](https://mgc-sales-assistant-production.up.railway.app)  
**Repo:** [https://github.com/Umair-elahi123/MGC-Sales-Assistant](https://github.com/Umair-elahi123/MGC-Sales-Assistant)

---

## How to run it

From the **repo root** (so `Backend` imports resolve):

```bash
cd MGC-Sales-Assistant
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
# put ANTHROPIC_API_KEY in .env

python -m Backend.app.ml.train
python -m Backend.sql.load_db
uvicorn Backend.app.main:app --reload
```

Open **http://127.0.0.1:8000**

| Check | How |
|--------|-----|
| Health | `GET /api/health` |
| Rebuild DB | `python -m Backend.sql.load_db` |
| Run SQL queries | `python -m Backend.sql.run_queries` |

SQLite file: `Backend/data/leads.db` (built from `leads.csv`). **No DB username/password.** Optional override: `MGC_LEADS_DB=Backend/data/leads.db`.

Without `ANTHROPIC_API_KEY`, pricing / transfer-fee / yield / anchor routes still work offline; free-form doc questions need the key.

---

## Part 3 decisions (ML)

### What I dropped / cleaned

| Decision | Why |
|----------|-----|
| **Dropped** `token_amount_received_pkr` | Leakage — money already taken predicts conversion unfairly |
| **Dropped** `crm_record_hash`, `lead_id` | IDs, not predictive features |
| **Normalized** `city` | Messy spellings (`ISB`, `Rwp`, `khi`, …) → canonical names before training |
| **Imputed** missing cats / nums | Most-frequent (cats), median (nums) inside the sklearn pipeline |

### Features used

`source`, normalized city, `area`, `property_type`, `budget_pkr_lac`, `bedrooms`, `first_response_minutes`, `calls_made`, `whatsapp_replies`, `site_visits`, `agent_experience_years`, overseas / referred / financing flags.

### Time split (not random)

Sort by `created_at`, train on older **80%**, test on newer **20%**.

Sales ranking is always forward-looking. A random split would let the model “see” patterns from the same period as the test set; time split matches how the team would actually use scores on new leads.

### Model

`LogisticRegression` (balanced) + one-hot / median impute. No hyperparameter tuning — baseline only.

### Metric vs no-skill + top 100

After `python -m Backend.app.ml.train` (writes `Backend/artifacts/metrics.json`):

| | |
|--|--|
| **ROC-AUC** | **0.84** |
| **No-skill baseline** | **0.5** (random ranking) |
| **Test base rate** | ~7.9% convert |
| **Business number** | If sales can only call the **top 100** scored test leads → **47** convert |

Re-run train after changing features; first Railway boot also trains on deploy.

---

## Anything broken or unfinished

Be honest for reviewers:

- **Keyword retrieve only** — fine for three short docs; no embeddings / vector DB.
- **Score form is thin** — UI maps a few fields into the CRM model; missing columns (e.g. area) are filled with train medians/modes, so UI scores are a guide, not a full CRM replay.
- **Artifacts / DB not committed** — `*.joblib`, `leads.db` are gitignored; you must run `train` + `load_db` (or use the live Railway deploy which does that on start).
- **No auth, no tests suite, no CI** — out of brief scope (they said not looking at auth / coverage / deploy polish).
- **History is browser-local** (`localStorage`) — not shared across machines.
- **Deployment is bonus** — brief said no points for deploy; live URL is optional convenience.

If something fails locally: usually missing `.env` key, or forgot train/load from repo root.

---

## Architecture (short)

| Piece | Where |
|--------|--------|
| UI | `Frontend/index.html` at `/` |
| Ask | `POST /api/ask` → pricing engine **or** Claude |
| Score | `POST /api/score` → sklearn pipeline |
| Docs | `Backend/docs/*.md` chunked by `##` |
| SQL | `Backend/sql/schema.sql`, `queries.sql` |

Arithmetic never goes through the LLM — `Backend/app/pricing/calc.py` owns money.  
Corner + Margalla floor 15 uses **2-Bed Standard Block B** base + stacked premiums (+13%), matching the price-list example.

### Hard cases

- Transfer fee → `conflict` (2% vs 2.5%)
- Rental yield → `not_available`
- Anchor tenant → answered: not confirmed
- Pricing → Python `calculation` + `total`

### Part 2 — SQL notes

- One `leads` table; `UNIQUE(crm_record_hash)` to prevent future double entry
- Query 2 keeps non-`-B` `lead_id` as canonical (then earliest `created_at`); loaded DB keeps historical dupes so the query can demonstrate them

### Deploy (optional)

Railway hosts UI + API: **https://mgc-sales-assistant-production.up.railway.app**  
Set `ANTHROPIC_API_KEY` (optional `ANTHROPIC_MODEL=claude-sonnet-4-5`).

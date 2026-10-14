# MGC Sales Assistant

Take-home for MGC Developments: document Q&A grounded in Aurora Heights PDFs (as markdown), SQL on messy leads, conversion scoring, one web page.

## Run

```bash
cd MGC-Sales-Assistant
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# put ANTHROPIC_API_KEY in .env

python -m Backend.app.ml.train
python -m Backend.sql.load_db
uvicorn Backend.app.main:app --reload
```

Open http://127.0.0.1:8000

From repo root so `Backend` imports resolve.

SQLite: `Backend/data/leads.db` (built from `leads.csv`). **No DB username/password** — local file only. Optional path in `.env`: `MGC_LEADS_DB=Backend/data/leads.db`.  
Health check: `GET /api/health`. Rebuild: `python -m Backend.sql.load_db`. Queries: `python -m Backend.sql.run_queries`.  
`schema.sql` keeps `UNIQUE(crm_record_hash)` as the prevention rule; the loaded DB keeps historical dupes so query 2 can demonstrate them.

## Deploy (Railway)

Use **Railway** for the whole app (UI + API). Vercel is a poor fit for FastAPI + sklearn + SQLite.

1. Push to GitHub (already done).
2. [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub** → pick `MGC-Sales-Assistant`.
3. Variables → add:
   - `ANTHROPIC_API_KEY` = your key
   - `ANTHROPIC_MODEL` = `claude-sonnet-4-5` (optional)
4. Settings → generate a public domain (or use CLI `railway domain`).
5. First boot trains the model and builds `leads.db`, then serves at `/`.

CLI alternative (from repo root, logged into Railway):

```bash
railway login
railway init
railway variables set ANTHROPIC_API_KEY=sk-ant-...
railway up
railway domain
```

## Architecture

| Piece | Where |
|--------|--------|
| UI | `Frontend/index.html` (served at `/`) |
| Ask | `POST /api/ask` → router → pricing engine **or** Claude |
| Score | `POST /api/score` → sklearn pipeline |
| Docs | `Backend/docs/*.md` chunked by `##` |
| SQL | `Backend/sql/schema.sql`, `queries.sql` → `Backend/data/leads.db` |

**Model:** `claude-sonnet-4-5` (temp 0) for grounded language. Arithmetic never goes through the LLM — `Backend/app/pricing/calc.py` owns money.

**Corner + Margalla floor 15:** uses **2-Bed Standard Block B** base + stacked premiums (+4% +3% +6% = +13%), matching the price-list example (not the separate Corner SKU base).

## Hard cases

- **Transfer fee** → `type: conflict` (2% Other Charges vs 2.5% Transfers)
- **Rental yield** → `type: not_available`
- **Anchor tenant** → answered: not confirmed (brochure Commercial Podium)
- Pricing → Python `calculation` + `total`

## Part 3 — ML decisions

**Dropped:** `token_amount_received_pkr` (leakage — money already taken), `crm_record_hash`, `lead_id`.

**Used:** source, normalized city, area, property_type, budget, bedrooms, first_response_minutes, calls_made, whatsapp_replies, site_visits, agent_experience_years, overseas / referred / financing flags.

**Split:** sort by `created_at`, train older 80%, test newer 20%. Random split would score “future” leads with patterns that didn’t exist yet; sales ranking is always forward-looking.

**Model:** `LogisticRegression` + one-hot / median impute. No tuning.

**Metric** (current `Backend/artifacts/metrics.json`):

- ROC-AUC **0.84** vs no-skill **0.5**
- Test base rate ~7.9%; if sales call only the **top 100** scored test leads → **47** convert

Re-run `python -m Backend.app.ml.train` after changing features.

## Part 2 — SQL

- One `leads` table; `UNIQUE(crm_record_hash)` to stop double entry
- Query 2 keeps the non-`-B` `lead_id` as canonical (then earliest `created_at`)

## Known gaps

- Keyword retrieve is enough for three short docs; no embeddings
- UI score form is a thin feature map into the CRM model (missing area etc. filled with train medians/modes)
- Without `ANTHROPIC_API_KEY`, non-routed questions return `not_available` (pricing / transfer / yield still work offline)

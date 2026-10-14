"""Build Backend/data/leads.db from leads.csv. Run: python -m Backend.sql.load_db"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from Backend.app.config import BACKEND, LEADS_CSV, LEADS_DB

DB_PATH = LEADS_DB
SCHEMA = BACKEND / "sql" / "schema.sql"

# Historical dump keeps duplicate crm_record_hash rows so queries.sql #2 is meaningful.
# schema.sql still documents UNIQUE(crm_record_hash) as the prevention rule going forward.
CREATE_SQL = """
CREATE TABLE leads (
  lead_id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  source TEXT,
  city TEXT,
  area TEXT,
  property_type TEXT,
  budget_pkr_lac REAL,
  bedrooms REAL,
  first_response_minutes REAL,
  calls_made INTEGER,
  total_call_seconds REAL,
  whatsapp_replies INTEGER,
  site_visits INTEGER,
  agent_experience_years REAL,
  is_overseas INTEGER NOT NULL DEFAULT 0,
  referred_by_existing_client INTEGER NOT NULL DEFAULT 0,
  has_financing_approved INTEGER NOT NULL DEFAULT 0,
  token_amount_received_pkr REAL,
  crm_record_hash TEXT,
  converted INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_leads_source ON leads(source);
CREATE INDEX idx_leads_created ON leads(created_at);
CREATE INDEX idx_leads_city ON leads(city);
CREATE INDEX idx_leads_hash ON leads(crm_record_hash);
"""

COLS = [
    "lead_id",
    "created_at",
    "source",
    "city",
    "area",
    "property_type",
    "budget_pkr_lac",
    "bedrooms",
    "first_response_minutes",
    "calls_made",
    "total_call_seconds",
    "whatsapp_replies",
    "site_visits",
    "agent_experience_years",
    "is_overseas",
    "referred_by_existing_client",
    "has_financing_approved",
    "token_amount_received_pkr",
    "crm_record_hash",
    "converted",
]


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    df = pd.read_csv(LEADS_CSV)
    for c in COLS:
        if c not in df.columns:
            raise SystemExit(f"missing column {c}")
    df = df[COLS].copy()
    df["crm_record_hash"] = df["crm_record_hash"].astype(str)

    con = sqlite3.connect(DB_PATH)
    try:
        con.executescript(CREATE_SQL)
        df.to_sql("leads", con, if_exists="append", index=False)
        n = con.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        dup = con.execute(
            "SELECT COUNT(*) FROM (SELECT crm_record_hash FROM leads GROUP BY crm_record_hash HAVING COUNT(*)>1)"
        ).fetchone()[0]
        con.commit()
    finally:
        con.close()

    print(f"wrote {DB_PATH} rows={n} duplicate_hash_groups={dup}")
    print(f"schema reference: {SCHEMA}")


if __name__ == "__main__":
    main()

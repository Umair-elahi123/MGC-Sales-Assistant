"""SQLite helper. No username/password — file path only (optional DATABASE_URL)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from Backend.app.config import LEADS_DB


def db_path() -> Path:
    return LEADS_DB


def connect() -> sqlite3.Connection:
    path = db_path()
    if not path.exists():
        raise FileNotFoundError(f"DB missing: {path}. Run: python -m Backend.sql.load_db")
    con = sqlite3.connect(str(path), check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def health() -> dict:
    path = db_path()
    if not path.exists():
        return {"ok": False, "db": str(path), "error": "file missing — run python -m Backend.sql.load_db"}
    con = connect()
    try:
        n = con.execute("SELECT COUNT(*) AS n FROM leads").fetchone()["n"]
        dup = con.execute(
            "SELECT COUNT(*) AS n FROM ("
            "SELECT crm_record_hash FROM leads GROUP BY crm_record_hash HAVING COUNT(*)>1)"
        ).fetchone()["n"]
        top = con.execute(
            "SELECT source, ROUND(1.0*SUM(converted)/COUNT(*),4) AS rate "
            "FROM leads GROUP BY source HAVING COUNT(*)>=200 "
            "ORDER BY rate DESC LIMIT 1"
        ).fetchone()
        return {
            "ok": True,
            "db": str(path),
            "engine": "sqlite",
            "auth": "none (local file)",
            "leads": n,
            "duplicate_hash_groups": dup,
            "best_source": dict(top) if top else None,
        }
    finally:
        con.close()

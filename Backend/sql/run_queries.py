"""Run queries.sql against leads.db. Run: python -m Backend.sql.run_queries"""

from __future__ import annotations

import re
import sqlite3

from Backend.app.config import BACKEND, LEADS_DB

DB_PATH = LEADS_DB
QUERIES = BACKEND / "sql" / "queries.sql"


def split_queries(sql: str) -> list[str]:
    parts = re.split(r";\s*\n", sql)
    out = []
    for p in parts:
        p = p.strip()
        if not p or p.startswith("--") and "SELECT" not in p.upper():
            # keep blocks that contain SELECT
            pass
        if "SELECT" in p.upper():
            out.append(p if p.endswith(";") else p + ";")
    return out


def main() -> None:
    if not DB_PATH.exists():
        raise SystemExit(f"missing {DB_PATH} — run: python -m Backend.sql.load_db")
    text = QUERIES.read_text(encoding="utf-8")
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        for i, q in enumerate(split_queries(text), 1):
            print(f"\n=== query {i} ===")
            rows = con.execute(q).fetchall()
            if not rows:
                print("(no rows)")
                continue
            cols = rows[0].keys()
            print(" | ".join(cols))
            for r in rows[:8]:
                print(" | ".join(str(r[c]) for c in cols))
            print(f"... total rows returned: {len(rows)}")
    finally:
        con.close()


if __name__ == "__main__":
    main()

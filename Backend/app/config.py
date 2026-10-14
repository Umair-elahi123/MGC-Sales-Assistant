import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "Backend"
DOCS_DIR = BACKEND / "docs"
LEADS_CSV = BACKEND / "leads.csv"
ARTIFACTS = BACKEND / "artifacts"
FRONTEND = ROOT / "Frontend"
MODEL_PATH = ARTIFACTS / "model.joblib"

load_dotenv(ROOT / ".env", override=True)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")

# SQLite needs no user/password. Optional override:
# DATABASE_URL=sqlite:///C:/path/to/leads.db  OR  MGC_LEADS_DB=Backend/data/leads.db
_default_db = BACKEND / "data" / "leads.db"
_db_env = os.getenv("MGC_LEADS_DB") or os.getenv("DATABASE_URL", "")
if _db_env.startswith("sqlite:///"):
    LEADS_DB = Path(_db_env.removeprefix("sqlite:///"))
elif _db_env:
    LEADS_DB = Path(_db_env)
else:
    LEADS_DB = _default_db
if not LEADS_DB.is_absolute():
    LEADS_DB = (ROOT / LEADS_DB).resolve()


DOC_NAMES = {
    "01_mgc_aurora_heights_brochure.md": "Project Brochure",
    "02_price_list_payment_plan.md": "Price List & Payment Plan",
    "03_booking_policy_faq.md": "Booking Policy & FAQ",
}

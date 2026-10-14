from __future__ import annotations

from functools import lru_cache

import joblib
import pandas as pd

from Backend.app.config import MODEL_PATH
from Backend.app.ml.train import CAT, NUM, norm_city

SOURCE_MAP = {
    "WhatsApp": "WhatsApp Campaign",
    "Property portal": "Property Portal",
    "Website form": "Google Search",
    "Expo / Event": "Expo Stall",
}

UNIT_TO_TYPE = {
    "Studio": ("Apartment", 0),
    "1-Bed": ("Apartment", 1),
    "2-Bed": ("Apartment", 2),
    "2-Bed Corner": ("Apartment", 2),
    "3-Bed Executive": ("Apartment", 3),
    "4-Bed Penthouse": ("Penthouse", 4),
}


@lru_cache(maxsize=1)
def _bundle():
    if not MODEL_PATH.exists():
        return None
    return joblib.load(MODEL_PATH)


def score_lead(lead: dict) -> float:
    bundle = _bundle()
    if bundle is None:
        # ponytail: untrained fallback heuristic until train.py is run
        s = 0.08
        if lead.get("overseas_pakistani"):
            s += 0.08
        s += min(int(lead.get("contact_count") or 0), 8) * 0.03
        if lead.get("city") in ("Islamabad", "Rawalpindi"):
            s += 0.05
        return float(min(0.95, max(0.02, s)))

    model = bundle["model"]
    meta = bundle["meta"]
    med = meta.get("medians", {})
    modes = meta.get("modes", {})

    src = lead.get("lead_source") or modes.get("source", "Unknown")
    src = SOURCE_MAP.get(src, src)
    city = norm_city(pd.Series([lead.get("city") or ""])).iloc[0]
    ptype, beds = UNIT_TO_TYPE.get(lead.get("unit_type") or "", ("Apartment", None))
    budget_lac = float(lead.get("budget_pkr") or 0) / 100_000.0
    calls = int(lead.get("contact_count") or 0)

    row = {
        "source": src,
        "city_norm": city,
        "area": modes.get("area", "Unknown"),
        "property_type": ptype,
        "budget_pkr_lac": budget_lac,
        "bedrooms": beds if beds is not None else med.get("bedrooms", 2),
        "first_response_minutes": med.get("first_response_minutes", 30),
        "calls_made": calls,
        "whatsapp_replies": med.get("whatsapp_replies", 0),
        "site_visits": med.get("site_visits", 0),
        "agent_experience_years": med.get("agent_experience_years", 3),
        "is_overseas": 1 if lead.get("overseas_pakistani") else 0,
        "referred_by_existing_client": 1 if src == "Referral" else 0,
        "has_financing_approved": med.get("has_financing_approved", 0),
    }
    X = pd.DataFrame([row])[CAT + NUM]
    proba = float(model.predict_proba(X)[0, 1])
    return max(0.0, min(1.0, proba))

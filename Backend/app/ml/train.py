"""Train baseline convert model with time-based split. Run: python -m Backend.app.ml.train"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from Backend.app.config import ARTIFACTS, LEADS_CSV, MODEL_PATH

CAT = ["source", "city_norm", "area", "property_type"]
NUM = [
    "budget_pkr_lac",
    "bedrooms",
    "first_response_minutes",
    "calls_made",
    "whatsapp_replies",
    "site_visits",
    "agent_experience_years",
    "is_overseas",
    "referred_by_existing_client",
    "has_financing_approved",
]

# Dropped: token_amount_received_pkr (leakage), crm_record_hash, lead_id


def norm_city(s: pd.Series) -> pd.Series:
    x = s.fillna("").astype(str).str.strip().str.lower()
    out = x.copy()
    out = out.replace(
        {
            "isb": "islamabad",
            "isl": "islamabad",
            "rwp": "rawalpindi",
            "pindi": "rawalpindi",
            "khi": "karachi",
            "lhr": "lahore",
        }
    )
    # title-case known cities after alias map
    return out.str.title().replace({"": "Unknown"})


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["created_at"] = pd.to_datetime(d["created_at"])
    d["city_norm"] = norm_city(d["city"])
    d["area"] = d["area"].fillna("Unknown")
    d["property_type"] = d["property_type"].fillna("Unknown")
    d["source"] = d["source"].fillna("Unknown")
    for c in NUM:
        if c not in d.columns:
            d[c] = np.nan
    return d.sort_values("created_at")


def build_pipe() -> Pipeline:
    pre = ColumnTransformer(
        [
            (
                "cat",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="most_frequent")),
                        ("oh", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                CAT,
            ),
            (
                "num",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="median")),
                        ("sc", StandardScaler()),
                    ]
                ),
                NUM,
            ),
        ]
    )
    return Pipeline(
        [
            ("pre", pre),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ]
    )


def main() -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    df = prepare(pd.read_csv(LEADS_CSV))
    y = df["converted"].astype(int)
    X = df[CAT + NUM]

    cut = int(len(df) * 0.8)
    Xtr, Xte = X.iloc[:cut], X.iloc[cut:]
    ytr, yte = y.iloc[:cut], y.iloc[cut:]

    pipe = build_pipe()
    pipe.fit(Xtr, ytr)
    proba = pipe.predict_proba(Xte)[:, 1]

    auc = roc_auc_score(yte, proba)
    base_rate = float(yte.mean())
    # no-skill: random ranking ≈ base_rate in top 100 expectation; report AUC 0.5
    order = np.argsort(-proba)[:100]
    top100 = int(yte.iloc[order].sum())

    meta = {
        "roc_auc": round(float(auc), 4),
        "test_base_rate": round(base_rate, 4),
        "no_skill_auc": 0.5,
        "top100_converts": top100,
        "test_size": int(len(yte)),
        "train_size": int(len(ytr)),
        "features_cat": CAT,
        "features_num": NUM,
        "medians": {c: float(Xtr[c].median()) if Xtr[c].notna().any() else 0.0 for c in NUM},
        "modes": {c: str(Xtr[c].mode().iloc[0]) if len(Xtr[c].mode()) else "Unknown" for c in CAT},
    }
    joblib.dump({"model": pipe, "meta": meta}, MODEL_PATH)
    (ARTIFACTS / "metrics.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))
    print(f"saved {MODEL_PATH}")


if __name__ == "__main__":
    main()

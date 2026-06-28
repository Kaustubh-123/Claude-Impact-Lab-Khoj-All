"""Phase 0 — Data foundation: load + normalize the Kumbh Mela dataset."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

HONORIFICS = {"shri", "shree", "smt", "mr", "mrs", "ms", "dr", "kumari", "km"}


def _norm_name(name: str) -> str:
    """Romanized-name normalization for matching: lowercase, drop honorifics/punctuation."""
    if not isinstance(name, str):
        return ""
    s = re.sub(r"[^a-z\s]", " ", name.lower())
    tokens = [t for t in s.split() if t and t not in HONORIFICS]
    return " ".join(tokens)


def _norm_phone(phone: str) -> str:
    """Keep digits only; drop a leading 91 country code so reports compare cleanly."""
    if not isinstance(phone, str):
        return ""
    digits = re.sub(r"\D", "", phone)
    if len(digits) > 10 and digits.startswith("91"):
        digits = digits[2:]
    return digits


def load_cases() -> pd.DataFrame:
    """Load and normalize the missing-persons registry."""
    df = pd.read_csv(DATA_DIR / "Synthetic_Missing_Persons_2500.csv", dtype=str).fillna("")
    df["reported_at"] = pd.to_datetime(df["reported_at"], errors="coerce")
    df["report_date"] = df["reported_at"].dt.date
    df["report_hour"] = df["reported_at"].dt.hour
    df["report_dow"] = df["reported_at"].dt.day_name()
    df["resolution_hours"] = pd.to_numeric(df["resolution_hours"], errors="coerce")
    df["is_duplicate_report"] = df["is_duplicate_report"].str.strip().str.lower() == "true"

    df["name_norm"] = df["missing_person_name"].map(_norm_name)
    df["phone_norm"] = df["reporter_mobile"].map(_norm_phone)
    df["has_name"] = df["name_norm"].str.len() > 0
    df["has_phone"] = df["phone_norm"].str.len() > 0
    return df


def load_geo() -> dict[str, pd.DataFrame]:
    """Load the geographic support layers."""
    return {
        "cctv": pd.read_csv(DATA_DIR / "CCTV_Locations.csv"),
        "chokepoints": pd.read_csv(DATA_DIR / "Chokepoints_Parking.csv"),
        "police": pd.read_csv(DATA_DIR / "Police_Stations.csv"),
        "zones": pd.read_csv(DATA_DIR / "Zone_Boundaries.csv"),
    }


def validate(df: pd.DataFrame) -> dict:
    """Quick data-health summary used on the Overview page and in tests."""
    n = len(df)
    return {
        "rows": n,
        "centers": df["reporting_center"].nunique(),
        "missing_name_pct": round((~df["has_name"]).mean() * 100, 1),
        "missing_phone_pct": round((~df["has_phone"]).mean() * 100, 1),
        "labeled_duplicates": int(df["is_duplicate_report"].sum()),
        "date_min": str(df["reported_at"].min()),
        "date_max": str(df["reported_at"].max()),
        "status_counts": df["status"].value_counts().to_dict(),
    }


if __name__ == "__main__":
    cases = load_cases()
    import json
    print(json.dumps(validate(cases), indent=2, default=str))

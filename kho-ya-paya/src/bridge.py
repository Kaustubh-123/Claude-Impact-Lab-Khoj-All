"""Optional HTTP bridge to the KHOJ FastAPI backend.

When KHOJ kiosk cases are created via the frontend, they live only in the
backend's in-memory store — invisible to Kho-Ya-Paya's CSV-based registry.
This module bridges that gap: if the backend is reachable it pulls live cases
and normalises them to Kho-Ya-Paya's DataFrame schema so they appear alongside
the CSV registry in Overview / Search.

Usage (app.py):
    from src.bridge import backend_alive, fetch_backend_cases, backend_stats

The module gracefully degrades: all functions return safe empty values if the
backend is down or the `requests` package is not installed.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
_TIMEOUT = 2  # seconds — tight so it never stalls the Streamlit render


def _get(path: str) -> dict | list | None:
    try:
        import requests
        r = requests.get(f"{BACKEND_URL}{path}", timeout=_TIMEOUT)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def backend_alive() -> bool:
    """Return True if the KHOJ backend is reachable."""
    result = _get("/health")
    return isinstance(result, dict) and result.get("status") == "healthy"


def backend_stats() -> dict:
    """Return KHOJ dashboard stats, or empty dict if unreachable."""
    data = _get("/api/stats/")
    return data if isinstance(data, dict) else {}


def _age_band(age: int) -> str:
    if age <= 12:  return "0-12"
    if age <= 17:  return "13-17"
    if age <= 40:  return "18-40"
    if age <= 60:  return "41-60"
    if age <= 70:  return "61-70"
    if age <= 80:  return "71-80"
    return "80+"


def _map_status(khoj_status: str) -> str:
    return {"active": "Searching", "found": "Matched", "closed": "Reunited"}.get(
        khoj_status, "Pending"
    )


def _map_gender(g: str) -> str:
    return {"male": "Male", "female": "Female"}.get(g.lower(), "Unknown")


def fetch_backend_cases():
    """Pull KHOJ cases and return a normalised pandas DataFrame (may be empty)."""
    import pandas as pd

    raw = _get("/api/cases/")
    if not isinstance(raw, list) or not raw:
        return pd.DataFrame()

    rows = []
    for c in raw:
        try:
            p = c["report"]["person"]
            ls = c["report"]["last_seen"]
            ct = c["report"]["contact"]
            age = int(p.get("age", 0))
            created = c.get("created_at", "")
            try:
                dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            except Exception:
                dt = datetime.now(timezone.utc)
            rows.append({
                "case_id":              c["case_id"],
                "status":               _map_status(c.get("status", "active")),
                "missing_person_name":  p.get("name", ""),
                "gender":               _map_gender(p.get("gender", "other")),
                "age_band":             _age_band(age),
                "last_seen_location":   ls.get("landmark") or "Unknown",
                "physical_description": p.get("clothing_description", ""),
                "reporter_mobile":      ct.get("phone", ""),
                "reporting_center":     "KHOJ Kiosk",
                "reported_at":          dt,
                "language":             "",
                "resolution_hours":     float("nan"),
                "source":               "khoj_live",
            })
        except (KeyError, TypeError, ValueError):
            continue

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)

    # Derived columns that matching.py and privacy.py expect
    try:
        from src.data import _norm_name, _norm_phone
        df["name_norm"] = df["missing_person_name"].apply(_norm_name)
        df["phone_norm"] = df["reporter_mobile"].apply(_norm_phone)
    except Exception:
        df["name_norm"] = df["missing_person_name"].str.lower().str.strip()
        df["phone_norm"] = df["reporter_mobile"].str.replace(r"\D", "", regex=True)

    df["has_name"] = df["missing_person_name"].str.strip().astype(bool)
    df["has_phone"] = df["phone_norm"].str.len() >= 7
    df["report_hour"] = df["reported_at"].apply(
        lambda x: x.hour if hasattr(x, "hour") else 0)
    df["report_dow"] = df["reported_at"].apply(
        lambda x: x.weekday() if hasattr(x, "weekday") else 0)

    return df

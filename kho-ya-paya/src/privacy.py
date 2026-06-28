"""Phase 4 — PII redaction pipeline.

Reports contain personal data (names, mobile numbers). The platform follows
data-minimisation: only an authenticated operator on the case sees raw contact
details; every shared view, public board, and export is redacted by default.

Roles:
  - "operator"  : sees full record (use is audit-logged when contact is revealed).
  - "public"    : redacted — masked phone, given-name + initial only.

These functions are pure (no I/O); the app/audit layer decides when to reveal.
"""
from __future__ import annotations

import re

import pandas as pd

PII_FIELDS = ["reporter_mobile", "phone_norm"]


def mask_phone(phone: str) -> str:
    """+91 9876543210 -> +91 98XXXXXX10 (keeps just enough to confirm a match)."""
    if not isinstance(phone, str) or not phone.strip():
        return ""
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 6:
        return "XXXXXX"
    tail = digits[-10:] if len(digits) >= 10 else digits
    masked = tail[:2] + "X" * (len(tail) - 4) + tail[-2:]
    return masked


def mask_name(name: str) -> str:
    """'Ramesh Kumar' -> 'Ramesh K.' (enough to recognise, not to fully identify)."""
    if not isinstance(name, str) or not name.strip():
        return ""
    parts = name.split()
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0]}."


def redact_record(rec: dict, role: str = "public", mask_names: bool = False) -> dict:
    """Return a copy with PII redacted unless the role is 'operator'."""
    out = dict(rec)
    if role == "operator":
        return out
    if "reporter_mobile" in out:
        out["reporter_mobile"] = mask_phone(out.get("reporter_mobile", ""))
    out.pop("phone_norm", None)
    if mask_names and "missing_person_name" in out:
        out["missing_person_name"] = mask_name(out.get("missing_person_name", ""))
    return out


def redact_dataframe(df: pd.DataFrame, role: str = "public",
                     mask_names: bool = False) -> pd.DataFrame:
    """Redact a whole frame for display/export. Operator role is a passthrough."""
    if role == "operator":
        return df
    out = df.copy()
    for col in ("reporter_mobile",):
        if col in out.columns:
            out[col] = out[col].map(mask_phone)
    if "phone_norm" in out.columns:
        out = out.drop(columns=["phone_norm"])
    if mask_names and "missing_person_name" in out.columns:
        out["missing_person_name"] = out["missing_person_name"].map(mask_name)
    return out


def shareable_export(df: pd.DataFrame, mask_names: bool = True) -> pd.DataFrame:
    """The version safe to circulate across centers / publish on a board."""
    cols = [c for c in ["case_id", "missing_person_name", "gender", "age_band",
                        "last_seen_location", "reporting_center", "status",
                        "reported_at", "reporter_mobile"] if c in df.columns]
    return redact_dataframe(df[cols], role="public", mask_names=mask_names)


if __name__ == "__main__":
    from src.data import load_cases
    df = load_cases()
    print("mask_phone('+91 9876543210') ->", mask_phone("+91 9876543210"))
    print("mask_name('Ramesh Kumar')   ->", mask_name("Ramesh Kumar"))
    exp = shareable_export(df.head(3))
    print("\nshareable export sample:")
    print(exp[["case_id", "missing_person_name", "reporter_mobile", "status"]].to_string(index=False))
    # confirm no raw phones leak
    leaked = exp["reporter_mobile"].str.contains(r"\d{6,}", regex=True, na=False).sum()
    print("\nrows with 6+ consecutive digits in exported phone (should be 0):", int(leaked))

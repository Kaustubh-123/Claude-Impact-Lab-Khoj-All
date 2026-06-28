"""Phase 3 — Offline human-fallback worksheet.

When the network is down or the reporter has no smartphone, a help-desk worker needs
a paper trail. This renders a (possibly partial) report into a printable worksheet:
a structured record, the triage banner, blanks for anything still missing, and a
PA-announcement script. No dependencies — plain text, prints anywhere.
"""
from __future__ import annotations

from src.triage import Triage, urgency_score

_FIELDS = [
    ("missing_person_name", "Name"),
    ("gender", "Gender"),
    ("age_band", "Age band"),
    ("last_seen_location", "Last seen"),
    ("language", "Language"),
    ("physical_description", "Description / marks"),
    ("reporter_mobile", "Reporter mobile"),
]


def pa_announcement(rec: dict) -> str:
    """Short script for a public-address announcement."""
    name = rec.get("missing_person_name") or "an unnamed person"
    age = rec.get("age_band") or "unknown age"
    gender = rec.get("gender", "Unknown")
    g = {"Male": "male", "Female": "female"}.get(gender, "person")
    loc = rec.get("last_seen_location") or "the mela grounds"
    desc = rec.get("physical_description")
    desc_s = f" Description: {desc}." if desc else ""
    return (f"Attention please. We are searching for {name}, a {g} aged {age}, "
            f"last seen near {loc}.{desc_s} If you have any information, please come "
            f"to the nearest Kho-Ya-Paya help center. Thank you.")


def render_worksheet(rec: dict, case_id: str = "PENDING",
                     center: str = "____________________",
                     triage: Triage | None = None,
                     candidates=None) -> str:
    """Render a printable plain-text worksheet. `candidates` is an optional DataFrame
    of cross-center matches already found for this report."""
    tr = triage or urgency_score(rec)
    line = "=" * 60
    L = [line,
         "   KHO-YA-PAYA UNIFIED  —  MISSING PERSON WORKSHEET",
         f"   Kumbh Mela 2026   |   Case: {case_id}",
         line,
         f"  PRIORITY: [ {tr.tier.upper()} ]   score {tr.score}/100",
         "  Reasons: " + "; ".join(tr.reasons),
         line,
         "  REPORT DETAILS",
         "-" * 60]
    for key, label in _FIELDS:
        val = str(rec.get(key, "") or "").strip()
        L.append(f"  {label:<20}: {val if val else '________________________  (ASK)'}")
    L += ["-" * 60,
          f"  Intake center : {center}",
          "  Taken by      : ____________________   Time: __________",
          "  Reporter sign : ____________________"]

    L += ["", "  CROSS-CENTER MATCHES (verify before acting)", "-" * 60]
    if candidates is not None and len(candidates):
        for _, c in candidates.head(5).iterrows():
            L.append(f"  [{c['score']:.2f}] {c['case_id']}  {c.get('name','') or '(no name)'}"
                     f"  @{c.get('last_seen_location','')}  /{c.get('reporting_center','')}")
        L.append("  -> If a match is confirmed, MERGE and notify both centers.")
    else:
        L.append("  None found above threshold. Circulate to all centers + PA announcement.")

    L += ["", "  PA ANNOUNCEMENT SCRIPT", "-" * 60]
    # wrap the announcement to ~58 chars
    words, cur = pa_announcement(rec).split(), ""
    for w in words:
        if len(cur) + len(w) + 1 > 58:
            L.append("  " + cur); cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        L.append("  " + cur)

    L += ["", line,
          "  Status:  [ ] Searching   [ ] Reunited   [ ] Hospital   [ ] Escalated",
          line]
    return "\n".join(L)


if __name__ == "__main__":
    from src.data import load_cases
    from src.triage import parse_intake
    df = load_cases()
    rec = parse_intake(
        "lost my mother, age 82, has dementia, wearing green saree, last seen Ramkund Ghat",
        locations=sorted(df["last_seen_location"].unique()),
        languages=sorted(df["language"].unique()))
    print(render_worksheet(rec, case_id="KMP-2027-XXXXX", center="Ramkund Kho-Ya-Paya Kendra"))

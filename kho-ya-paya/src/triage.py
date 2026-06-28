"""Phase 3 — Intake & Triage (accessibility-first, offline-capable).

Two pieces:
  1. parse_intake(text, language) — turn a free-text report (what a help-desk worker
     types as a family speaks, in any of the dataset's languages) into the structured
     schema. Pure rules + the dataset's own vocabulary, so it runs fully OFFLINE.
  2. urgency_score(record) — an explainable safeguarding-priority score.

Note on triage design: the dataset's resolution outcomes are ~uniform across age
bands and missing-info flags (open rate ~10-13%, median resolution ~2.6-3.0h
everywhere — see calibrate()). So triage is NOT a data-learned difficulty predictor;
it encodes a normative safeguarding policy (unaccompanied children, frail elderly,
medical cases, and no-contact reports get attention first), matching real missing-
persons protocol. calibrate() lets an operator confirm the data assumption.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from src.data import _norm_name, _norm_phone

# ---- vocabulary (extend per deployment); covers the dataset's domain ----
GENDER_WORDS = {
    "Male": ["father", "dad", "papa", "son", "boy", "man", "husband", "grandfather",
             "uncle", "brother", "pita", "beta", "ladka", "aadmi", "bhai", "dada"],
    "Female": ["mother", "mom", "mummy", "daughter", "girl", "woman", "wife",
               "grandmother", "aunt", "sister", "maa", "beti", "ladki", "aurat",
               "behen", "dadi", "patni"],
}
RELATION_WORDS = sum(GENDER_WORDS.values(), [])
MEDICAL_WORDS = ["injured", "hurt", "bleeding", "unwell", "sick", "ill", "diabetic",
                 "heart", "medicine", "medication", "wheelchair", "blind", "deaf",
                 "disabled", "unconscious", "pregnant", "fever", "beemar", "ghayal"]
DISORIENT_WORDS = ["dementia", "alzheimer", "confused", "disoriented", "memory",
                   "mentally", "special needs", "autistic", "nonverbal", "mute"]

AGE_BANDS = ["0-12", "13-17", "18-40", "41-60", "61-70", "71-80", "80+"]


def _age_to_band(age: int) -> str:
    for hi, band in [(12, "0-12"), (17, "13-17"), (40, "18-40"), (60, "41-60"),
                     (70, "61-70"), (80, "71-80")]:
        if age <= hi:
            return band
    return "80+"


def parse_intake(text: str, language: str = "",
                 locations: list[str] | None = None,
                 languages: list[str] | None = None) -> dict:
    """Extract structured fields from a free-text report. Offline, rule-based.

    `locations`/`languages` are the known vocabularies (pass the dataset's unique
    values) so we can fuzzy-match the last-seen place and detect language.
    """
    from rapidfuzz import fuzz, process

    t = text.strip()
    low = t.lower()
    out: dict = {"missing_person_name": "", "gender": "Unknown", "age_band": "",
                 "reporter_mobile": "", "last_seen_location": "", "language": language,
                 "physical_description": "", "remarks": "free-text intake"}

    # phone: Indian mobile, optional +91 / spaces / dashes
    m = re.search(r"(?:\+?91[\s-]?)?([6-9]\d{4}[\s-]?\d{5})", t)
    if m:
        out["reporter_mobile"] = "+91 " + re.sub(r"\D", "", m.group(1))

    # age: "75", "age 75", "75 years/saal/varsh", "about 8 year old"
    am = re.search(r"\b(\d{1,3})\s*(?:years?|yrs?|saal|varsh|year[\s-]?old)\b", low)
    if not am:
        am = re.search(r"\bage[d]?\s*(?:about|around|approx\.?)?\s*(\d{1,3})\b", low)
    if am:
        age = int(am.group(1))
        if 0 < age < 120:
            out["age_band"] = _age_to_band(age)

    # gender from relation/explicit words
    for g, words in GENDER_WORDS.items():
        if any(re.search(rf"\b{w}\b", low) for w in words):
            out["gender"] = g
            break

    # language detection against known list
    if not out["language"] and languages:
        for lg in languages:
            if lg.lower() in low:
                out["language"] = lg
                break

    # last seen: fuzzy match the strongest known location mentioned
    if locations:
        best = process.extractOne(t, locations, scorer=fuzz.token_set_ratio)
        if best and best[1] >= 80:
            out["last_seen_location"] = best[0]
        else:
            ls = re.search(r"(?:last seen|near|at|seen at)\s+([A-Z][\w\s]{2,30})", t)
            if ls:
                cand = process.extractOne(ls.group(1), locations, scorer=fuzz.token_set_ratio)
                if cand and cand[1] >= 60:
                    out["last_seen_location"] = cand[0]

    # name: "name is X" / "named X" / "<relation> X" (Title-cased run of 1-3 words)
    nm = re.search(r"(?:name(?:d| is)?|called)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})", t)
    if not nm:
        rel = "|".join(RELATION_WORDS)
        nm = re.search(rf"(?:{rel})\s+(?:named\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){{0,2}})", t)
    if nm:
        out["missing_person_name"] = nm.group(1).strip()

    # description: clothing / distinguishing marks
    dm = re.search(r"(wearing[\w\s,]+?)(?:\.|,? last seen|,? near|$)", low)
    desc_bits = []
    if dm:
        desc_bits.append(dm.group(1).strip())
    already = " ".join(desc_bits)
    for w in MEDICAL_WORDS + DISORIENT_WORDS:
        if re.search(rf"\b{w}\b", low) and w not in already:
            desc_bits.append(w)
    out["physical_description"] = "; ".join(dict.fromkeys(desc_bits))[:200]

    # normalized helpers (so the record drops straight into the matcher)
    out["name_norm"] = _norm_name(out["missing_person_name"])
    out["phone_norm"] = _norm_phone(out["reporter_mobile"])
    return out


# --------------------------- urgency scoring ---------------------------

@dataclass
class Triage:
    score: int
    tier: str
    reasons: list[str] = field(default_factory=list)


def urgency_score(rec: dict | pd.Series) -> Triage:
    """Explainable safeguarding-priority score (0-100) + tier + reasons."""
    g = lambda k: (rec.get(k) if isinstance(rec, dict) else rec.get(k, "")) or ""
    score = 10
    reasons: list[str] = []

    age = g("age_band")
    if age == "0-12":
        score += 45; reasons.append("Child (0-12): highest safeguarding priority")
    elif age == "13-17":
        score += 25; reasons.append("Minor (13-17)")
    elif age == "80+":
        score += 35; reasons.append("Very elderly (80+)")
    elif age == "71-80":
        score += 25; reasons.append("Elderly (71-80)")
    elif age == "61-70":
        score += 10; reasons.append("Senior (61-70)")

    desc = str(g("physical_description")).lower()
    status = str(g("status"))
    if status == "Transferred to hospital" or any(w in desc for w in MEDICAL_WORDS):
        score += 30; reasons.append("Medical need indicated")
    if any(w in desc for w in DISORIENT_WORDS):
        score += 25; reasons.append("Cognitive/communication vulnerability")

    no_name = not (g("missing_person_name") or g("name_norm"))
    no_phone = not (g("reporter_mobile") or g("phone_norm"))
    if no_name and no_phone:
        score += 20; reasons.append("No name AND no contact — hard to trace, escalate")
    elif no_phone:
        score += 8; reasons.append("No reporter contact number")
    if g("gender") == "Unknown":
        score += 5; reasons.append("Gender unknown")

    score = max(0, min(100, score))
    tier = ("Critical" if score >= 70 else "High" if score >= 50
            else "Medium" if score >= 30 else "Low")
    if not reasons:
        reasons.append("No elevated risk factors")
    return Triage(score=score, tier=tier, reasons=reasons)


def calibrate(df: pd.DataFrame) -> pd.DataFrame:
    """Confirm the data assumption: outcomes by triage tier (should be ~flat)."""
    rows = []
    for _, r in df.iterrows():
        rows.append(urgency_score(r).tier)
    tmp = df.assign(tier=rows, open=df["status"].isin(["Pending", "Unresolved"]))
    order = ["Critical", "High", "Medium", "Low"]
    out = (tmp.groupby("tier")
           .agg(n=("case_id", "size"), open_rate=("open", "mean"),
                med_resolution_h=("resolution_hours", "median")).round(3)
           .reindex([t for t in order if t in set(rows)]))
    return out.reset_index()


if __name__ == "__main__":
    from src.data import load_cases
    df = load_cases()
    sample = ("Please help, lost my father named Ramesh Kumar, age about 78, "
              "wearing white dhoti, he is diabetic, last seen near Ramkund Ghat, "
              "we speak Telugu, my number is 9876543210")
    locs = sorted(df["last_seen_location"].unique())
    langs = sorted(df["language"].unique())
    parsed = parse_intake(sample, locations=locs, languages=langs)
    import json
    print("PARSED:\n", json.dumps({k: v for k, v in parsed.items()
                                   if not k.endswith("_norm")}, indent=2))
    tr = urgency_score(parsed)
    print(f"\nTRIAGE: {tr.tier} ({tr.score})")
    for r in tr.reasons:
        print("  -", r)
    print("\nCALIBRATION (outcomes by tier — expect ~flat):")
    print(calibrate(df).to_string(index=False))

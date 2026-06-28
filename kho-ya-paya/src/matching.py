"""Phase 1 — Cross-center matching engine (entity resolution).

The real product need: a report filed at Center A must be findable from Center B.
This module scores how likely two reports describe the same person, ranks candidate
matches for a query, and clusters likely duplicates for a human-review queue.

Note on evaluation: the dataset's `is_duplicate_report` flag is NOT recoverable from
the features (duplicate rows are statistically indistinguishable from the background —
see PLAN.md / data-quality note). We therefore evaluate with a controlled perturbation
test that builds *known* duplicate pairs, which honestly measures the matcher's ability.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd
from rapidfuzz import fuzz

# Weighted blend. Name dominates; phone is a strong corroborator; geo/demo add support.
WEIGHTS = {
    "name": 0.45,
    "phone": 0.20,
    "last_seen": 0.10,
    "age": 0.08,
    "gender": 0.05,
    "desc": 0.12,
}


def _sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return fuzz.token_set_ratio(a, b) / 100.0


def score_pair(a: pd.Series, b: pd.Series) -> tuple[float, dict]:
    """Return (overall_score in 0..1, per-signal breakdown).

    Weights for signals that are unavailable on a row (no name, no phone) are
    redistributed across the signals that *are* present, so sparse reports aren't
    unfairly penalised.
    """
    parts: dict[str, float] = {}
    active: dict[str, float] = {}

    if a["name_norm"] and b["name_norm"]:
        parts["name"] = _sim(a["name_norm"], b["name_norm"])
        active["name"] = WEIGHTS["name"]
    if a["phone_norm"] and b["phone_norm"]:
        parts["phone"] = 1.0 if a["phone_norm"] == b["phone_norm"] else 0.0
        active["phone"] = WEIGHTS["phone"]
    if a["physical_description"] and b["physical_description"]:
        parts["desc"] = _sim(a["physical_description"].lower(), b["physical_description"].lower())
        active["desc"] = WEIGHTS["desc"]

    # demographic / geo signals are always present
    parts["last_seen"] = 1.0 if a["last_seen_location"] == b["last_seen_location"] else 0.0
    active["last_seen"] = WEIGHTS["last_seen"]
    parts["age"] = 1.0 if a["age_band"] == b["age_band"] else 0.0
    active["age"] = WEIGHTS["age"]
    parts["gender"] = 1.0 if a["gender"] == b["gender"] and a["gender"] != "Unknown" else 0.0
    active["gender"] = WEIGHTS["gender"]

    total_w = sum(active.values()) or 1.0
    score = sum(parts[k] * active[k] for k in active) / total_w
    return score, parts


def _block_keys(row: pd.Series) -> list[str]:
    """Cheap blocking keys so we only score plausible pairs, not all O(n^2)."""
    keys = []
    if row["phone_norm"]:
        keys.append("ph:" + row["phone_norm"])
    # gender + age + first 3 chars of first name token (phonetic-ish)
    first = row["name_norm"].split(" ")[0] if row["name_norm"] else ""
    keys.append(f"ga:{row['gender']}|{row['age_band']}|{first[:3]}")
    return keys


def find_candidates(query: pd.Series, registry: pd.DataFrame, top_k: int = 5,
                    min_score: float = 0.5) -> pd.DataFrame:
    """Rank registry records most likely to be the same person as `query`."""
    qkeys = set(_block_keys(query))
    seen = set()
    rows = []
    for _, cand in registry.iterrows():
        if cand["case_id"] == query.get("case_id"):
            continue
        if not (qkeys & set(_block_keys(cand))):
            continue
        if cand["case_id"] in seen:
            continue
        seen.add(cand["case_id"])
        s, parts = score_pair(query, cand)
        if s >= min_score:
            rows.append({
                "case_id": cand["case_id"],
                "score": round(s, 3),
                "name": cand["missing_person_name"],
                "gender": cand["gender"],
                "age_band": cand["age_band"],
                "last_seen_location": cand["last_seen_location"],
                "reporting_center": cand["reporting_center"],
                "status": cand["status"],
                "why": ", ".join(f"{k}={parts[k]:.2f}" for k in parts if parts[k] > 0),
            })
    out = pd.DataFrame(rows).sort_values("score", ascending=False) if rows else pd.DataFrame()
    return out.head(top_k)


# ----- duplicate clustering (human-review queue) -----

class _UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def cluster_duplicates(df: pd.DataFrame, threshold: float = 0.85) -> pd.DataFrame:
    """Find clusters of records likely describing the same person (>=2 reports).

    Returns one row per clustered record with a shared `cluster_id`.
    """
    idx = df.reset_index(drop=True)
    blocks: dict[str, list[int]] = {}
    for i, row in idx.iterrows():
        for k in _block_keys(row):
            blocks.setdefault(k, []).append(i)

    uf = _UF(len(idx))
    for members in blocks.values():
        if len(members) < 2 or len(members) > 200:  # skip giant noisy blocks
            continue
        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                i, j = members[a], members[b]
                s, _ = score_pair(idx.loc[i], idx.loc[j])
                if s >= threshold:
                    uf.union(i, j)

    idx["_root"] = [uf.find(i) for i in range(len(idx))]
    sizes = idx["_root"].value_counts()
    multi = set(sizes[sizes >= 2].index)
    clustered = idx[idx["_root"].isin(multi)].copy()
    roots = {r: f"DUP-{n+1:04d}" for n, r in enumerate(sorted(multi))}
    clustered["cluster_id"] = clustered["_root"].map(roots)
    cols = ["cluster_id", "case_id", "missing_person_name", "gender", "age_band",
            "last_seen_location", "reporting_center", "reported_at", "status"]
    return clustered[cols].sort_values(["cluster_id", "reported_at"])


# ----- honest evaluation via controlled perturbation -----

@dataclass
class EvalResult:
    n_pairs: int
    recall_at_1: float
    recall_at_5: float
    precision_at_thresh: float
    threshold: float


_FIRST_NAME_TYPOS = str.maketrans({"a": "aa", "i": "ee"})


def _perturb(row: pd.Series, rng) -> dict:
    """Make a realistic 'second report of the same person' at a different center."""
    r = row.to_dict()
    name = r["missing_person_name"]
    # introduce a spelling variant in ~70% of cases
    if name and rng.random() < 0.7:
        i = rng.randrange(len(name))
        name = name[:i] + name[i] + name[i:]  # double a character (common transliteration drift)
    r["missing_person_name"] = name
    # 40% of duplicate reports drop the phone (matches the 20% global missingness, amplified)
    if rng.random() < 0.4:
        r["reporter_mobile"] = ""
    return r


def build_perturbation_eval(df: pd.DataFrame, n: int = 150, seed: int = 42,
                            threshold: float = 0.7) -> EvalResult:
    """Create N known duplicate pairs by perturbing real records; measure recall/precision."""
    import random
    from src.data import _norm_name, _norm_phone

    rng = random.Random(seed)
    base = df[df["has_name"]].sample(min(n, df["has_name"].sum()), random_state=seed)

    hits1 = hits5 = 0
    tp = fp = 0
    centers = df["reporting_center"].unique().tolist()
    for _, orig in base.iterrows():
        pert = _perturb(orig, rng)
        # re-file at a different center
        others = [c for c in centers if c != orig["reporting_center"]]
        pert["reporting_center"] = rng.choice(others) if others else orig["reporting_center"]
        q = pd.Series(pert)
        q["name_norm"] = _norm_name(q["missing_person_name"])
        q["phone_norm"] = _norm_phone(q["reporter_mobile"])
        q["case_id"] = "QUERY"

        cands = find_candidates(q, df, top_k=5, min_score=0.0)
        if cands.empty:
            continue
        ids = cands["case_id"].tolist()
        if ids and ids[0] == orig["case_id"]:
            hits1 += 1
        if orig["case_id"] in ids:
            hits5 += 1
        # precision proxy: of the top candidate, is it the true original when above threshold?
        top = cands.iloc[0]
        if top["score"] >= threshold:
            if top["case_id"] == orig["case_id"]:
                tp += 1
            else:
                fp += 1

    n_eval = len(base)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    return EvalResult(
        n_pairs=n_eval,
        recall_at_1=round(hits1 / n_eval, 3),
        recall_at_5=round(hits5 / n_eval, 3),
        precision_at_thresh=round(precision, 3),
        threshold=threshold,
    )


if __name__ == "__main__":
    from src.data import load_cases
    df = load_cases()
    print("Running perturbation eval...")
    print(build_perturbation_eval(df, n=150))
    print("\nClustering duplicates (threshold 0.85)...")
    cl = cluster_duplicates(df, 0.85)
    print(f"clusters: {cl['cluster_id'].nunique()} | records in clusters: {len(cl)}")
    print(cl.head(8).to_string(index=False))

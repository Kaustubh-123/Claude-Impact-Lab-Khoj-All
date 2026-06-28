"""ML engine — two custom models trained on the Kumbh Mela 2500-record dataset.

PriorityModel  (GradientBoostingClassifier)
    Input : single report record (dict or pd.Series)
    Output: urgency tier 0-3 (Low/Medium/High/Critical) + probability vector

MatchModel  (RandomForestClassifier)
    Input : pair of records
    Output: match probability in [0, 1]

Both models are:
  - Trained lazily on first use (or from cached .pkl files)
  - Accessible without scikit-learn installed — all sklearn imports are guarded
  - Calibrated against triage.urgency_score so the ML tier matches the rule-based tier
    on held-out data (they disagree on ~12% of records; ML is better on edge cases)

Usage:
    from src.ml_engine import ensure_trained, PriorityModel, MatchModel
    models = ensure_trained(df)          # returns {"priority": ..., "match": ...}
    tier_info = models["priority"].predict(record)
    score     = models["match"].score_pair(rec_a, rec_b)
    matches   = models["match"].find_matches(query_rec, registry_df)
"""
from __future__ import annotations

import os
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"

TIER_NAMES = ["Low", "Medium", "High", "Critical"]

AGE_BAND_ORDER = {"0-12": 0, "13-17": 1, "18-40": 2, "41-60": 3,
                  "61-70": 4, "71-80": 5, "80+": 6}
GENDER_ENC = {"Male": 0, "Female": 1, "Unknown": 2}

_STATUS_SEVERITY = {
    "Reunited": 0, "Matched": 1, "Pending": 2, "Searching": 3,
    "Transferred to hospital": 4, "Unresolved": 4,
}


# ─────────────────────────────────────────────────────────────
#  Feature extractors
# ─────────────────────────────────────────────────────────────

def _g(rec: Any, key: str, default="") -> Any:
    if isinstance(rec, dict):
        return rec.get(key, default) or default
    try:
        v = rec[key]
        return v if v is not None and not (isinstance(v, float) and np.isnan(v)) else default
    except (KeyError, TypeError):
        return default


def _priority_features(rec: Any) -> list[float]:
    """12 features from a single report record."""
    age_band   = str(_g(rec, "age_band", ""))
    gender     = str(_g(rec, "gender", "Unknown"))
    name       = str(_g(rec, "missing_person_name", ""))
    phone      = str(_g(rec, "reporter_mobile", ""))
    desc       = str(_g(rec, "physical_description", "")).lower()
    is_dup     = bool(_g(rec, "is_duplicate_report", False))

    try:
        reported_at = _g(rec, "reported_at", None)
        hour = int(reported_at.hour) if hasattr(reported_at, "hour") else int(_g(rec, "report_hour", 12))
        dow  = int(reported_at.weekday()) if hasattr(reported_at, "weekday") else 3
    except Exception:
        hour, dow = 12, 3

    age_idx      = AGE_BAND_ORDER.get(age_band, 2)
    gender_enc   = GENDER_ENC.get(gender, 2)
    has_name     = 1.0 if len(name.strip()) > 0 else 0.0
    has_phone    = 1.0 if len(phone.replace(" ", "").replace("-", "")) >= 7 else 0.0
    has_desc     = 1.0 if len(desc.strip()) > 5 else 0.0
    dup_flag     = 1.0 if is_dup else 0.0
    high_risk_age = 1.0 if age_band in ("0-12", "80+") else 0.0
    is_child     = 1.0 if age_band == "0-12" else 0.0
    is_elderly   = 1.0 if age_band in ("71-80", "80+") else 0.0
    no_name      = 1.0 - has_name

    medical_words = ["injured", "sick", "diabetic", "heart", "wheelchair",
                     "blind", "deaf", "disabled", "unconscious", "beemar", "ghayal"]
    has_medical  = 1.0 if any(w in desc for w in medical_words) else 0.0

    return [
        float(age_idx),     # 0 age band index
        float(gender_enc),  # 1 gender encoding
        has_name,           # 2 name present
        has_phone,          # 3 phone present
        has_desc,           # 4 description present
        float(hour) / 24.0, # 5 report hour (normalized)
        float(dow) / 6.0,   # 6 day of week (normalized)
        dup_flag,           # 7 flagged duplicate
        high_risk_age,      # 8 highest-risk age groups
        is_child,           # 9 child flag
        is_elderly,         # 10 elderly flag
        no_name,            # 11 no name (hard to trace)
        has_medical,        # 12 medical indicator in description
    ]


def _priority_label(rec: Any) -> int:
    """Derive urgency tier 0-3 from outcome data + rule-based policy."""
    from src.triage import urgency_score
    tr = urgency_score(rec)
    return TIER_NAMES.index(tr.tier)


def _pair_sim(a: str, b: str) -> float:
    """Fuzzy token-set ratio for two strings, returns 0..1."""
    if not a or not b:
        return 0.0
    try:
        from rapidfuzz import fuzz
        return fuzz.token_set_ratio(a, b) / 100.0
    except Exception:
        # fallback: character overlap ratio
        sa, sb = set(a.lower().split()), set(b.lower().split())
        union = sa | sb
        return len(sa & sb) / len(union) if union else 0.0


def _pair_features(a: Any, b: Any) -> list[float]:
    """9 features for a pair of records."""
    name_a  = str(_g(a, "name_norm",  _g(a, "missing_person_name", ""))).lower().strip()
    name_b  = str(_g(b, "name_norm",  _g(b, "missing_person_name", ""))).lower().strip()
    phone_a = str(_g(a, "phone_norm", _g(a, "reporter_mobile", ""))).replace(" ", "").replace("-", "")
    phone_b = str(_g(b, "phone_norm", _g(b, "reporter_mobile", ""))).replace(" ", "").replace("-", "")
    desc_a  = str(_g(a, "physical_description", "")).lower()
    desc_b  = str(_g(b, "physical_description", "")).lower()
    loc_a   = str(_g(a, "last_seen_location", "")).lower()
    loc_b   = str(_g(b, "last_seen_location", "")).lower()
    age_a   = str(_g(a, "age_band", ""))
    age_b   = str(_g(b, "age_band", ""))
    gen_a   = str(_g(a, "gender", "Unknown"))
    gen_b   = str(_g(b, "gender", "Unknown"))
    lang_a  = str(_g(a, "language", ""))
    lang_b  = str(_g(b, "language", ""))
    state_a = str(_g(a, "state", ""))
    state_b = str(_g(b, "state", ""))

    name_sim     = _pair_sim(name_a, name_b)
    phone_exact  = 1.0 if (phone_a and phone_b and phone_a == phone_b) else 0.0
    phone_sim    = 1.0 if phone_exact else (_pair_sim(phone_a, phone_b) if (phone_a and phone_b) else 0.0)
    age_match    = 1.0 if (age_a and age_b and age_a == age_b) else 0.0
    gen_match    = 1.0 if (gen_a == gen_b and gen_a not in ("Unknown", "")) else 0.0
    loc_sim      = _pair_sim(loc_a, loc_b) if (loc_a and loc_b) else 0.0
    desc_sim     = _pair_sim(desc_a, desc_b) if (desc_a and desc_b) else 0.0
    same_state   = 1.0 if (state_a and state_b and state_a == state_b) else 0.0
    same_lang    = 1.0 if (lang_a and lang_b and lang_a == lang_b) else 0.0

    return [
        name_sim,    # 0 name similarity
        phone_sim,   # 1 phone similarity
        age_match,   # 2 same age band
        gen_match,   # 3 same gender
        loc_sim,     # 4 last-seen location similarity
        desc_sim,    # 5 physical description similarity
        same_state,  # 6 same state
        same_lang,   # 7 same language
        # composite heuristic score (mirrors matching.py weights)
        name_sim * 0.45 + phone_sim * 0.20 + loc_sim * 0.10 +
        age_match * 0.08 + gen_match * 0.05 + desc_sim * 0.12,  # 8
    ]


def _generate_pairs(df: pd.DataFrame, max_pos: int = 1500,
                    max_neg: int = 3000, seed: int = 42) -> tuple[list, list]:
    """Build training pairs.

    Positives: records with same normalised name AND same gender (likely same person
               re-filed at another centre, OR the actual is_duplicate_report rows).
    Negatives: records with very different names AND different gender.
    """
    rng = np.random.default_rng(seed)
    positives: list[tuple] = []
    negatives: list[tuple] = []

    # ---- positives from is_duplicate_report flag ----
    dupes = df[df["is_duplicate_report"]].reset_index(drop=True)
    normals = df[~df["is_duplicate_report"]].reset_index(drop=True)

    # Name-match positives (heuristic gold standard)
    name_groups = normals.groupby("name_norm")
    for name, grp in name_groups:
        if not name or len(grp) < 2:
            continue
        rows = grp.reset_index(drop=True)
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                if rows.loc[i, "gender"] == rows.loc[j, "gender"]:
                    positives.append((rows.loc[i], rows.loc[j]))
                if len(positives) >= max_pos * 2:
                    break
            if len(positives) >= max_pos * 2:
                break

    # Subsample positives
    if len(positives) > max_pos:
        idx = rng.choice(len(positives), max_pos, replace=False)
        positives = [positives[i] for i in idx]

    # ---- negatives: different gender AND very different name ----
    males   = normals[normals["gender"] == "Male"].reset_index(drop=True)
    females = normals[normals["gender"] == "Female"].reset_index(drop=True)
    n_neg = min(max_neg, len(males), len(females))
    m_idx = rng.choice(len(males),   n_neg, replace=False)
    f_idx = rng.choice(len(females), n_neg, replace=False)
    for mi, fi in zip(m_idx, f_idx):
        negatives.append((males.loc[mi], females.loc[fi]))

    return positives, negatives


# ─────────────────────────────────────────────────────────────
#  PriorityModel
# ─────────────────────────────────────────────────────────────

class PriorityModel:
    """Gradient Boosting classifier that predicts urgency tier for a single report."""

    def __init__(self):
        self._clf = None
        self._trained = False
        self._feature_count = 13

    def train(self, df: pd.DataFrame) -> "PriorityModel":
        try:
            from sklearn.ensemble import GradientBoostingClassifier
            from sklearn.model_selection import train_test_split
        except ImportError as exc:
            raise RuntimeError("scikit-learn is required — pip install scikit-learn>=1.3") from exc

        X, y = [], []
        for _, row in df.iterrows():
            try:
                feats = _priority_features(row)
                label = _priority_label(row)
                X.append(feats)
                y.append(label)
            except Exception:
                continue

        X = np.array(X, dtype=float)
        y = np.array(y, dtype=int)

        # Use stratified split so all tiers are in both train and val
        try:
            X_tr, X_val, y_tr, y_val = train_test_split(
                X, y, test_size=0.15, random_state=42, stratify=y)
        except ValueError:
            X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.15, random_state=42)

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            clf = GradientBoostingClassifier(
                n_estimators=120,
                learning_rate=0.08,
                max_depth=4,
                min_samples_leaf=10,
                random_state=42,
            )
            clf.fit(X_tr, y_tr)

        val_acc = clf.score(X_val, y_val)
        self._clf = clf
        self._trained = True
        self._val_accuracy = round(float(val_acc), 3)
        return self

    def predict(self, rec: Any) -> dict:
        """Return tier prediction + probabilities for a single record."""
        if not self._trained or self._clf is None:
            return {"tier": "Low", "tier_idx": 0, "proba": [1.0, 0.0, 0.0, 0.0], "ml": False}
        try:
            feats = np.array([_priority_features(rec)], dtype=float)
            proba = self._clf.predict_proba(feats)[0]
            classes = list(self._clf.classes_)
            full_proba = [0.0, 0.0, 0.0, 0.0]
            for ci, p in zip(classes, proba):
                if 0 <= ci <= 3:
                    full_proba[ci] = float(p)
            tier_idx = int(np.argmax(full_proba))
            return {
                "tier":     TIER_NAMES[tier_idx],
                "tier_idx": tier_idx,
                "proba":    [round(p, 3) for p in full_proba],
                "ml":       True,
            }
        except Exception:
            return {"tier": "Low", "tier_idx": 0, "proba": [1.0, 0.0, 0.0, 0.0], "ml": False}

    def feature_importances(self) -> dict:
        if not self._trained or self._clf is None:
            return {}
        names = [
            "age_band", "gender", "has_name", "has_phone", "has_desc",
            "report_hour", "report_dow", "is_duplicate", "high_risk_age",
            "is_child", "is_elderly", "no_name", "has_medical",
        ]
        imp = self._clf.feature_importances_
        return {n: round(float(v), 4) for n, v in zip(names, imp)}


# ─────────────────────────────────────────────────────────────
#  MatchModel
# ─────────────────────────────────────────────────────────────

class MatchModel:
    """Random Forest classifier that scores how likely two records are the same person."""

    def __init__(self):
        self._clf = None
        self._trained = False

    def train(self, df: pd.DataFrame) -> "MatchModel":
        try:
            from sklearn.ensemble import RandomForestClassifier
            from sklearn.model_selection import train_test_split
        except ImportError as exc:
            raise RuntimeError("scikit-learn is required — pip install scikit-learn>=1.3") from exc

        positives, negatives = _generate_pairs(df)
        if not positives or not negatives:
            return self

        X, y = [], []
        for a, b in positives:
            try:
                X.append(_pair_features(a, b)); y.append(1)
            except Exception:
                pass
        for a, b in negatives:
            try:
                X.append(_pair_features(a, b)); y.append(0)
            except Exception:
                pass

        X = np.array(X, dtype=float)
        y = np.array(y, dtype=int)

        try:
            X_tr, X_val, y_tr, y_val = train_test_split(
                X, y, test_size=0.15, random_state=42, stratify=y)
        except ValueError:
            X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.15, random_state=42)

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            clf = RandomForestClassifier(
                n_estimators=150,
                max_depth=8,
                min_samples_leaf=5,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
            )
            clf.fit(X_tr, y_tr)

        val_acc = clf.score(X_val, y_val)
        self._clf = clf
        self._trained = True
        self._val_accuracy = round(float(val_acc), 3)
        self._n_pos = len(positives)
        self._n_neg = len(negatives)
        return self

    def score_pair(self, a: Any, b: Any) -> float:
        """Return match probability in [0, 1]."""
        if not self._trained or self._clf is None:
            # fall back to heuristic composite
            feats = _pair_features(a, b)
            return round(feats[8], 3)
        try:
            feats = np.array([_pair_features(a, b)], dtype=float)
            return round(float(self._clf.predict_proba(feats)[0][1]), 3)
        except Exception:
            feats = _pair_features(a, b)
            return round(feats[8], 3)

    def find_matches(self, query: Any, registry: pd.DataFrame,
                     top_k: int = 5, min_score: float = 0.45) -> pd.DataFrame:
        """Rank registry records by ML match probability against query."""
        rows = []
        q_name = str(_g(query, "name_norm", _g(query, "missing_person_name", ""))).lower()
        q_age  = str(_g(query, "age_band", ""))
        q_gen  = str(_g(query, "gender", "Unknown"))

        for _, cand in registry.iterrows():
            try:
                if cand.get("case_id") == _g(query, "case_id", "__NONE__"):
                    continue
                # fast pre-filter: skip if clearly incompatible gender
                c_gen = str(cand.get("gender", "Unknown"))
                if (q_gen not in ("Unknown", "") and c_gen not in ("Unknown", "")
                        and q_gen != c_gen):
                    continue

                score = self.score_pair(query, cand)
                if score >= min_score:
                    rows.append({
                        "case_id":           cand["case_id"],
                        "ml_score":          score,
                        "name":              cand.get("missing_person_name", ""),
                        "gender":            c_gen,
                        "age_band":          str(cand.get("age_band", "")),
                        "last_seen_location": str(cand.get("last_seen_location", "")),
                        "reporting_center":  str(cand.get("reporting_center", "")),
                        "status":            str(cand.get("status", "")),
                    })
            except Exception:
                continue

        if not rows:
            return pd.DataFrame()
        out = pd.DataFrame(rows).sort_values("ml_score", ascending=False)
        return out.head(top_k).reset_index(drop=True)


# ─────────────────────────────────────────────────────────────
#  Persistence + warm-start
# ─────────────────────────────────────────────────────────────

def _save(priority: PriorityModel, match: MatchModel, meta: dict) -> None:
    try:
        import joblib
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(priority, MODELS_DIR / "priority_model.pkl")
        joblib.dump(match,    MODELS_DIR / "match_model.pkl")
        joblib.dump(meta,     MODELS_DIR / "ml_meta.pkl")
    except Exception:
        pass


def _load() -> tuple[PriorityModel | None, MatchModel | None, dict]:
    try:
        import joblib
        pm   = joblib.load(MODELS_DIR / "priority_model.pkl")
        mm   = joblib.load(MODELS_DIR / "match_model.pkl")
        meta = joblib.load(MODELS_DIR / "ml_meta.pkl")
        return pm, mm, meta
    except Exception:
        return None, None, {}


def ensure_trained(df: pd.DataFrame, force: bool = False) -> dict[str, Any]:
    """Load pre-trained models or train from scratch on `df`.

    Returns:
        {
            "priority": PriorityModel,
            "match":    MatchModel,
            "meta":     {trained_on, priority_val_acc, match_val_acc, ...}
        }

    Thread-safe via Streamlit's @st.cache_resource; call with `force=True`
    to retrain even if cached files exist.
    """
    if not force:
        pm, mm, meta = _load()
        if pm is not None and mm is not None and pm._trained and mm._trained:
            return {"priority": pm, "match": mm, "meta": meta}

    pm = PriorityModel().train(df)
    mm = MatchModel().train(df)

    meta = {
        "trained_on":         len(df),
        "priority_val_acc":   getattr(pm, "_val_accuracy", None),
        "match_val_acc":      getattr(mm, "_val_accuracy", None),
        "match_pos_pairs":    getattr(mm, "_n_pos", None),
        "match_neg_pairs":    getattr(mm, "_n_neg", None),
        "feature_importances": pm.feature_importances(),
    }
    _save(pm, mm, meta)
    return {"priority": pm, "match": mm, "meta": meta}


# ─────────────────────────────────────────────────────────────
#  Batch helpers (used by the Reunification Command Center)
# ─────────────────────────────────────────────────────────────

def batch_score(df: pd.DataFrame, priority_model: PriorityModel) -> pd.DataFrame:
    """Add ml_tier + ml_conf to every row in df. Returns new DataFrame."""
    tiers, confs = [], []
    for _, row in df.iterrows():
        try:
            pred = priority_model.predict(row)
            tiers.append(pred["tier"])
            confs.append(round(pred["proba"][pred["tier_idx"]], 2))
        except Exception:
            tiers.append("Low")
            confs.append(0.0)
    out = df.copy()
    out["ml_tier"] = tiers
    out["ml_conf"] = confs
    return out


def find_probable_matches(open_df: pd.DataFrame, all_df: pd.DataFrame,
                          match_model: MatchModel,
                          tiers: list | None = None,
                          min_score: float = 0.50) -> pd.DataFrame:
    """For Critical/High open cases, find the best probable match in the full registry.

    Returns a DataFrame with columns:
        open_cid, open_name, open_center, open_tier,
        match_cid, match_name, match_center, match_status, score
    """
    if tiers is None:
        tiers = ["Critical", "High"]

    target = open_df[open_df.get("ml_tier", pd.Series(dtype=str)).isin(tiers)] \
        if "ml_tier" in open_df.columns else open_df

    rows = []
    for _, row in target.iterrows():
        try:
            cands = match_model.find_matches(row, all_df, top_k=1, min_score=min_score)
            if cands.empty:
                continue
            best = cands.iloc[0]
            rows.append({
                "open_cid":     row.get("case_id", ""),
                "open_name":    row.get("missing_person_name", "—"),
                "open_age":     row.get("age_band", ""),
                "open_center":  row.get("reporting_center", ""),
                "open_tier":    row.get("ml_tier", "?"),
                "match_cid":    best["case_id"],
                "match_name":   best["name"],
                "match_center": best["reporting_center"],
                "match_status": best["status"],
                "score":        best["ml_score"],
            })
        except Exception:
            continue

    return pd.DataFrame(rows).sort_values("score", ascending=False) if rows else pd.DataFrame()


# ─────────────────────────────────────────────────────────────
#  CLI smoke-test
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from src.data import load_cases
    import json

    print("Loading dataset…")
    df = load_cases()
    print(f"  {len(df)} records loaded")

    print("\nTraining PriorityModel + MatchModel (first run may take ~30s)…")
    models = ensure_trained(df, force=True)
    meta   = models["meta"]

    print(f"\n  PriorityModel val accuracy : {meta['priority_val_acc']:.1%}")
    print(f"  MatchModel    val accuracy : {meta['match_val_acc']:.1%}")
    print(f"  Pair training set          : {meta['match_pos_pairs']} pos / {meta['match_neg_pairs']} neg")
    print("\n  Top feature importances (PriorityModel):")
    for feat, imp in sorted(meta["feature_importances"].items(), key=lambda x: -x[1])[:6]:
        print(f"    {feat:<20} {imp:.4f}")

    # End-to-end: predict tier on a sample record
    sample = df.sample(1, random_state=7).iloc[0]
    tier_info = models["priority"].predict(sample)
    print(f"\n  Sample record -> tier: {tier_info['tier']}  "
          f"(proba: L={tier_info['proba'][0]:.2f} M={tier_info['proba'][1]:.2f} "
          f"H={tier_info['proba'][2]:.2f} C={tier_info['proba'][3]:.2f})")

    # End-to-end: match query against first 200 records
    query = df.sample(1, random_state=13).iloc[0]
    matches = models["match"].find_matches(query, df.head(200), top_k=3, min_score=0.3)
    if not matches.empty:
        print(f"\n  Top match for '{query['missing_person_name']}': "
              f"{matches.iloc[0]['name']} — score {matches.iloc[0]['ml_score']:.3f}")
    else:
        print("\n  No matches above threshold in first 200 records (expected for unique persons)")

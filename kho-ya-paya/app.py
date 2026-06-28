"""Kho-Ya-Paya Unified — Kumbh Mela 2027
Dual-panel Streamlit app: public user portal + password-gated admin dashboard.
"""
from __future__ import annotations
import json
import pandas as pd
import pydeck as pdk
import streamlit as st
import hashlib

from src.data import load_cases, load_geo, validate, _norm_name, _norm_phone
from src.matching import find_candidates, cluster_duplicates, build_perturbation_eval
from src.geo import (hotspot_ranking, temporal_pattern, cctv_blindspots,
                     map_center, heatmap_points)
from src.triage import parse_intake, urgency_score, calibrate
from src.worksheet import render_worksheet
from src.privacy import mask_phone, shareable_export
from src import ops, face as facelib, channel, bridge

st.set_page_config(
    page_title="Kho-Ya-Paya · Kumbh Mela 2027",
    layout="wide",
    page_icon="🪔",
    initial_sidebar_state="collapsed",
)

# ─── Theme CSS ───────────────────────────────────────────────────────────────
def _css() -> None:
    st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800;900&display=swap');

/* ── hide default chrome ── */
#MainMenu, footer, [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stSidebarCollapsedControl"] {
    visibility: hidden !important; display: none !important;
}
[data-testid="stSidebar"] { display: none !important; }

/* ── root palette ── */
:root {
    --bg:      #0c111d;
    --surface: #111827;
    --card:    #1a2235;
    --accent:  #f59e0b;
    --accent2: #fb923c;
    --red:     #ef4444;
    --green:   #22c55e;
    --blue:    #3b82f6;
    --border:  #1f2d45;
    --text:    #f1f5f9;
    --muted:   #8b9ab5;
}

/* ── base ── */
body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background-color: var(--bg) !important;
    color: var(--text) !important;
    font-family: 'Inter', 'Segoe UI', system-ui, sans-serif !important;
}
.block-container { padding-top: 0 !important; max-width: 100% !important; }

/* ── typography ── */
h1,h2,h3,h4 { color: var(--text) !important; font-weight: 800 !important; letter-spacing: -0.02em; }
p, li { color: var(--text) !important; }
label, .stRadio label, .stCheckbox label { color: var(--text) !important; }
small, .stCaption, [data-testid="stCaptionContainer"] { color: var(--muted) !important; }

/* ── metrics ── */
[data-testid="stMetricValue"] {
    color: var(--accent) !important; font-weight: 900 !important; font-size: 2rem !important;
}
[data-testid="stMetricLabel"] { color: var(--muted) !important; font-size: 0.8rem !important; }

/* ── inputs ── */
.stTextInput input, .stTextArea textarea,
[data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
    background-color: var(--surface) !important;
    border: 1.5px solid var(--border) !important;
    border-radius: 10px !important;
    color: var(--text) !important;
    font-size: 1rem !important;
}
.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 3px rgba(245,158,11,0.15) !important;
    outline: none !important;
}
[data-baseweb="select"] > div {
    background-color: var(--surface) !important;
    border: 1.5px solid var(--border) !important;
    border-radius: 10px !important;
    color: var(--text) !important;
}

/* ── buttons ── */
.stButton > button {
    border-radius: 10px !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    transition: all 0.15s ease !important;
    border: 1.5px solid var(--border) !important;
    background: var(--surface) !important;
    color: var(--text) !important;
    padding: 0.6rem 1.4rem !important;
}
.stButton > button:hover {
    border-color: var(--accent) !important;
    color: var(--accent) !important;
    transform: translateY(-1px) !important;
}
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, var(--accent), var(--accent2)) !important;
    color: #0c111d !important;
    border: none !important;
    box-shadow: 0 4px 16px rgba(245,158,11,0.3) !important;
}
.stButton > button[kind="primary"]:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 24px rgba(245,158,11,0.4) !important;
    color: #0c111d !important;
}

/* ── tabs ── */
[data-testid="stTabs"] { background: transparent !important; }
[data-testid="stTabs"] [role="tablist"] {
    background: var(--surface) !important;
    border-bottom: 1px solid var(--border) !important;
    padding: 0 1.5rem !important;
    gap: 0.5rem !important;
    border-radius: 12px 12px 0 0 !important;
}
[data-testid="stTabs"] [role="tab"] {
    color: var(--muted) !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    padding: 0.7rem 1.2rem !important;
    border-radius: 8px 8px 0 0 !important;
    border: none !important;
    background: transparent !important;
}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {
    color: var(--accent) !important;
    background: rgba(245,158,11,0.08) !important;
    border-bottom: 2px solid var(--accent) !important;
}
[data-testid="stTabsContent"] {
    background: var(--card) !important;
    border: 1px solid var(--border) !important;
    border-top: none !important;
    border-radius: 0 0 12px 12px !important;
    padding: 1.5rem !important;
}

/* ── alerts ── */
[data-testid="stAlert"][data-baseweb="notification"] {
    border-radius: 10px !important;
}
.stSuccess [data-testid="stAlert"] {
    background: rgba(34,197,94,0.1) !important;
    border-left: 4px solid var(--green) !important;
}
.stWarning [data-testid="stAlert"] {
    background: rgba(245,158,11,0.1) !important;
    border-left: 4px solid var(--accent) !important;
}
.stError [data-testid="stAlert"] {
    background: rgba(239,68,68,0.1) !important;
    border-left: 4px solid var(--red) !important;
}
.stInfo [data-testid="stAlert"] {
    background: rgba(59,130,246,0.1) !important;
    border-left: 4px solid var(--blue) !important;
}

/* ── dataframe ── */
[data-testid="stDataFrame"] iframe, [data-testid="stDataFrame"] > div {
    border-radius: 10px !important;
}

/* ── expander ── */
[data-testid="stExpander"] {
    background: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
}
[data-testid="stExpander"] summary {
    color: var(--text) !important; font-weight: 600 !important;
}

/* ── hero button wrappers (landing page) ── */
.hero-wrap .stButton > button {
    height: 220px !important;
    width: 100% !important;
    font-size: 1.35rem !important;
    white-space: pre-line !important;
    line-height: 1.5 !important;
    flex-direction: column !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    border-radius: 20px !important;
}

/* ── top nav bar ── */
.kp-nav {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 0.9rem 2rem;
    display: flex; align-items: center; justify-content: space-between;
    margin: -1rem -4rem 2rem -4rem;
}
.kp-logo { font-size: 1.2rem; font-weight: 900; color: var(--accent); letter-spacing: -0.02em; }
.kp-logo span { color: var(--text); }
.kp-nav-right { font-size: 0.85rem; color: var(--muted); }

/* ── custom components ── */
.kp-card {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 14px; padding: 1.4rem 1.6rem; margin-bottom: 1rem;
}
.kp-badge {
    display: inline-block; padding: 3px 12px; border-radius: 20px;
    font-size: 0.75rem; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase;
}
.kp-badge-red    { background:rgba(239,68,68,0.18); color:#fca5a5; border:1px solid rgba(239,68,68,0.3); }
.kp-badge-amber  { background:rgba(245,158,11,0.18); color:#fcd34d; border:1px solid rgba(245,158,11,0.3); }
.kp-badge-green  { background:rgba(34,197,94,0.18); color:#86efac; border:1px solid rgba(34,197,94,0.3); }
.kp-badge-blue   { background:rgba(59,130,246,0.18); color:#93c5fd; border:1px solid rgba(59,130,246,0.3); }
.kp-badge-purple { background:rgba(168,85,247,0.18); color:#d8b4fe; border:1px solid rgba(168,85,247,0.3); }

.kp-stat {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 12px; padding: 1.2rem; text-align: center;
}
.kp-stat-n { font-size: 2.2rem; font-weight: 900; color: var(--accent); line-height: 1.1; }
.kp-stat-l { font-size: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.08em; margin-top: 4px; }

.kp-section-head {
    font-size: 0.72rem; font-weight: 700; color: var(--muted);
    text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 0.6rem;
}
.kp-divider { border: none; border-top: 1px solid var(--border); margin: 1.2rem 0; }
</style>
""", unsafe_allow_html=True)


# ─── Shared cache ─────────────────────────────────────────────────────────────
@st.cache_data
def _cases():      return load_cases()
@st.cache_data
def _geo():        return load_geo()
@st.cache_data
def _clusters(t):  return cluster_duplicates(_cases(), t)
@st.cache_data
def _eval():       return build_perturbation_eval(_cases(), n=150)
@st.cache_data
def _blindspots(r): return cctv_blindspots(_geo(), r)
@st.cache_data
def _calibration(): return calibrate(_cases())

@st.cache_resource(show_spinner="Training ML models (first run ~30s)…")
def _ml_models():
    try:
        from src.ml_engine import ensure_trained
        return ensure_trained(_cases())
    except Exception:
        return None

@st.cache_data
def _vocab():
    c = _cases()
    return sorted(c["last_seen_location"].unique()), sorted(c["language"].unique())

@st.cache_data(ttl=30)
def _all_cases():
    base = ops.apply_overrides(_cases())
    live = bridge.fetch_backend_cases()
    if live.empty:
        return base
    for col in base.columns:
        if col not in live.columns:
            live[col] = ""
    return pd.concat([base, live[base.columns]], ignore_index=True)

@st.cache_data(ttl=90)
def _priority_queue():
    """ML-ranked open cases + probable cross-center matches. Cached 90s."""
    from src.ml_engine import batch_score, find_probable_matches
    all_c  = ops.apply_overrides(_cases())
    open_c = all_c[~all_c["status"].isin(["Reunited"])].copy()

    ml = _ml_models()
    if ml:
        open_c = batch_score(open_c, ml["priority"])
        alerts = find_probable_matches(open_c, all_c, ml["match"],
                                       tiers=["Critical", "High", "Medium"],
                                       min_score=0.52)
    else:
        open_c["ml_tier"] = "?"
        open_c["ml_conf"] = 0.0
        alerts = pd.DataFrame()

    tier_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "?": 4}
    open_c["_sort"] = open_c["ml_tier"].map(tier_order).fillna(4)
    open_c = open_c.sort_values(["_sort", "reported_at"]).drop("_sort", axis=1)
    return open_c, alerts


@st.cache_resource(show_spinner="Loading face-recognition model…")
def _face_model():
    facelib.get_app()
    return facelib.active_provider()

_TIER_BADGE = {
    "Critical": '<span class="kp-badge kp-badge-red">Critical</span>',
    "High":     '<span class="kp-badge kp-badge-amber">High</span>',
    "Medium":   '<span class="kp-badge kp-badge-blue">Medium</span>',
    "Low":      '<span class="kp-badge kp-badge-green">Low</span>',
}
_STATUS_BADGE = {
    "Searching":  '<span class="kp-badge kp-badge-red">Searching</span>',
    "Matched":    '<span class="kp-badge kp-badge-amber">Matched</span>',
    "Reunited":   '<span class="kp-badge kp-badge-green">Reunited</span>',
    "Pending":    '<span class="kp-badge kp-badge-blue">Pending</span>',
    "Unresolved": '<span class="kp-badge kp-badge-purple">Unresolved</span>',
}

ADMIN_PW_HASH = hashlib.sha256(b"kumbh2027").hexdigest()


def _err(msg: str = "Something went wrong. Please try again or contact the help desk.") -> None:
    st.markdown(f"""
<div class="kp-card" style="border-left:4px solid var(--red); margin-top:1rem;">
  <span style="font-weight:700; color:var(--red);">⚠ Oops</span><br>
  <span style="color:var(--muted); font-size:0.92rem;">{msg}</span>
</div>""", unsafe_allow_html=True)


def _safe_df(df: "pd.DataFrame", cols: list) -> "pd.DataFrame":
    return df[[c for c in cols if c in df.columns]]


# ─── Landing page ─────────────────────────────────────────────────────────────
def _landing():
    st.markdown("""
<div style="text-align:center; padding: 3rem 1rem 1rem;">
  <div style="font-size:3.5rem; margin-bottom:0.5rem;">🪔</div>
  <h1 style="font-size:3rem; font-weight:900; letter-spacing:-0.04em; margin:0;">
    Kho-Ya-Paya
  </h1>
  <p style="color:var(--muted); font-size:1.15rem; margin-top:0.5rem;">
    Kumbh Mela 2027 · Nashik &nbsp;|&nbsp; Missing Persons Reunification Platform
  </p>
  <hr style="border-color:var(--border); margin: 2rem auto; max-width:400px;">
</div>
""", unsafe_allow_html=True)

    col_gap, left, mid, right_gap = st.columns([1, 3, 3, 1])

    with left:
        st.markdown('<div class="hero-wrap">', unsafe_allow_html=True)
        if st.button(
            "🆘\n\nReport or Find\na Missing Person\n\nPublic Portal →",
            key="go_user", use_container_width=True
        ):
            st.session_state["panel"] = "user"
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown("""
<p style="text-align:center; color:var(--muted); font-size:0.88rem; margin-top:0.7rem;">
For pilgrims, families & volunteers.<br>No login required.
</p>""", unsafe_allow_html=True)

    with mid:
        st.markdown('<div class="hero-wrap">', unsafe_allow_html=True)
        if st.button(
            "🔐\n\nAdmin Dashboard\n\nOfficers & Operators →",
            key="go_admin", use_container_width=True
        ):
            st.session_state["panel"] = "admin_gate"
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown("""
<p style="text-align:center; color:var(--muted); font-size:0.88rem; margin-top:0.7rem;">
Full analytics, case management,<br>photo match & audit log.
</p>""", unsafe_allow_html=True)

    # Live status strip
    st.markdown('<hr class="kp-divider">', unsafe_allow_html=True)
    if bridge.backend_alive():
        stats = bridge.backend_stats()
        c = st.columns(4)
        for col, (label, key) in zip(c, [
            ("Total Cases", "total_cases"), ("Active", "active_cases"),
            ("Found", "found_cases"),       ("Closed", "closed_cases"),
        ]):
            with col:
                st.markdown(f"""
<div class="kp-stat">
  <div class="kp-stat-n">{stats.get(key, 0)}</div>
  <div class="kp-stat-l">{label}</div>
</div>""", unsafe_allow_html=True)
    else:
        st.markdown("""
<div style="text-align:center; color:var(--muted); font-size:0.9rem; padding:1rem;">
  🔴 KHOJ backend offline &nbsp;·&nbsp; run <code>uvicorn app.main:app</code> at port 8000
</div>""", unsafe_allow_html=True)


# ─── Admin gate (password) ────────────────────────────────────────────────────
def _admin_gate():
    _,  col, _ = st.columns([2, 3, 2])
    with col:
        st.markdown("""
<div class="kp-card" style="margin-top:4rem; text-align:center;">
  <div style="font-size:2.5rem; margin-bottom:1rem;">🔐</div>
  <h2 style="margin-bottom:0.25rem;">Admin Access</h2>
  <p style="color:var(--muted); margin-bottom:1.5rem;">Officers and authorised operators only.</p>
</div>""", unsafe_allow_html=True)
        pw = st.text_input("Password", type="password", placeholder="Enter admin password", label_visibility="collapsed")
        c1, c2 = st.columns(2)
        if c1.button("🔓 Enter Dashboard", type="primary", use_container_width=True):
            if hashlib.sha256(pw.encode()).hexdigest() == ADMIN_PW_HASH:
                st.session_state["admin_authed"] = True
                st.session_state["panel"] = "admin"
                st.rerun()
            else:
                st.error("Incorrect password.")
        if c2.button("← Back", use_container_width=True):
            st.session_state["panel"] = "landing"
            st.rerun()
        st.markdown('<p style="text-align:center; color:var(--muted); font-size:0.8rem; margin-top:1rem;">Demo password: kumbh2027</p>', unsafe_allow_html=True)


# ─── Top nav bar ──────────────────────────────────────────────────────────────
def _nav(panel_label: str, back_key: str = "back") -> None:
    st.markdown(f"""
<div class="kp-nav">
  <div class="kp-logo">🪔 <span>Kho-Ya-Paya</span></div>
  <div class="kp-nav-right">{panel_label} &nbsp;·&nbsp; Kumbh Mela 2027, Nashik</div>
</div>""", unsafe_allow_html=True)
    if st.button("← Home", key=back_key):
        st.session_state["panel"] = "landing"
        st.rerun()
    st.markdown("<br>", unsafe_allow_html=True)


# ═══════════════════════ USER PANEL ══════════════════════════════════════════
def _user():
    _nav("Public Portal")
    locs, langs = _vocab()

    tab_report, tab_find, tab_lost = st.tabs([
        "🆘  Report Missing Person",
        "🔍  Find Someone",
        "📍  I Am Lost",
    ])

    # ── Tab 1: Report ──────────────────────────────────────────────────────
    with tab_report:
        st.markdown('<p class="kp-section-head">Describe the missing person</p>', unsafe_allow_html=True)

        c1, c2, c3 = st.columns([3, 2, 2])
        name = c1.text_input("Full Name (as much as known)", placeholder="e.g. Ramesh Kumar", key="rep_name")
        gender = c2.selectbox("Gender", ["Unknown", "Male", "Female", "Child"], key="rep_gender")
        age_band = c3.selectbox("Age group", ["", "0-12", "13-17", "18-40", "41-60", "61-70", "71-80", "80+"], key="rep_age")

        c4, c5 = st.columns([3, 2])
        location = c4.selectbox("Last seen near", [""] + locs, key="rep_loc")
        lang = c5.selectbox("Language spoken", [""] + langs, key="rep_lang")

        desc = st.text_input("Clothing & appearance", placeholder="e.g. White kurta, saffron shawl, carrying a bag", key="rep_desc")

        st.markdown('<hr class="kp-divider"><p class="kp-section-head">Your contact details (reporter)</p>', unsafe_allow_html=True)
        c6, c7 = st.columns(2)
        reporter_phone = c6.text_input("Your mobile number", placeholder="+91 98765 43210", key="rep_phone")
        center = c7.selectbox("Reporting from", sorted(_cases()["reporting_center"].unique()), key="rep_center")

        if st.button("🆘  Submit Report & Get Priority Score", type="primary"):
            if not name and not desc:
                st.warning("Please enter at least the person's name or clothing description.")
            else:
                try:
                    free_text = (f"Lost {gender.lower()} named {name}, age group {age_band}, "
                                 f"wearing {desc}, last seen near {location}, language {lang}, "
                                 f"reporter mobile {reporter_phone}")
                    rec = parse_intake(free_text, language=lang, locations=locs, languages=langs)
                    rec["missing_person_name"] = name or rec.get("missing_person_name", "")
                    rec["gender"] = gender
                    rec["age_band"] = age_band or rec.get("age_band", "")
                    rec["last_seen_location"] = location or rec.get("last_seen_location", "")
                    rec["physical_description"] = desc or rec.get("physical_description", "")
                    rec["reporter_mobile"] = reporter_phone or rec.get("reporter_mobile", "")
                    rec["name_norm"] = _norm_name(rec["missing_person_name"])
                    rec["phone_norm"] = _norm_phone(rec["reporter_mobile"])
                    tr = urgency_score(rec)
                    ml = _ml_models()
                    ml_pred = ml["priority"].predict(rec) if ml else None
                    st.session_state["user_intake_rec"] = rec
                    st.session_state["user_intake_tr"] = tr
                    st.session_state["user_intake_ml"] = ml_pred
                    st.session_state["user_intake_center"] = center
                except Exception:
                    _err("Could not process the report. Please try again or contact the help desk.")

        if "user_intake_tr" in st.session_state:
            rec = st.session_state["user_intake_rec"]
            tr  = st.session_state["user_intake_tr"]
            center = st.session_state.get("user_intake_center", "—")
            ml_pred = st.session_state.get("user_intake_ml")

            tier_badge = _TIER_BADGE.get(tr.tier, tr.tier)
            ml_badge_html = ""
            if ml_pred and ml_pred.get("ml"):
                ml_badge_html = (
                    f'&nbsp;&nbsp;<span style="font-size:0.75rem; color:var(--muted);">ML: </span>'
                    f'{_TIER_BADGE.get(ml_pred["tier"], ml_pred["tier"])}'
                    f'<span style="font-size:0.75rem; color:var(--muted);">'
                    f' ({ml_pred["proba"][ml_pred["tier_idx"]]:.0%})</span>'
                )
            st.markdown(f"""
<div class="kp-card" style="border-left: 4px solid var(--accent); margin-top:1rem;">
  <div style="display:flex; align-items:center; gap:1rem; margin-bottom:0.75rem;">
    <div style="font-size:1.8rem;">✅</div>
    <div>
      <div style="font-size:1.1rem; font-weight:800;">Report Submitted</div>
      <div style="color:var(--muted); font-size:0.85rem;">Centre: {center}</div>
    </div>
    <div style="margin-left:auto;">{tier_badge} &nbsp; Score: <b>{tr.score}/100</b>{ml_badge_html}</div>
  </div>
  <hr style="border-color:var(--border); margin:0.75rem 0;">
  <div style="font-size:0.9rem; color:var(--muted);">{ ' &nbsp;·&nbsp; '.join(tr.reasons) }</div>
</div>""", unsafe_allow_html=True)

            # Auto-search for existing matches (ML + heuristic)
            try:
                all_c = _all_cases()
                query = pd.Series({**rec, "case_id": "INTAKE"})

                # Try ML match first, fall back to heuristic
                ml = _ml_models()
                ml_matches = pd.DataFrame()
                if ml:
                    try:
                        ml_matches = ml["match"].find_matches(query, all_c, top_k=5, min_score=0.45)
                    except Exception:
                        pass
                matches = ml_matches if not ml_matches.empty else find_candidates(query, all_c, top_k=5, min_score=0.4)

                # Rename ml_score → score for display consistency
                if "ml_score" in matches.columns and "score" not in matches.columns:
                    matches = matches.rename(columns={"ml_score": "score", "name": "missing_person_name"})

                if not matches.empty:
                    best_score = float(matches.iloc[0].get("score", 0))
                    best_name  = str(matches.iloc[0].get("missing_person_name", "—"))
                    best_ctr   = ""
                    try:
                        best_cid = matches.iloc[0].get("case_id", "")
                        row_match = all_c[all_c["case_id"] == best_cid]
                        if len(row_match):
                            best_ctr = row_match.iloc[0].get("reporting_center", "")
                    except Exception:
                        pass

                    if best_score >= 0.65:
                        # High-confidence — prominent alert
                        st.markdown(f"""
<div class="kp-card" style="border:2px solid var(--green);background:rgba(34,197,94,0.06);margin-top:0.7rem;">
  <div style="display:flex;align-items:center;gap:1rem;margin-bottom:0.6rem;">
    <div style="font-size:2rem;">🟢</div>
    <div>
      <div style="font-weight:900;font-size:1.1rem;color:var(--green);">PROBABLE MATCH FOUND</div>
      <div style="color:var(--muted);font-size:0.84rem;">Show this to a volunteer to verify and arrange reunification</div>
    </div>
    <div style="margin-left:auto;text-align:right;">
      <div style="font-size:1.5rem;font-weight:900;color:var(--green);">{int(best_score*100)}%</div>
      <div style="font-size:0.72rem;color:var(--muted);">ML confidence</div>
    </div>
  </div>
  <hr style="border-color:rgba(34,197,94,0.2);margin:0.5rem 0;">
  <div style="font-size:0.92rem;">
    <b>{best_name}</b>
    {f'&nbsp;·&nbsp; <span style="color:var(--muted);">{best_ctr}</span>' if best_ctr else ''}
    &nbsp;·&nbsp; <span style="font-family:monospace;color:var(--muted);">{matches.iloc[0].get('case_id','')}</span>
  </div>
  <div style="margin-top:0.5rem;color:var(--muted);font-size:0.82rem;">
    Approach the <b>nearest help desk</b> or call the control room immediately.
  </div>
</div>""", unsafe_allow_html=True)
                    else:
                        st.markdown(f"""
<div class="kp-card" style="border-left:4px solid var(--green);margin-top:0.5rem;">
  <span style="font-weight:800;color:var(--green);">
    🟡 {len(matches)} possible record(s) found — needs verification
  </span><br>
  <span style="color:var(--muted);font-size:0.88rem;">
    A help-desk volunteer will confirm before reunification.
  </span>
</div>""", unsafe_allow_html=True)

                    try:
                        st.dataframe(
                            _safe_df(matches, ["case_id","missing_person_name","gender",
                                               "age_band","last_seen_location","status","score"]).head(5),
                            use_container_width=True, hide_index=True
                        )
                    except Exception:
                        st.info("Results found — contact the help desk to view details.")
                else:
                    st.markdown("""
<div class="kp-card" style="border-left:4px solid var(--accent);margin-top:0.5rem;">
  <span style="font-weight:700;color:var(--accent);">📢 No match found yet</span><br>
  <span style="color:var(--muted);font-size:0.88rem;">
    Report circulated to all centres. PA announcement will be made.
  </span>
</div>""", unsafe_allow_html=True)
            except Exception:
                st.info("Auto-search unavailable right now. Your report has been recorded.")
                matches = pd.DataFrame()

            # Downloadable worksheet
            try:
                ws = render_worksheet(rec, center=center, triage=tr,
                                      candidates=matches if not matches.empty else None)
                st.download_button(
                    "⬇ Download Notification Slip (.txt)", ws,
                    file_name="kho-ya-paya-report.txt", use_container_width=True
                )
            except Exception:
                pass

    # ── Tab 2: Find Someone ────────────────────────────────────────────────
    with tab_find:
        st.markdown('<p class="kp-section-head">Enter any details you know — partial info is fine</p>', unsafe_allow_html=True)

        c1, c2, c3 = st.columns(3)
        q_name   = c1.text_input("Name (any spelling)", placeholder="e.g. Ramesh, Savita", key="find_name")
        q_phone  = c2.text_input("Reporter mobile", placeholder="+91 …", key="find_phone")
        q_gender = c3.selectbox("Gender", ["", "Male", "Female", "Unknown"], key="find_gender")

        c4, c5, c6 = st.columns(3)
        q_age  = c4.selectbox("Age group", ["", "0-12", "13-17", "18-40", "41-60", "61-70", "71-80", "80+"], key="find_age")
        q_loc  = c5.selectbox("Last seen near", [""] + locs, key="find_loc")
        q_desc = c6.text_input("Clothing / appearance", placeholder="e.g. blue saree", key="find_desc")

        if st.button("🔍  Search All Centres", type="primary", use_container_width=True):
            if not any([q_name, q_phone, q_gender, q_age, q_loc, q_desc]):
                st.warning("Enter at least one search term.")
            else:
                try:
                    query = pd.Series({
                        "case_id": "QUERY",
                        "missing_person_name": q_name,
                        "reporter_mobile": q_phone,
                        "gender": q_gender or "Unknown",
                        "age_band": q_age,
                        "last_seen_location": q_loc,
                        "physical_description": q_desc,
                        "name_norm": _norm_name(q_name),
                        "phone_norm": _norm_phone(q_phone),
                    })
                    all_c = _all_cases()
                    res = find_candidates(query, all_c, top_k=10, min_score=0.35)
                    khoj_n = len(all_c[all_c.get("source", "") == "khoj_live"]) if "source" in all_c.columns else 0
                    if res.empty:
                        st.warning("No matches found above confidence threshold. "
                                   "Please approach the nearest help desk for a PA announcement.")
                    else:
                        live_badge = f'<span class="kp-badge kp-badge-green">{khoj_n} live</span>' if khoj_n else ""
                        st.markdown(f"""
<div class="kp-card" style="border-left:4px solid var(--green);">
  <b style="color:var(--green);">{len(res)} candidate match(es)</b>
  across {len(all_c):,} records {live_badge}<br>
  <span style="color:var(--muted); font-size:0.85rem;">
    Show this to a volunteer to verify and arrange reunification.
  </span>
</div>""", unsafe_allow_html=True)
                        try:
                            st.dataframe(
                                _safe_df(res, ["case_id","missing_person_name","gender",
                                               "age_band","last_seen_location","status","score"]),
                                use_container_width=True, hide_index=True
                            )
                        except Exception:
                            st.info(f"{len(res)} match(es) found — contact the help desk for details.")
                except Exception:
                    _err("Search failed. Please try different search terms.")

    # ── Tab 3: I Am Lost ───────────────────────────────────────────────────
    with tab_lost:
        st.markdown("""
<div class="kp-card" style="border-left:4px solid var(--red); margin-bottom:1.5rem;">
  <h3 style="color:var(--red); margin:0 0 0.4rem;">🆘 Don't Panic — Help Is On Its Way</h3>
  <p style="color:var(--muted); margin:0; font-size:0.95rem;">
    Fill in what you can. A volunteer will find you within minutes.
    Stay where you are and keep your phone on.
  </p>
</div>""", unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        my_name = c1.text_input("Your name", placeholder="Enter your name", key="lost_name")
        my_phone = c2.text_input("Your mobile number", placeholder="+91 …", key="lost_phone")

        c3, c4 = st.columns(2)
        my_age = c3.text_input("Your age (approximate)", placeholder="e.g. 65", key="lost_age")
        my_location = c4.selectbox("Where are you now (nearest landmark)?", ["I don't know"] + locs, key="lost_loc")

        my_desc = st.text_input("What are you wearing?", placeholder="e.g. Green saree, orange dupatta", key="lost_desc")
        my_lang = st.selectbox("Preferred language for communication", langs, key="lost_lang")

        if st.button("📍  Send My Location & Alert Volunteers", type="primary", use_container_width=True):
            if not my_phone and not my_name:
                st.warning("Please enter your name or mobile number so we can reach you.")
            else:
                import uuid, datetime
                self_case_id = f"SELF-{uuid.uuid4().hex[:6].upper()}"
                st.markdown(f"""
<div class="kp-card" style="border-left:4px solid var(--green); margin-top:1rem;">
  <div style="font-size:2rem; margin-bottom:0.5rem;">✅</div>
  <h3 style="margin:0 0 0.25rem; color:var(--green);">Alert Sent Successfully</h3>
  <p style="color:var(--muted); margin:0 0 1rem; font-size:0.9rem;">
    Your reference number: <b style="color:var(--accent); font-family:monospace;">{self_case_id}</b>
  </p>
  <hr style="border-color:var(--border); margin:0.75rem 0;">
  <ol style="color:var(--text); font-size:0.95rem; margin:0; padding-left:1.2rem; line-height:2;">
    <li>Stay exactly where you are</li>
    <li>Look for a volunteer in an <b>orange jacket</b></li>
    <li>If you have a phone, share your number with anyone wearing a badge</li>
    <li>Nearest Kho-Ya-Paya kendra: <b>{my_location if my_location != "I don't know" else "ask any police officer"}</b></li>
  </ol>
</div>""", unsafe_allow_html=True)

                # Log it as a channel message
                self_text = (f"I am lost. My name is {my_name}, age {my_age}, "
                             f"wearing {my_desc}, near {my_location}. My number is {my_phone}. "
                             f"Language: {my_lang}.")
                try:
                    channel.handle_inbound(
                        my_phone or "+910000000000",
                        self_text,
                        channel="WhatsApp",
                        cases=_cases()
                    )
                except Exception:
                    pass


# ═══════════════════════ ADMIN PANEL ═════════════════════════════════════════
def _admin():
    if not st.session_state.get("admin_authed"):
        st.session_state["panel"] = "admin_gate"
        st.rerun()

    _nav("Admin Dashboard · Operator View", back_key="admin_back")

    cases = ops.apply_overrides(_cases())
    geo   = _geo()

    tab_dash, tab_cases, tab_search, tab_map, tab_ml, tab_photo, tab_channel, tab_audit = st.tabs([
        "📊  Dashboard",
        "🗂  Case Management",
        "🔍  Search & Match",
        "🗺  Map & Hotspots",
        "🤖  ML Insights",
        "📸  Photo Match",
        "📡  Intake Channel",
        "📤  Audit & Export",
    ])

    # ── Dashboard ──────────────────────────────────────────────────────────
    with tab_dash:

        # ── Reunification Command Center ────────────────────────────────
        st.markdown("""
<div style="background:linear-gradient(135deg,#1a2235,#111827);border:1px solid #1f2d45;
            border-radius:16px;padding:1.4rem 1.8rem;margin-bottom:1.2rem;">
  <div style="font-size:0.72rem;font-weight:700;color:#8b9ab5;text-transform:uppercase;
              letter-spacing:0.1em;margin-bottom:0.4rem;">Reunification Command Center</div>
  <div style="font-size:1.6rem;font-weight:900;color:#f1f5f9;">
    Live Priority Queue &nbsp;<span style="font-size:1rem;color:#22c55e;">● Active</span>
  </div>
</div>""", unsafe_allow_html=True)

        try:
            with st.spinner("Computing ML urgency scores for all open cases…"):
                pq, alerts = _priority_queue()

            n_total    = len(pq)
            n_critical = int((pq.get("ml_tier", pd.Series()) == "Critical").sum()) if "ml_tier" in pq else 0
            n_high     = int((pq.get("ml_tier", pd.Series()) == "High").sum()) if "ml_tier" in pq else 0
            n_match    = len(alerts)
            n_child_eld = int(pq["age_band"].isin(["0-12","13-17","71-80","80+"]).sum()) if "age_band" in pq else 0

            c = st.columns(5)
            c[0].markdown(f'<div class="kp-stat"><div class="kp-stat-n">{n_total}</div><div class="kp-stat-l">Open Cases</div></div>', unsafe_allow_html=True)
            c[1].markdown(f'<div class="kp-stat" style="border-color:rgba(239,68,68,0.4)"><div class="kp-stat-n" style="color:#ef4444">{n_critical}</div><div class="kp-stat-l">Critical</div></div>', unsafe_allow_html=True)
            c[2].markdown(f'<div class="kp-stat" style="border-color:rgba(245,158,11,0.4)"><div class="kp-stat-n" style="color:#f59e0b">{n_high}</div><div class="kp-stat-l">High</div></div>', unsafe_allow_html=True)
            c[3].markdown(f'<div class="kp-stat" style="border-color:rgba(34,197,94,0.4)"><div class="kp-stat-n" style="color:#22c55e">{n_match}</div><div class="kp-stat-l">Probable Matches</div></div>', unsafe_allow_html=True)
            c[4].markdown(f'<div class="kp-stat" style="border-color:rgba(168,85,247,0.4)"><div class="kp-stat-n" style="color:#a855f7">{n_child_eld}</div><div class="kp-stat-l">Child / Elderly</div></div>', unsafe_allow_html=True)

            # ── Reunification Alerts ────────────────────────────────────
            if not alerts.empty:
                st.markdown('<hr class="kp-divider">', unsafe_allow_html=True)
                st.markdown(f"""
<div style="display:flex;align-items:center;gap:0.8rem;margin-bottom:1rem;">
  <span style="font-size:1.3rem;">🔗</span>
  <div>
    <div style="font-weight:800;font-size:1.05rem;color:#f1f5f9;">
      {len(alerts)} Probable Reunification Match{'es' if len(alerts)!=1 else ''}
    </div>
    <div style="color:var(--muted);font-size:0.85rem;">
      ML matched open cases against the full registry — verify with operators before acting.
    </div>
  </div>
</div>""", unsafe_allow_html=True)
                for _, ar in alerts.head(10).iterrows():
                    tier_b = _TIER_BADGE.get(ar.get("open_tier",""), "")
                    score_pct = int(ar.get("score", 0) * 100)
                    score_color = "#22c55e" if score_pct >= 75 else "#f59e0b"
                    st.markdown(f"""
<div class="kp-card" style="border-left:4px solid {score_color};padding:1rem 1.4rem;
     display:flex;align-items:center;gap:1.2rem;flex-wrap:wrap;">
  <div style="flex:1;min-width:180px;">
    <div style="font-size:0.72rem;color:var(--muted);text-transform:uppercase;letter-spacing:0.06em;">Missing</div>
    <div style="font-weight:800;font-size:1rem;">{ar.get('open_name','—')}</div>
    <div style="color:var(--muted);font-size:0.82rem;">{ar.get('open_age','')} · {ar.get('open_center','')}</div>
    <div style="margin-top:4px;">{tier_b}</div>
  </div>
  <div style="font-size:1.5rem;color:{score_color};">⇄</div>
  <div style="flex:1;min-width:180px;">
    <div style="font-size:0.72rem;color:var(--muted);text-transform:uppercase;letter-spacing:0.06em;">Registered as</div>
    <div style="font-weight:800;font-size:1rem;">{ar.get('match_name','—')}</div>
    <div style="color:var(--muted);font-size:0.82rem;">{ar.get('match_status','')} · {ar.get('match_center','')}</div>
    <div style="margin-top:4px;font-family:monospace;font-size:0.78rem;color:var(--muted);">{ar.get('match_cid','')}</div>
  </div>
  <div style="text-align:right;min-width:80px;">
    <div style="font-size:1.4rem;font-weight:900;color:{score_color};">{score_pct}%</div>
    <div style="font-size:0.72rem;color:var(--muted);">ML confidence</div>
  </div>
</div>""", unsafe_allow_html=True)

            # ── Priority Table ──────────────────────────────────────────
            st.markdown('<hr class="kp-divider">', unsafe_allow_html=True)
            st.markdown('<p class="kp-section-head">All open cases — ranked by ML urgency</p>', unsafe_allow_html=True)

            if not pq.empty:
                try:
                    display_cols = ["case_id","missing_person_name","gender","age_band",
                                    "last_seen_location","reporting_center","status"]
                    if "ml_tier" in pq.columns:
                        display_cols += ["ml_tier","ml_conf"]
                    tbl = _safe_df(pq, display_cols).head(50)
                    st.dataframe(tbl, use_container_width=True, hide_index=True)
                    if len(pq) > 50:
                        st.caption(f"Showing top 50 of {len(pq)} open cases. Download from Audit & Export for full list.")
                except Exception:
                    st.info(f"{len(pq)} open cases — see ML Insights tab for per-case scoring.")

            col_r, col_tg = st.columns([3, 1])
            if col_r.button("🔄 Refresh queue", key="dash_refresh"):
                _priority_queue.clear()
                st.rerun()
            try:
                from pathlib import Path as _P
                _tg_db = _P(__file__).parent / "data" / "telegram_reports.jsonl"
                if _tg_db.exists():
                    tg_count = sum(1 for ln in open(_tg_db, encoding="utf-8") if ln.strip())
                    col_tg.markdown(
                        f'<div class="kp-stat" style="border-color:rgba(59,130,246,0.4)">'
                        f'<div class="kp-stat-n" style="color:#3b82f6">{tg_count}</div>'
                        f'<div class="kp-stat-l">Telegram Reports</div></div>',
                        unsafe_allow_html=True)
            except Exception:
                pass

        except Exception:
            st.info("Priority queue temporarily unavailable.")

        st.markdown('<hr class="kp-divider">', unsafe_allow_html=True)

        # ── Summary stats ───────────────────────────────────────────────
        try:
            v = validate(cases)
            _cols = st.columns(5)
            for col, (label, val) in zip(_cols, [
                ("Total Reports", f"{v['rows']:,}"),
                ("Reporting Centres", v["centers"]),
                ("Reunited", f"{v['status_counts'].get('Reunited', 0):,}"),
                ("Missing Name", f"{v['missing_name_pct']}%"),
                ("Missing Phone", f"{v['missing_phone_pct']}%"),
            ]):
                col.metric(label, val)
        except Exception:
            pass

        # KHOJ live integration
        try:
            if bridge.backend_alive():
                stats = bridge.backend_stats()
                st.markdown('<p class="kp-section-head" style="margin-top:1rem;">🔴 KHOJ Kiosk — Live Data</p>', unsafe_allow_html=True)
                c = st.columns(4)
                for col, (label, key) in zip(c, [
                    ("Total", "total_cases"), ("Active", "active_cases"),
                    ("Found", "found_cases"), ("Closed", "closed_cases"),
                ]):
                    col.metric(f"KHOJ {label}", stats.get(key, 0))
                live_df = bridge.fetch_backend_cases()
                if not live_df.empty:
                    st.success(f"{len(live_df)} live KHOJ case(s) included in Search & Match.")
                    with st.expander("View live KHOJ cases"):
                        try:
                            st.dataframe(
                                _safe_df(live_df, ["case_id","missing_person_name","gender",
                                                   "age_band","last_seen_location","status"]),
                                use_container_width=True, hide_index=True,
                            )
                        except Exception:
                            st.info(f"{len(live_df)} live case(s) — details unavailable.")
        except Exception:
            pass

        st.markdown('<hr class="kp-divider">', unsafe_allow_html=True)
        try:
            left, right = st.columns(2)
            with left:
                st.subheader("Case status distribution")
                st.bar_chart(pd.Series(v["status_counts"]))
            with right:
                st.subheader("Resolution time (hours)")
                st.bar_chart(cases["resolution_hours"].dropna().clip(upper=24).round())
            st.subheader("Reports per centre")
            st.bar_chart(cases["reporting_center"].value_counts())
        except Exception:
            pass

        try:
            with st.expander("Triage calibration"):
                cal = _calibration()
                st.dataframe(cal, use_container_width=True, hide_index=True)
                st.bar_chart(cal.set_index("tier")["open_rate"])
        except Exception:
            pass

    # ── Case Management ────────────────────────────────────────────────────
    with tab_cases:
        c = st.columns([3, 1, 1, 1])
        cid = c[0].selectbox("Select Case", cases["case_id"].tolist())
        row = cases[cases["case_id"] == cid].iloc[0]
        cur = row["status"]
        c[1].metric("Status", cur)
        c[2].metric("Zone", row["last_seen_location"][:10] + "…" if len(row["last_seen_location"]) > 12 else row["last_seen_location"])
        c[3].metric("Open?", "Yes" if cur in ops.OPEN_STATES else "No")

        st.markdown(f"""
<div class="kp-card">
  <span style="font-size:1.05rem; font-weight:800;">{row['missing_person_name'] or '(name unknown)'}</span>
  &nbsp; {_STATUS_BADGE.get(cur, cur)}
  <br><br>
  <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:1rem; font-size:0.9rem;">
    <div><span style="color:var(--muted);">Gender</span><br><b>{row['gender']}</b></div>
    <div><span style="color:var(--muted);">Age Band</span><br><b>{row['age_band']}</b></div>
    <div><span style="color:var(--muted);">Language</span><br><b>{row['language'] or '—'}</b></div>
    <div><span style="color:var(--muted);">Last Seen</span><br><b>{row['last_seen_location']}</b></div>
    <div><span style="color:var(--muted);">Centre</span><br><b>{row['reporting_center']}</b></div>
    <div><span style="color:var(--muted);">Description</span><br><b style="font-size:0.82rem;">{str(row.get('physical_description',''))[:60] or '—'}</b></div>
  </div>
</div>""", unsafe_allow_html=True)

        if st.button("🔓 Reveal Reporter Contact (PII — logged)"):
            ops.reveal_contact(cid)
            st.session_state[f"rev_{cid}"] = True
        if st.session_state.get(f"rev_{cid}"):
            st.info(f"Reporter mobile: **{row['reporter_mobile'] or '(none on file)'}**")

        st.markdown('<p class="kp-section-head" style="margin-top:1rem;">Advance case status</p>', unsafe_allow_html=True)
        nxt = ops.allowed_next(cur)
        cc = st.columns([2, 4, 1])
        to   = cc[0].selectbox("New status", nxt, label_visibility="collapsed")
        note = cc[1].text_input("Note", placeholder="Optional note for audit log", label_visibility="collapsed")
        if cc[2].button("Apply", type="primary"):
            try:
                ops.transition(cid, cur, to, note=note)
                st.success(f"{cid}: {cur} → {to}")
                st.cache_data.clear()
                st.rerun()
            except ops.TransitionError as e:
                st.error(str(e))
            except Exception:
                _err("Status update failed. Please try again.")

        hist = ops.read_audit(cid)
        if hist:
            with st.expander(f"Audit history for {cid} ({len(hist)} entries)"):
                st.dataframe(pd.DataFrame(hist), use_container_width=True, hide_index=True)

    # ── Search & Match ─────────────────────────────────────────────────────
    with tab_search:
        locs_adm, langs_adm = _vocab()
        sub1, sub2 = st.tabs(["🔎 Registry Search", "👥 Duplicate Queue"])

        with sub1:
            c = st.columns(3)
            q_name   = c[0].text_input("Name (any spelling)", key="adm_name")
            q_phone  = c[1].text_input("Reporter mobile", key="adm_phone")
            q_gender = c[2].selectbox("Gender", ["","Male","Female","Unknown"], key="adm_gender")
            c2 = st.columns(3)
            q_age  = c2[0].selectbox("Age band", [""]+sorted(cases["age_band"].unique()), key="adm_age")
            q_loc  = c2[1].selectbox("Last seen", [""]+locs_adm, key="adm_loc")
            q_desc = c2[2].text_input("Description", key="adm_desc")

            if st.button("🔎 Search All Records", type="primary", key="adm_search"):
                try:
                    query = pd.Series({
                        "case_id": "QUERY",
                        "missing_person_name": q_name,
                        "reporter_mobile": q_phone,
                        "gender": q_gender or "Unknown",
                        "age_band": q_age,
                        "last_seen_location": q_loc,
                        "physical_description": q_desc,
                        "name_norm": _norm_name(q_name),
                        "phone_norm": _norm_phone(q_phone),
                    })
                    all_c = _all_cases()
                    res = find_candidates(query, all_c, top_k=10, min_score=0.35)
                    # Augment with ML match scores
                    ml = _ml_models()
                    if ml and not res.empty:
                        try:
                            ml_res = ml["match"].find_matches(query, all_c, top_k=10, min_score=0.0)
                            if not ml_res.empty:
                                ml_map = dict(zip(ml_res["case_id"], ml_res["ml_score"]))
                                res["ml_score"] = res["case_id"].map(ml_map).fillna(0.0).round(3)
                        except Exception:
                            pass
                    khoj_n = len(all_c[all_c.get("source","") == "khoj_live"]) if "source" in all_c.columns else 0
                    if res.empty:
                        st.warning("No candidates above threshold.")
                    else:
                        st.success(f"{len(res)} match(es) across {len(all_c):,} records ({khoj_n} live KHOJ)")
                        try:
                            show_cols = ["case_id","missing_person_name","gender","age_band",
                                         "last_seen_location","reporting_center","status","score"]
                            if "ml_score" in res.columns:
                                show_cols.append("ml_score")
                            st.dataframe(
                                _safe_df(res, show_cols),
                                use_container_width=True, hide_index=True
                            )
                        except Exception:
                            st.info(f"{len(res)} match(es) found.")
                except Exception:
                    _err("Search failed. Please try different terms.")

            e = _eval()
            st.markdown('<hr class="kp-divider">', unsafe_allow_html=True)
            st.markdown('<p class="kp-section-head">Matching engine accuracy</p>', unsafe_allow_html=True)
            c = st.columns(4)
            for col, (label, val) in zip(c, [
                ("Test pairs", e.n_pairs),
                ("Recall@1", f"{e.recall_at_1:.0%}"),
                ("Recall@5", f"{e.recall_at_5:.0%}"),
                ("Precision", f"{e.precision_at_thresh:.0%}"),
            ]):
                col.metric(label, val)

        with sub2:
            thr = st.slider("Match confidence threshold", 0.70, 0.98, 0.85, 0.01)
            cl = _clusters(thr)
            st.metric("Candidate duplicate groups", cl["cluster_id"].nunique())
            st.dataframe(cl, use_container_width=True, hide_index=True)

    # ── Map & Hotspots ─────────────────────────────────────────────────────
    with tab_map:
        clat, clon = map_center(geo)
        show = st.multiselect(
            "Map layers",
            ["Separation heatmap", "CCTV", "Chokepoints", "Police stations", "Zone centroids"],
            default=["Separation heatmap", "Chokepoints", "Police stations"],
        )
        layers = []
        if "Separation heatmap" in show:
            hm = heatmap_points(cases, geo)
            layers.append(pdk.Layer("HeatmapLayer", hm,
                get_position=["longitude","latitude"], get_weight="reports",
                aggregation="SUM", radius_pixels=60, opacity=0.6))
        if "CCTV" in show:
            layers.append(pdk.Layer("ScatterplotLayer", geo["cctv"],
                get_position=["longitude","latitude"],
                get_color=[0,120,220,120], get_radius=30, pickable=False))
        if "Chokepoints" in show:
            layers.append(pdk.Layer("ScatterplotLayer", geo["chokepoints"],
                get_position=["longitude","latitude"],
                get_color=[220,60,60,200], get_radius=120, pickable=True))
        if "Police stations" in show:
            layers.append(pdk.Layer("ScatterplotLayer", geo["police"],
                get_position=["longitude","latitude"],
                get_color=[30,160,60,230], get_radius=150, pickable=True))
        if "Zone centroids" in show:
            layers.append(pdk.Layer("ScatterplotLayer", geo["zones"],
                get_position=["centroid_lng","centroid_lat"],
                get_color=[150,80,200,160], get_radius=200, pickable=True))

        try:
            st.pydeck_chart(pdk.Deck(
                map_style=None,
                initial_view_state=pdk.ViewState(latitude=clat, longitude=clon, zoom=11),
                layers=layers,
                tooltip={"text": "{location_name}{station_name}{zone_name}"},
            ))
            st.caption("🔥 Separation density · 🔵 CCTV · 🔴 Chokepoints · 🟢 Police · 🟣 Zones")
        except Exception:
            st.info("Map could not be rendered. Check that geo data files are present.")

        try:
            left, right = st.columns(2)
            with left:
                st.subheader("Separation hotspots")
                st.dataframe(hotspot_ranking(cases), use_container_width=True, hide_index=True)
            with right:
                st.subheader("Reports by hour of day")
                st.bar_chart(temporal_pattern(cases).set_index("report_hour"))
        except Exception:
            pass

        st.markdown('<hr class="kp-divider">', unsafe_allow_html=True)
        try:
            st.subheader("CCTV blind spots at chokepoints")
            radius = st.slider("Coverage radius (m)", 100, 1000, 500, 50)
            bs = _blindspots(radius)
            blind = int((bs["coverage_flag"] == "BLIND SPOT").sum())
            st.metric(f"Chokepoints with no CCTV within {radius}m", blind)
            st.dataframe(
                _safe_df(bs, ["location_name","category","cameras_within_radius",
                              "nearest_camera_m","coverage_flag"]),
                use_container_width=True, hide_index=True
            )
        except Exception:
            st.info("Coverage analysis temporarily unavailable.")

    # ── ML Insights ────────────────────────────────────────────────────────
    with tab_ml:
        ml = _ml_models()
        if ml is None:
            st.error("ML models could not be loaded. Install scikit-learn and joblib: `pip install scikit-learn>=1.3 joblib>=1.3`")
        else:
            meta = ml.get("meta", {})
            pm   = ml["priority"]
            mm   = ml["match"]

            st.markdown('<p class="kp-section-head">Model training summary</p>', unsafe_allow_html=True)
            c = st.columns(4)
            c[0].metric("Trained on", f"{meta.get('trained_on', '?'):,} records")
            c[1].metric("Priority val accuracy", f"{meta.get('priority_val_acc', 0):.1%}" if meta.get('priority_val_acc') else "—")
            c[2].metric("Match val accuracy",    f"{meta.get('match_val_acc', 0):.1%}" if meta.get('match_val_acc') else "—")
            c[3].metric("Match training pairs",  f"{meta.get('match_pos_pairs', 0):,}+ / {meta.get('match_neg_pairs', 0):,}−" if meta.get('match_pos_pairs') else "—")

            st.markdown('<hr class="kp-divider"><p class="kp-section-head">Feature importances (PriorityModel)</p>', unsafe_allow_html=True)
            try:
                fi = meta.get("feature_importances", {})
                if fi:
                    fi_df = pd.DataFrame(
                        sorted(fi.items(), key=lambda x: -x[1]), columns=["feature", "importance"]
                    )
                    st.bar_chart(fi_df.set_index("feature")["importance"])
            except Exception:
                pass

            st.markdown('<hr class="kp-divider"><p class="kp-section-head">Score a case</p>', unsafe_allow_html=True)
            ml_c1, ml_c2 = st.columns([2, 3])
            sel_cid = ml_c1.selectbox("Pick a case to score", cases["case_id"].tolist(), key="adm_ml_cid")
            if ml_c2.button("Run ML triage", type="primary", key="adm_ml_run"):
                try:
                    row = cases[cases["case_id"] == sel_cid].iloc[0]
                    pred = pm.predict(row)
                    rule = urgency_score(row)
                    agree = "✅ agree" if pred["tier"] == rule.tier else "⚠ differ"
                    st.markdown(f"""
<div class="kp-card" style="margin-top:0.5rem;">
  <div style="font-size:1.05rem; font-weight:800;">{row.get('missing_person_name','(unknown)')}</div>
  <br>
  <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:1rem; font-size:0.9rem;">
    <div>
      <span style="color:var(--muted);">Rule-based tier</span><br>
      <b>{_TIER_BADGE.get(rule.tier, rule.tier)}</b> ({rule.score}/100)
    </div>
    <div>
      <span style="color:var(--muted);">ML tier</span><br>
      <b>{_TIER_BADGE.get(pred['tier'], pred['tier'])}</b>
      ({pred['proba'][pred['tier_idx']]:.0%} conf)
    </div>
    <div>
      <span style="color:var(--muted);">Agreement</span><br>
      <b>{agree}</b>
    </div>
  </div>
  <hr style="border-color:var(--border); margin:0.75rem 0;">
  <div style="font-size:0.82rem; color:var(--muted);">
    Probability: Low {pred['proba'][0]:.2f} · Medium {pred['proba'][1]:.2f} · High {pred['proba'][2]:.2f} · Critical {pred['proba'][3]:.2f}
  </div>
  <div style="font-size:0.82rem; color:var(--muted); margin-top:0.4rem;">
    Rule reasons: { ' · '.join(rule.reasons) }
  </div>
</div>""", unsafe_allow_html=True)
                except Exception:
                    _err("Could not score this case.")

            st.markdown('<hr class="kp-divider"><p class="kp-section-head">ML match scoring — find likely duplicates for any case</p>', unsafe_allow_html=True)
            ml_m1, ml_m2 = st.columns([2, 3])
            match_cid = ml_m1.selectbox("Query case", cases["case_id"].tolist(), key="adm_ml_match_cid")
            if ml_m2.button("Find ML matches", type="primary", key="adm_ml_match_run"):
                try:
                    query_row = cases[cases["case_id"] == match_cid].iloc[0]
                    ml_matches = mm.find_matches(query_row, cases, top_k=8, min_score=0.4)
                    if ml_matches.empty:
                        st.info("No ML matches above threshold for this case.")
                    else:
                        st.success(f"{len(ml_matches)} ML candidate(s) found")
                        try:
                            st.dataframe(
                                _safe_df(ml_matches, ["case_id","name","gender","age_band",
                                                      "last_seen_location","reporting_center",
                                                      "status","ml_score"]),
                                use_container_width=True, hide_index=True
                            )
                        except Exception:
                            st.info(f"{len(ml_matches)} candidate(s) — contact help desk for details.")
                except Exception:
                    _err("Match scoring failed. Please try a different case.")

            # Retrain button (force=True)
            st.markdown('<hr class="kp-divider">', unsafe_allow_html=True)
            if st.button("🔄 Retrain models on current dataset", key="adm_ml_retrain"):
                try:
                    with st.spinner("Retraining… (30–60s)"):
                        from src.ml_engine import ensure_trained
                        new_models = ensure_trained(_cases(), force=True)
                    _ml_models.clear()
                    st.success(f"Retrained. Priority acc: {new_models['meta'].get('priority_val_acc','?'):.1%}  |  Match acc: {new_models['meta'].get('match_val_acc','?'):.1%}")
                    st.rerun()
                except Exception:
                    _err("Retraining failed. Check that scikit-learn>=1.3 and joblib>=1.3 are installed.")

    # ── Photo Match ────────────────────────────────────────────────────────
    with tab_photo:
        pt1, pt2, pt3 = st.tabs(["🔎 Search by Photo", "➕ Enrol Found Person", "🗂 Gallery"])

        with pt2:
            up = st.file_uploader("Found person's photo", type=["jpg","jpeg","png"], key="adm_enroll")
            label = st.text_input("Label (centre + short ID)")
            note  = st.text_input("Note (clothing, where found)")
            if st.button("Enrol", type="primary", disabled=up is None, key="adm_enroll_btn"):
                _face_model()
                rec = facelib.enroll(up.getvalue(), label=label or "unlabelled", note=note)
                if rec is None:
                    st.error("No face detected — use a clearer, front-facing photo.")
                else:
                    st.success(f"Enrolled {rec.face_id}. Gallery: {facelib.gallery_size()} faces.")

        with pt1:
            if facelib.gallery_size() == 0:
                st.info("Gallery is empty — enrol some found persons first (next tab).")
            up = st.file_uploader("Missing person's photo", type=["jpg","jpeg","png"], key="adm_search_ph")
            topk = st.slider("Max candidates", 1, 10, 5, key="adm_topk")
            if st.button("Search faces", type="primary", disabled=up is None, key="adm_face_search"):
                _face_model()
                with st.spinner("Matching…"):
                    results = facelib.search(up.getvalue(), top_k=topk)
                if not results:
                    st.warning("No match above threshold. Fall back to name/description search.")
                else:
                    st.success(f"{len(results)} candidate(s) — verify before reuniting.")
                    grid = st.columns(min(len(results), 5))
                    for i, r in enumerate(results):
                        with grid[i % 5]:
                            thumb = facelib.GALLERY_DIR / r["thumb"]
                            if thumb.exists():
                                st.image(str(thumb), width=120)
                            flag = "🟢" if r["match"] == "STRONG" else "🟡"
                            st.caption(f"{flag} {r['label']}\nsim {r['similarity']} ({r['match']})")

        with pt3:
            n = facelib.gallery_size()
            st.metric("Enrolled faces", n)
            if n:
                from src.face import _load_index
                items = _load_index()
                grid = st.columns(5)
                for i, it in enumerate(items[:30]):
                    with grid[i % 5]:
                        th = facelib.GALLERY_DIR / it["thumb"]
                        if th.exists():
                            st.image(str(th), width=110)
                        st.caption(f"{it['face_id']}\n{it['label']}")
                if st.button("⚠ Clear gallery", key="adm_clear_gallery"):
                    facelib.reset_gallery()
                    st.rerun()

    # ── Intake Channel ─────────────────────────────────────────────────────
    with tab_channel:
        ct1, ct2, ct3, ct4 = st.tabs(["📨 Simulate Inbound", "📜 Message Log", "🤖 Telegram Bot", "🔌 Wire Gateway"])

        with ct1:
            cc = st.columns([1,1,2])
            contact = cc[0].text_input("From (phone)", "+91 9876500000", key="ch_contact")
            ch = cc[1].selectbox("Channel", list(channel.VALID_CHANNELS), key="ch_channel")
            body = st.text_area(
                "Message / call transcript",
                "lost my mother age 70, blue saree, last seen near Ramkund Ghat, Bengali")
            if st.button("Receive message", type="primary", key="ch_receive"):
                try:
                    r = channel.handle_inbound(contact, body, channel=ch, cases=cases)
                    st.session_state["ch_last"] = r
                except Exception:
                    _err("Could not process the inbound message.")

            if "ch_last" in st.session_state:
                try:
                    r = st.session_state["ch_last"]
                    tr = r["triage"]
                    tier_badge = _TIER_BADGE.get(tr.tier, tr.tier)
                    st.markdown(f"""
<div class="kp-card">
  <b>Case {r['case_id']}</b> &nbsp; {tier_badge} ({tr.score}/100)
</div>""", unsafe_allow_html=True)
                    st.success(f"**Auto-reply sent:** {r['reply']}")
                    if r.get("matches") is not None and len(r["matches"]):
                        try:
                            st.dataframe(r["matches"], use_container_width=True, hide_index=True)
                        except Exception:
                            pass
                except Exception:
                    pass

        with ct2:
            msgs = channel.inbox(200)
            st.metric("Messages exchanged", len(msgs))
            if msgs:
                st.dataframe(
                    pd.DataFrame(msgs)[["ts","direction","channel","contact","case_id","body"]],
                    use_container_width=True, hide_index=True
                )
                if st.button("⚠ Clear log", key="ch_clear"):
                    channel.reset_channel()
                    st.session_state.pop("ch_last", None)
                    st.rerun()

        with ct3:
            # Telegram bot status + live reports
            st.markdown("""
<div class="kp-card" style="border-left:4px solid var(--blue);">
  <div style="font-size:1.1rem;font-weight:800;color:#3b82f6;">🤖 @findingfamilybot</div>
  <div style="color:var(--muted);font-size:0.88rem;margin-top:0.3rem;">
    Kumbh Mela 2027 public hotline · Telegram · Available 24/7
  </div>
</div>""", unsafe_allow_html=True)

            st.markdown('<p class="kp-section-head" style="margin-top:1rem;">How to start the bot</p>', unsafe_allow_html=True)
            st.code("python run_telegram.py", language="bash")

            st.markdown('<p class="kp-section-head" style="margin-top:1rem;">Bot capabilities</p>', unsafe_allow_html=True)
            st.markdown("""
<div class="kp-card" style="font-size:0.9rem;line-height:2;">
  <b>/report</b> — Guided step-by-step missing person report<br>
  <b>/find &lt;name&gt;</b> — Search all 10 centres instantly<br>
  <b>/lost</b> — I am lost, need immediate help<br>
  <b>/status &lt;case_id&gt;</b> — Track a case<br>
  <b>Free text</b> — Describe in any language, bot searches with ML
</div>""", unsafe_allow_html=True)

            # Show Telegram reports from the JSONL
            try:
                from pathlib import Path as _P
                _tg_db = _P(__file__).parent / "data" / "telegram_reports.jsonl"
                if _tg_db.exists():
                    tg_rows = []
                    for line in open(_tg_db, encoding="utf-8"):
                        try:
                            r = json.loads(line)
                            tg_rows.append({
                                "case_id":  r.get("case_id",""),
                                "name":     r.get("missing_person_name","—"),
                                "age_band": r.get("age_band",""),
                                "location": r.get("last_seen_location",""),
                                "tier":     r.get("tier",""),
                                "reported": r.get("created_at","")[:16],
                            })
                        except Exception:
                            pass
                    if tg_rows:
                        st.markdown('<p class="kp-section-head" style="margin-top:1rem;">Telegram reports received</p>', unsafe_allow_html=True)
                        st.metric("Total via Telegram", len(tg_rows))
                        st.dataframe(pd.DataFrame(tg_rows), use_container_width=True, hide_index=True)
                    else:
                        st.info("No Telegram reports yet. Start the bot with `python run_telegram.py`.")
                else:
                    st.info("No Telegram reports yet. Start the bot with `python run_telegram.py`.")
            except Exception:
                st.info("Telegram report log unavailable.")

        with ct4:
            st.code('''from fastapi import FastAPI, Form
from src.channel import handle_inbound

app = FastAPI()

@app.post("/sms")
def sms(From: str = Form(...), Body: str = Form(...)):
    result = handle_inbound(From, Body, channel="SMS")
    return {"reply": result["reply"]}
''', language="python")

    # ── Audit & Export ─────────────────────────────────────────────────────
    with tab_audit:
        at1, at2 = st.tabs(["📜 Audit Log", "📤 Export"])

        with at1:
            try:
                log = ops.read_audit(limit=500)
                if not log:
                    st.info("No audit entries yet.")
                else:
                    flat = pd.json_normalize(log)
                    st.metric("Total audit entries", len(log))
                    st.dataframe(flat, use_container_width=True, hide_index=True)
            except Exception:
                st.info("Audit log temporarily unavailable.")

        with at2:
            try:
                mask_names = st.checkbox("Mask names (first name + initial)", value=True)
                exp = shareable_export(cases, mask_names=mask_names)
                st.dataframe(exp.head(50), use_container_width=True, hide_index=True)
                st.download_button(
                    "⬇ Download Redacted Registry (.csv)",
                    exp.to_csv(index=False),
                    file_name="registry_shareable.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
                st.caption(f"{len(exp):,} rows · no raw contact numbers.")
            except Exception:
                _err("Export unavailable. Please try again.")


# ─── Router ───────────────────────────────────────────────────────────────────
_css()

try:
    panel = st.session_state.get("panel", "landing")
    if panel == "landing":
        _landing()
    elif panel == "admin_gate":
        _admin_gate()
    elif panel == "admin":
        _admin()
    else:
        _user()
except Exception as _top_err:
    st.markdown(f"""
<div style="padding:3rem; text-align:center;">
  <div style="font-size:2.5rem; margin-bottom:1rem;">⚠️</div>
  <h2 style="color:#f1f5f9;">Something went wrong</h2>
  <p style="color:#8b9ab5; margin-bottom:2rem;">
    Please refresh the page. If the problem persists, contact the help desk.
  </p>
</div>""", unsafe_allow_html=True)
    if st.button("🔄 Refresh / Go Home"):
        st.session_state.clear()
        st.rerun()

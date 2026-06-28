---
title: Kho-Ya-Paya Unified
emoji: 🔍
colorFrom: blue
colorTo: red
sdk: docker
pinned: false
---

# Kho-Ya-Paya Unified

A unified missing-persons platform for the **Nashik–Trimbakeshwar Simhastha Kumbh Mela 2026**,
built on the Claude Impact Lab synthetic dataset.

> The core problem (from the dataset): *"A found person registered at Center A is invisible
> to a family searching at Center B."* Reports are siloed across 10 centers with no shared
> search and no shared view of where separations happen.

This build delivers **Phases 0–6**: data foundation, a cross-center matching engine, a
map/hotspot module (with separation heatmap), an accessibility-first intake & triage flow,
an operations layer (case workflow + audit log + PII redaction), **photo-based
reunification via face recognition**, and a **non-smartphone SMS/voice intake channel** —
wired into one Streamlit app. See [`PLAN.md`](PLAN.md) for the full plan.

## Quick start
```bash
pip install -r requirements.txt
python download_data.py        # optional: re-fetch the CSVs into ./data
streamlit run app.py
```

## What's inside
| Page | What it does |
|---|---|
| **Overview** | KPIs, status funnel, resolution-time and per-center distributions |
| **Intake & Triage** | Free-text intake → structured fields → urgency tier → auto-search all centers → downloadable offline worksheet; triage calibration |
| **Search & Match** | Search the registry across all centers; duplicate review queue; matching-accuracy eval |
| **Intake Channel** | Simulate inbound SMS / IVR-voice / WhatsApp → parse → triage → search → auto-reply; message log; gateway wiring |
| **Photo Match** | Enrol found-person photos; search by a missing-person photo (InsightFace/ArcFace) |
| **Map & Hotspots** | Infrastructure map + separation heatmap; hotspot ranking; CCTV blind-spots |
| **Operations** | Case lifecycle workflow (validated transitions), append-only audit log, privacy-safe export |

A sidebar **Public / Operator** toggle controls PII visibility across the whole app.

## Modules
- `src/data.py` — load + normalize all 5 CSVs (name/phone normalization, derived time fields).
- `src/matching.py` — blocking + weighted fuzzy entity resolution, duplicate clustering,
  and an honest perturbation-based evaluation.
- `src/geo.py` — hotspot ranking, temporal pattern, haversine CCTV blind-spots, geocoded heatmap.
- `src/triage.py` — offline rule-based intake parser + explainable urgency scoring + calibration.
- `src/worksheet.py` — printable offline human-fallback worksheet + PA-announcement script.
- `src/privacy.py` — role-based PII redaction (phone masking, name reduction) + safe export.
- `src/ops.py` — case lifecycle state machine, append-only audit log, persisted overrides.
- `src/face.py` — InsightFace detect+embed, persistent face gallery, cosine top-k search.
- `src/channel.py` — channel-agnostic SMS/voice intake handler + simulated inbox.

## Face matching (Phase 5)
Real face recognition (InsightFace `buffalo_l`, ~330MB, auto-downloaded to `./models`).
Verified: same person ≈ 1.0 cosine similarity, different person ≈ 0. Runs on CPU out of the
box; to use a GPU (e.g. RTX 2050) install `onnxruntime-directml` (Windows, no CUDA) or
`onnxruntime-gpu` — the provider is then selected automatically. Always human-confirmed
before a reunification.

## Results (synthetic data)
- **Matching:** Recall@1 ≈ 97%, Recall@5 ≈ 97%, Precision = 100% on controlled known-duplicate
  pairs (real records re-filed at another center with name typos / dropped phone).
- **Dedup queue:** ~33 candidate cross-center duplicate groups surfaced for human review.
- **Hotspots:** Madsangvi Transit, Sadhugram Gate 2, Ramkund Ghat lead report volume.
- **Coverage:** the majority of chokepoints have no CCTV within 500 m — most lie outside the
  core camera footprint (candidates for mobile cameras / patrols).
- **Intake:** the offline parser extracts name/age/gender/phone/location/language/description
  from messy free text; triage flags children, frail elderly, and medical/cognitive cases as
  Critical/High with explainable reasons.

## Key data-quality finding
The dataset's `is_duplicate_report` flag (202 rows) is **not recoverable from the features** —
duplicate rows are statistically indistinguishable from the background. We therefore do **not**
evaluate matching against that label; instead we use a controlled perturbation test (above) and
treat dedup as a human-in-the-loop review queue.

## Triage design note
The synthetic data's outcomes are ~uniform across age bands and missing-info flags, so triage
is **not** a data-learned difficulty predictor. It encodes a normative **safeguarding policy**
(children, frail elderly, medical/cognitive, and no-contact reports get attention first),
matching real missing-persons protocol. The app's calibration tab lets an operator confirm this.

## Scope / next
Out of scope here (planned): live telephony/SMS channel adapters (IVR/gateway) on top of the
built intake brain; multi-user auth/RBAC; a durable datastore (Postgres) replacing the CSV +
`runtime/` file persistence.

*All data is synthetic. Reporter phone numbers are hidden from shared views by design.*

# Kho-Ya-Paya Unified — Platform Plan

A unified missing-persons platform for the Nashik–Trimbakeshwar Simhastha Kumbh Mela 2026.
Built on the Claude Impact Lab synthetic dataset (2,500 reports + geo layers).

## The problem (from the dataset README)
> "A found person registered at Center A is invisible to a family searching at Center B."

Reports are siloed across **10 reporting centers**. ~8% are duplicate reports of the
same person filed at different centers. ~15% lack names, ~20% lack phone numbers.
The core failure is **no cross-center searchability** and **no shared view of where
separations happen**.

## Design priorities (carried through every module)
- Unified cross-center search & de-duplication
- Works for non-smartphone users / offline-friendly human fallback
- Geographic awareness — predict & flag separation hotspots
- Privacy: PII minimization, no raw mobile numbers in shared views
- Real-world scalability

## Data foundation (verified)
| File | Rows | Use |
|---|---|---|
| `Synthetic_Missing_Persons_2500.csv` | 2,500 | core case registry |
| `CCTV_Locations.csv` | 1,280 | coverage / blind-spot analysis |
| `Chokepoints_Parking.csv` | 85 | crowd-density hotspots |
| `Police_Stations.csv` | 14 | response routing |
| `Zone_Boundaries.csv` | 32 | administrative zones |

Built-in evaluation labels: 202 rows flagged `is_duplicate_report=True` (8.1%).

## Scope of this build — Phases 0–6

### Phase 0 — Data foundation  (`src/data.py`)
- Load all 5 CSVs.
- Normalize the case schema: trim, parse `reported_at`, normalize phone (digits only),
  romanized-name normalization (lowercase, strip honorifics/punctuation), derive
  `report_date` / `report_hour`, flag missingness.
- Validation summary (counts, missingness, date range).

### Phase 1 — Cross-center matching engine  (`src/matching.py`)
- **Blocking** to avoid O(n²): group candidate pairs by (gender, age_band) and a
  name phonetic key, plus an exact-mobile block.
- **Pairwise scoring**: weighted blend of name similarity (rapidfuzz token_set),
  exact mobile match, last_seen match, age/gender agreement, description similarity.
- **Clustering**: union-find over pairs above threshold → duplicate clusters.
- **Evaluation**: treat the 202 `is_duplicate_report=True` rows as ground truth for
  "is a duplicate of an earlier report"; report precision / recall / F1 and a tunable
  threshold sweep.

### Phase 2 — Map & hotspot module  (`src/geo.py`)
- pydeck map layers: CCTV cameras, chokepoints/parking, police stations, zone centroids.
- **Hotspot analysis**: case counts per `last_seen_location` + hour-of-day / day-of-week
  heatmap.
- **CCTV blind-spot flag**: for each chokepoint, count cameras within R meters
  (haversine); flag under-covered crowd points.

### Phase 3 — Intake & triage  (`src/triage.py`, `src/worksheet.py`)
- **Offline rule-based intake parser**: free-text report (any of the 10 languages) →
  structured schema (name, age band, gender, phone, last-seen, language, description).
  Uses the dataset's own vocabulary for fuzzy place/language matching; no external API.
- **Urgency scoring**: explainable 0-100 safeguarding-priority score + tier + reasons
  (children, frail elderly, medical, no-contact). Calibrated against the data, which
  shows ~flat outcomes across tiers → triage is a normative policy, not a predictor.
- **Offline human-fallback worksheet**: printable record + triage banner + cross-center
  matches + PA-announcement script, downloadable as .txt.

### Phase 4 — Operations layer  (`src/ops.py`, `src/privacy.py`)
- **Case lifecycle state machine**: canonical open/closed states with enforced
  transitions; status changes persisted as overrides in `runtime/` (source CSV never
  mutated).
- **Append-only audit log** (`runtime/audit_log.jsonl`): every status change and every
  reveal of contact PII is recorded with timestamp + actor.
- **PII redaction pipeline**: role-based (operator vs public) phone masking + name
  reduction; privacy-safe CSV export for cross-center circulation. Revealing raw
  contact details requires operator mode and is logged.

### Phase 5 — Photo-based reunification  (`src/face.py`)
- **Real face recognition** (InsightFace `buffalo_l`: SCRFD detector + ArcFace embeddings).
- Persistent **face gallery**: enroll found-person photos, search with a missing-person
  photo by cosine similarity (≥0.5 strong, 0.25–0.5 possible), human-confirmed.
- Runs on CPU; auto-selects GPU (`onnxruntime-directml` / `onnxruntime-gpu`) if installed.
- Map heatmap (`src/geo.py`): approximate geocoding of last-seen places → density layer.

### Phase 6 — Non-smartphone intake channel  (`src/channel.py`)
- Channel-agnostic handler: inbound SMS / IVR-voice / WhatsApp text →
  `parse_intake` → triage → search → persisted case → composed reply.
- Ready for a real gateway: a webhook just calls `handle_inbound()`; voice works once
  speech is transcribed upstream. Simulated inbox persists under `runtime/`.

### App  (`app.py`, Streamlit multi-page)
A sidebar **view-mode toggle** (Public/Operator) drives PII redaction across the app.
1. **Overview** — KPIs, status funnel, resolution-time distribution.
2. **Intake & Triage** — free-text intake → structured fields → urgency tier →
   auto-search all centers → downloadable offline worksheet; plus triage calibration.
3. **Intake Channel** — simulate inbound SMS/voice; message log; gateway wiring snippet.
4. **Search & Match** — search the registry; review duplicate clusters; matching eval.
5. **Photo Match** — enroll found-person photos; search by a missing-person photo.
6. **Map & Hotspots** — infrastructure map + separation heatmap, hotspot/blind-spot tables.
7. **Operations** — case workflow (validated transitions), audit log, redacted export.

## Out of scope (future phases)
- Production gateway credentials/integration (Twilio/Gupshup) + real STT for voice.
- Multi-user auth / RBAC backend (the role toggle is a single-operator stand-in).
- Durable datastore (Postgres) replacing the CSV + `runtime/` file persistence.

## Stack
Python 3.10 · pandas · rapidfuzz · pydeck · streamlit. No external services; runs offline.

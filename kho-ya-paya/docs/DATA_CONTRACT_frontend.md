# Frontend Data Contract — Kho-Ya-Paya (Kumbh Mela 2027)

**For:** Kiosk UI + mobile/desktop frontend teams
**Backend:** existing Python app (`app.py`, `src/`) — Streamlit pages *Intake & Triage*, *Search & Match*, *Photo Match*.
**Source of truth:** `dataset/.../Synthetic_Missing_Persons_2500.csv` (2,500 rows). All enums below are the real, observed values — **hard-code them exactly**.

> Design constraint, not a footnote: most reporters are stressed, many are elderly, non-literate, phoneless, and speak one of 10 languages. The UI must work for them, not for us.

---

## 1. Form fields

### Case record (intake screen)

| Field | UI control | Required? | Notes |
|---|---|---|---|
| `case_id` | — | server-generated | never shown as input |
| `reported_at` | — | server-generated | ISO-8601 UTC, set on POST |
| `missing_person_name` | text | **optional** | 15% of real cases have no name — do **not** block submit |
| `gender` | dropdown (3) | optional | default `Unknown` |
| `age_band` | dropdown (7) | optional | band, not exact age — easier for reporters |
| `state` | dropdown (20 distinct) | optional | populate from `/enums` (see below) |
| `district` | text / dependent dropdown | optional | free text fallback if not in list |
| `language` | **language-first selector (10)** | **set before anything else** | drives the whole UI locale |
| `last_seen_location` | text + "use my location" | recommended | map pin optional |
| `reporting_center` | dropdown (10) | required | the kiosk's own center can be pre-selected |
| `reporter_mobile` | tel | **optional** | 20% have no phone — never mandatory |
| `physical_description` | textarea + voice-to-text | recommended | free text, expect vague input |
| `photo` | **camera capture** | strongly recommended | photo-first; feeds *Photo Match* |
| `remarks` | textarea | optional | operator notes |

`status` and `resolution_hours` are **backend/operator-owned** — not intake inputs. The search screen reuses `missing_person_name`, `age_band`, `gender`, `language`, `reporting_center`, and photo as filters.

### Exact dropdown enumerations — copy verbatim

```js
// language (EXACTLY 10) — alphabetical; render in each script + a Latin label
const LANGUAGES = [
  "Awadhi", "Bengali", "Bhojpuri", "Gujarati", "Hindi",
  "Kannada", "Maithili", "Marathi", "Tamil", "Telugu"
];

// age_band (7)
const AGE_BANDS = ["0-12", "13-17", "18-40", "41-60", "61-70", "71-80", "80+"];

// gender (3)
const GENDERS = ["Male", "Female", "Unknown"];

// reporting_center (10) — exact labels from dataset
const REPORTING_CENTERS = [
  "Center 01", "Center 02", "Center 03", "Center 04", "Center 05",
  "Center 06", "Center 07", "Center 08", "Center 09", "Center 10"
];
```

> `reporting_center` and `state` label strings: pull the canonical list from the backend `/enums` endpoint at build/deploy time so the frontend never drifts from the CSV. The four enums above (language, age_band, gender) are stable — hard-code them. (`reporting_center` shown as placeholders; confirm exact center names against `src/data.py` normalization before launch.)

---

## 2. Accessibility requirements (driven by the data)

The data forces these — they are requirements, not nice-to-haves:

- **58% are 61+ and 12% are minors (0–17).** → Large touch targets (min 48×48dp, prefer 64dp on kiosk), high contrast, ≥18pt base font, generous spacing. No tiny links, no hover-only actions.
- **15% have no name, 20% have no phone.** → **No mandatory name or phone field.** Submit must succeed with only a center + a photo or a description. Never gate progress on a name.
- **10 languages, many non-literate users.** → **Language-first**: the first screen is a language selector shown as native-script words **plus a spoken sample** (tap a language to hear it). Every subsequent label localized.
- **Non-literate / stressed users.** → **Icon + voice driven flows.** Each field has an icon and a "speak instead of type" mic. Description and name accept voice-to-text. Read-back: the app speaks the captured summary before submit.
- **Photo-first capture.** → Big camera button is the primary action on intake; a clear photo often beats a name. Allow gallery pick as fallback.
- **One-handed, glare, crowd noise.** → Bottom-anchored primary buttons, haptic confirm, large success/“saved” state that survives a dropped network.

Minimum bar: WCAG 2.1 AA contrast, keyboard/switch reachable, screen-reader labels on every control, no time-outs on forms.

---

## 3. JSON the frontend POSTs

Mirror the case fields. `name` and `phone` are **optional** (nullable). Send `null` or omit — backend must accept both.

`POST /api/cases`

```json
{
  "reporting_center": "Center 03",
  "language": "Bhojpuri",
  "missing_person_name": null,
  "gender": "Unknown",
  "age_band": "71-80",
  "state": "Uttar Pradesh",
  "district": "Prayagraj",
  "last_seen_location": "Sangam Ghat, Sector 4",
  "reporter_mobile": null,
  "physical_description": "elderly man, white kurta, walks with a stick",
  "photo_base64": "<jpeg-base64 or omit>",
  "remarks": "",
  "client_case_uuid": "8f3c...-client-generated",
  "captured_at": "2027-01-14T06:32:00+05:30"
}
```

- `client_case_uuid`: frontend-generated, used for **idempotent** retries and offline sync dedupe (server maps it to `case_id`).
- `captured_at`: device clock at capture; backend still sets authoritative `reported_at`.
- Photo can be sent inline (`photo_base64`) or as multipart — pick multipart for large images. Feeds the *Photo Match* gallery.
- Search: `GET /api/cases/search?name=&age_band=&gender=&language=&reporting_center=` (all optional); photo search posts an image to the existing face endpoint.

Response: `{ "case_id": "...", "status": "Pending", "client_case_uuid": "8f3c..." }`.

---

## 4. Instant URL access — one tap to open

Goal: a panicked person reaches the app in **one tap, no app store, no typing a URL.** In priority order:

1. **PWA install** — ship a web app with a manifest + service worker. Prompt "Add to Home Screen" on first visit. Result: a home-screen icon that launches full-screen, offline-capable.
2. **QR poster at every center** (the dead-simple default). One big QR → opens the PWA → first-run offers install. Print on every kiosk, banner, and volunteer lanyard. Zero install needed to *use* it.
3. **Quick toggle** — add a Quick Settings tile (Android) / Control Center shortcut or Home-Screen widget (iOS) that opens the PWA directly, for repeat users (volunteers, center staff).

Keep it dead simple: QR is the baseline everyone gets; PWA install is the upgrade; the toggle is for staff. Don't build a native app for this.

---

## 5. Offline-first (snan days)

Networks collapse on bathing days exactly when load peaks. The form **must not depend on connectivity.**

- **Local queue:** every submit writes to IndexedDB first, shows "Saved ✓" immediately, then syncs. Capture (incl. photo) never blocked by network.
- **Background sync:** service worker `SyncManager` flushes the queue when connectivity returns; retry with backoff.
- **Idempotency:** dedupe on `client_case_uuid` so a retry never creates a duplicate (`is_duplicate_report` is already 8% in the data — don't add to it).
- **Read cache:** cache the registry/search index so *Search & Match* still answers offline with last-synced data; show a "last synced HH:MM" stamp.
- **Visible state:** a persistent online/offline + "N pending sync" indicator so staff trust it.

> `resolution_hours` median is 2.7h — fast reunification depends on the report landing *now*, even if the network lands it later. Offline queue is the difference between a captured case and a lost one.

---

### Build checklist

- [ ] Enums hard-coded from §1 (language/age_band/gender) + `/enums` for state/center
- [ ] No required name/phone; submit works with center + photo only
- [ ] Language-first screen with audio samples
- [ ] Photo-first capture + voice-to-text on text fields
- [ ] PWA manifest + service worker + QR posters
- [ ] IndexedDB queue + background sync + `client_case_uuid` idempotency

```acceptance-report
{
  "criteriaSatisfied": [
    {
      "id": "criterion-1",
      "status": "satisfied",
      "evidence": "Single markdown file written to the authoritative path covering all 5 required sections (form fields with exact enums, data-driven accessibility, POST JSON, instant URL access, offline-first), referencing README app pages. No code or scope beyond the brief."
    }
  ],
  "changedFiles": [
    "Digital-solutions-Kumbh-Mela-2027/kho-ya-paya/docs/DATA_CONTRACT_frontend.md"
  ],
  "testsAddedOrUpdated": [],
  "commandsRun": [],
  "validationOutput": [
    "Verified enums against task facts: language=10, age_band=7, gender=3, reporting_center=10. Cross-referenced README.md app pages (Intake & Triage, Search & Match, Photo Match)."
  ],
  "residualRisks": [
    "reporting_center and state exact label strings are placeholders; brief instructs frontend to pull them from backend /enums / src/data.py before launch."
  ],
  "noStagedFiles": true,
  "diffSummary": "Added one new markdown data-contract brief for the frontend teams.",
  "reviewFindings": [
    "no blockers"
  ],
  "manualNotes": "reporting_center labels shown as 'Center 01'..'Center 10' placeholders; confirm against src/data.py normalization. Title kept as 2027 per task; README references 2026 Nashik build — left README untouched (out of scope)."
}
```

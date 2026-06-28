# Face Recognition Brief — Kho-Ya-Paya (Kumbh Mela 2027)

**For:** the Python facial-recognition backend developer.
**Scope:** document and extend `src/face.py`. **Do not rewrite the core.** The detect→embed→search pipeline already works; your job is the guardrails around it.

---

## Why face match is the highest-value channel

From the verified case data (2,500 cases):

| Fact | Implication |
|---|---|
| **58% are elderly (61+)** | Many are confused/disoriented and cannot reliably state their own name or a contact number. |
| **12% are minors (0–17)** | Young children often can't give usable identity details at all. |
| **15% have NO name on record** | Text search is impossible for these people. |
| **20% have NO phone** | The standard SMS/call reunification channel can't reach them. |

For a large share of people **a photo is the only reliable identifier.** Name/phone matching (`src/matching.py`) covers the records that *have* a name and phone; face match covers exactly the population that those channels miss — the no-name, no-phone elderly and children. That's why this is the highest-value reunification channel, not a nice-to-have.

> **Data note:** the dataset is **synthetic and text-only — it contains NO real photos.** Do not look for face images in the CSVs. All photos enter the system **live at runtime** from kiosk cameras and family phone uploads. The gallery is built entirely from operational captures, never from the dataset.

---

## 1. How `src/face.py` fits the reunification flow

Two sides, one gallery of 512-d ArcFace embeddings (InsightFace `buffalo_l`: SCRFD detector + ArcFace recogniser).

**Search side — family looking for a missing person:**

```
family uploads missing-person photo (kiosk / phone)
  → best_embedding(image)        # largest, highest-score face → 512-d normed embedding
  → search(image, top_k=5)       # cosine similarity vs every FOUND-person embedding
  → ranked candidates            # each tagged STRONG / possible
  → HUMAN confirms before any reunification
```

**Thresholds (already in `search()`):**

| Cosine similarity | Label | Action |
|---|---|---|
| `>= 0.5` | `STRONG` | Surface to operator as a likely match — **still human-confirmed.** |
| `0.25 – 0.5` | `possible` | Surface for review; expect false positives. |
| `< 0.25` (`min_sim`) | dropped | Not returned. |

Verified behaviour: same person ≈ 1.0, different person ≈ 0. `cosine()` is a plain dot product because `normed_embedding` is already unit-length — don't re-normalise.

**MANDATORY:** a match is a *candidate*, never a decision. No reunification, no contact reveal, no record merge happens on a similarity score alone. A human (volunteer/operator) confirms identity face-to-face. The model ranks; people decide.

## 2. Enrollment side — building the gallery

Volunteers photograph **found / unaccompanied people** into the gallery via `enroll(image, label, note)`:

```
volunteer photographs found person
  → best_embedding(image)
  → np.save embedding + small thumbnail crop
  → append record to runtime/face_gallery/index.json  (face_id, label, note, enrolled_at, thumb)
```

Prioritise the populations text channels can't reach:

- **Confused/disoriented elderly (58% of cases)** who can't give a name or number.
- **Lost children (12%)** who can't self-identify.

These are the people for whom the photo is the *only* working identifier — enrolling them is what makes the search side useful for the no-name (15%) / no-phone (20%) groups.

## 3. Privacy by design

Faces are biometric PII. Treat the gallery as the most sensitive store in the platform, consistent with `src/privacy.py` (role-based redaction: operators see raw, public views never do).

Requirements:

- **Consent at capture.** Record consent (or lawful-basis-for-vulnerable-person, e.g. a found minor) alongside each enrollment. For a found, non-communicative person, log who authorised the capture.
- **Ephemeral photos.** The uploaded family search photo is used to compute one embedding and then discarded — do **not** persist family-supplied photos. Only enrolled found-person captures live in the gallery, and only as the embedding + a small thumbnail.
- **Auto-purge after reunification.** When a case is closed/reunified, delete that person's embedding, thumbnail, and index entry. Tie this to the `src/ops.py` case-closure event. No indefinite biometric retention.
- **No raw face data in shared/public views.** Embeddings and thumbnails never appear in cross-center exports, public boards, or `shareable_export()`. Face data stays operator-side only — mirror the redaction boundary `privacy.py` already enforces for names/phones.
- **Audit reveals.** Surfacing a thumbnail or confirming a face match is an operator action — log it the same way `privacy.py`/`ops.py` log a contact-detail reveal.

## 4. Practical deployment

- **CPU works at the kiosk.** `_providers()` defaults to `CPUExecutionProvider`; `buffalo_l` runs fine on CPU for desk-pace, one-at-a-time captures. GPU is auto-selected only if an accelerated runtime is installed (`onnxruntime-directml` on Windows, no CUDA toolkit; or `onnxruntime-gpu`). No code change needed to switch.
- **Pre-download the model offline.** `buffalo_l` is ~330MB and auto-downloads to `./models` on first `get_app()` call. Kumbh kiosks have unreliable connectivity — **pre-stage `./models` on each machine before deployment** so first use doesn't block on a 330MB download.
- **Quality gates (crowd / low-light).** Before enrolling or searching, reject low-quality faces so you don't pollute the gallery or waste an operator's review:
  - **Min face size** — reject tiny faces (e.g. bbox area below a pixel threshold); a distant face in a crowd embeds poorly.
  - **Detector confidence** — `best_embedding()` already returns `det_score`; gate on it (e.g. drop `det_score < 0.5`).
  - **Blur / occlusion rejection** — reject motion-blurred or partially covered faces (a cheap variance-of-Laplacian blur check is enough to start). Low-light tents and moving crowds produce many of these.
  - Give the volunteer **immediate "retake" feedback** at capture rather than silently enrolling a bad embedding.

## 5. Next steps (NOT yet built)

These are deliberately out of the current code — call them out as the work ahead, not regressions:

- **Liveness / anti-spoof.** Nothing stops someone photographing a printed photo or phone screen. Add a presentation-attack check on the capture path before enrollment/search.
- **Age-invariant matching for children.** ArcFace is weaker across large age gaps; a child's appearance shifts fast. For the 12% minors, matching a current photo to one taken months earlier is unreliable — needs an age-invariant approach and/or tighter human review for child cases.
- **Dedup of multiple enrollments of the same found person.** A found person re-photographed at two desks creates two `face_id`s. Add a self-similarity pass on enroll (search the gallery first; if cosine to an existing entry is very high, link/merge instead of creating a duplicate) — analogous to the cross-center dedup queue in `src/matching.py`.

---

### Quick reference — public API of `src/face.py`

| Function | Purpose |
|---|---|
| `enroll(image, label, note="")` | Add a found person's face to the gallery. |
| `search(image, top_k=5, min_sim=0.25)` | Rank gallery candidates for a missing-person photo. |
| `best_embedding(image)` | `(embedding, det_score, bbox)` of the most prominent face. |
| `detect_faces(image)` | Raw InsightFace `Face` objects. |
| `cosine(a, b)` | Similarity for unit-length embeddings (dot product). |
| `gallery_size()` / `reset_gallery()` | Gallery housekeeping. |
| `active_provider()` | Reports CPU vs GPU execution provider in use. |

`image` accepts a path, raw bytes, or a BGR ndarray (`_decode` handles all three) — kiosk uploads arrive as bytes, which works directly.

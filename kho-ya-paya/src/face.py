"""Phase 5 — Real face matching for photo-based reunification (InsightFace / ArcFace).

How a real Kho-Ya-Paya photo desk works, mirrored here:
  - A help center photographs a FOUND person -> we detect the face, compute a 512-d
    ArcFace embedding, and enroll it in a persistent gallery.
  - A family brings a photo of their MISSING person -> we embed it and search the
    gallery by cosine similarity, returning ranked candidates for human confirmation.

Model: buffalo_l (SCRFD detector + ArcFace recogniser), ~330MB, stored under ./models.
Runs on CPU via onnxruntime; install onnxruntime-gpu to use the RTX 2050 (see GPU note).
Gallery (embeddings + metadata + thumbnails) persists under runtime/face_gallery/.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MODEL_ROOT = ROOT / "models"          # buffalo_l downloads here (keeps it off C:)
GALLERY_DIR = ROOT / "runtime" / "face_gallery"
GALLERY_DIR.mkdir(parents=True, exist_ok=True)
INDEX = GALLERY_DIR / "index.json"

_APP = None


def _providers() -> list[str]:
    """Prefer the GPU if an accelerated onnxruntime is installed; else CPU.

    Works out of the box on CPU. To use the RTX 2050, install ONE of:
      pip install onnxruntime-directml   # Windows, no CUDA toolkit needed (recommended)
      pip install onnxruntime-gpu        # needs matching CUDA/cuDNN
    The matching provider is then picked up automatically below.
    """
    import onnxruntime as ort
    avail = set(ort.get_available_providers())
    for gpu in ("CUDAExecutionProvider", "DmlExecutionProvider"):
        if gpu in avail:
            return [gpu, "CPUExecutionProvider"]
    return ["CPUExecutionProvider"]


def active_provider() -> str:
    return _providers()[0]


def get_app(det_size: int = 640):
    """Lazily load the InsightFace model (downloads buffalo_l on first call)."""
    global _APP
    if _APP is None:
        from insightface.app import FaceAnalysis
        MODEL_ROOT.mkdir(exist_ok=True)
        app = FaceAnalysis(name="buffalo_l", root=str(MODEL_ROOT), providers=_providers())
        app.prepare(ctx_id=0, det_size=(det_size, det_size))
        _APP = app
    return _APP


def _decode(image) -> np.ndarray:
    """Accept a path, bytes, or ndarray -> BGR uint8 array for the detector."""
    import cv2
    if isinstance(image, np.ndarray):
        return image
    if isinstance(image, (bytes, bytearray)):
        arr = np.frombuffer(image, np.uint8)
        return cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return cv2.imread(str(image))


def detect_faces(image) -> list:
    """Return InsightFace Face objects (bbox, embedding, det_score) for an image."""
    img = _decode(image)
    if img is None:
        return []
    return get_app().get(img)


def best_embedding(image) -> tuple[np.ndarray | None, float, tuple | None]:
    """Embedding of the most prominent (largest, highest-score) face, or (None, 0, None)."""
    faces = detect_faces(image)
    if not faces:
        return None, 0.0, None
    # pick the largest face by bbox area
    f = max(faces, key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]))
    emb = f.normed_embedding.astype(np.float32)
    return emb, float(f.det_score), tuple(int(v) for v in f.bbox)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b))  # normed_embedding is already unit-length


# ----------------------------- gallery -----------------------------

@dataclass
class Enrolled:
    face_id: str
    label: str
    note: str
    enrolled_at: str
    thumb: str  # filename within GALLERY_DIR


def _load_index() -> list[dict]:
    return json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else []


def _save_index(items: list[dict]) -> None:
    INDEX.write_text(json.dumps(items, indent=2), encoding="utf-8")


def _emb_path(face_id: str) -> Path:
    return GALLERY_DIR / f"{face_id}.npy"


def gallery_size() -> int:
    return len(_load_index())


def enroll(image, label: str, note: str = "") -> Enrolled | None:
    """Enroll the prominent face from `image` (a found person) into the gallery."""
    import cv2
    emb, score, bbox = best_embedding(image)
    if emb is None:
        return None
    items = _load_index()
    face_id = f"F{len(items)+1:05d}"
    np.save(_emb_path(face_id), emb)
    # save a small thumbnail crop for the UI
    img = _decode(image)
    thumb_name = f"{face_id}.jpg"
    if bbox and img is not None:
        x1, y1, x2, y2 = [max(0, v) for v in bbox]
        crop = img[y1:y2, x1:x2]
        if crop.size:
            cv2.imwrite(str(GALLERY_DIR / thumb_name), crop)
    rec = Enrolled(face_id=face_id, label=label, note=note,
                   enrolled_at=datetime.now().isoformat(timespec="seconds"),
                   thumb=thumb_name)
    items.append(asdict(rec))
    _save_index(items)
    return rec


def search(image, top_k: int = 5, min_sim: float = 0.25) -> list[dict]:
    """Search the gallery for the prominent face in `image` (a missing person)."""
    emb, score, _ = best_embedding(image)
    if emb is None:
        return []
    out = []
    for rec in _load_index():
        p = _emb_path(rec["face_id"])
        if not p.exists():
            continue
        sim = cosine(emb, np.load(p))
        if sim >= min_sim:
            out.append({**rec, "similarity": round(sim, 3),
                        "match": "STRONG" if sim >= 0.5 else "possible"})
    out.sort(key=lambda r: r["similarity"], reverse=True)
    return out[:top_k]


def reset_gallery() -> None:
    for p in GALLERY_DIR.glob("*"):
        p.unlink()


if __name__ == "__main__":
    # Self-test using InsightFace's bundled sample images (real faces, no PII).
    from insightface.data import get_image as ins_get_image
    print("Loading model (first run downloads buffalo_l ~330MB)...")
    img = ins_get_image("t1")  # group photo with several faces
    faces = detect_faces(img)
    print(f"detected {len(faces)} faces in sample 't1'")
    emb, sc, bbox = best_embedding(img)
    print(f"best face det_score={sc:.3f} bbox={bbox} emb_dim={None if emb is None else emb.shape}")
    # self-match should be ~1.0
    print("self cosine:", round(cosine(emb, emb), 3))

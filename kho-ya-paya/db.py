"""Kho-Ya-Paya — SQLite access layer (demo).

Two enforced safeguards against the frontend manipulating/removing/adding data:
  1. Every query is PARAMETERIZED (`?`), so user input is never executable SQL.
  2. The "user" role gets a physically READ-ONLY connection (mode=ro + query_only),
     so even a write that slipped through cannot run.

The frontend never speaks SQL — it calls these functions; these run the queries.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "kho.db"

# Trust-boundary whitelists — INSERTs are validated against these before they run.
GENDERS = {"Male", "Female", "Unknown"}
AGE_BANDS = {"0-12", "13-17", "18-40", "41-60", "61-70", "71-80", "80+"}
STATUSES = {"Pending", "Searching", "Matched", "Escalated",
            "Reunited", "Transferred to hospital", "Unresolved", "Withdrawn"}


def connect(role: str = "user") -> sqlite3.Connection:
    """admin → read-write; anything else → physically read-only connection."""
    if role == "admin":
        con = sqlite3.connect(DB_PATH)
        con.execute("PRAGMA journal_mode = WAL")
        con.execute("PRAGMA foreign_keys = ON")
    else:
        con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        con.execute("PRAGMA query_only = ON")  # belt + suspenders
    con.row_factory = sqlite3.Row
    return con


# ── audit (append-only) ──────────────────────────────────────────────────────
def _audit(con: sqlite3.Connection, action: str, case_id: str | None,
           actor: str = "operator", **detail) -> None:
    con.execute(
        "INSERT INTO audit_log(ts, actor, action, case_id, detail) VALUES (?,?,?,?,?)",
        (datetime.now().isoformat(timespec="seconds"), actor, action, case_id, json.dumps(detail)),
    )


# ── reads (user-safe: public view only, no PII) ──────────────────────────────
def _fts_query(q: str) -> str:
    """Wrap raw user text as an FTS5 phrase literal — blocks FTS syntax injection."""
    return '"' + q.replace('"', '""') + '"'


def search(q: str, limit: int = 50) -> list[dict]:
    """Cross-center name/description/location search over the PUBLIC view (no PII)."""
    con = connect("user")
    try:
        rows = con.execute(
            """SELECT p.* FROM cases_fts f
                 JOIN cases_public p ON p.case_id = f.case_id
                WHERE cases_fts MATCH ? LIMIT ?""",
            (_fts_query(q), limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()


def get_case_public(case_id: str) -> dict | None:
    con = connect("user")
    try:
        row = con.execute("SELECT * FROM cases_public WHERE case_id = ?", (case_id,)).fetchone()
        return dict(row) if row else None
    finally:
        con.close()


# ── admin-only analytics (pie-charts / at-a-glance) ──────────────────────────
def stats(view: str) -> list[dict]:
    """Read an admin analytics view. `view` is whitelisted — never interpolated raw."""
    allowed = {"v_status_counts", "v_age_counts", "v_gender_counts", "v_center_counts", "v_glance"}
    if view not in allowed:
        raise ValueError(f"Unknown stats view: {view}")
    con = connect("admin")
    try:
        return [dict(r) for r in con.execute(f"SELECT * FROM {view}").fetchall()]
    finally:
        con.close()


# ── writes (admin/operator only — read-only role cannot reach these) ─────────
def insert_case(case: dict, actor: str = "operator") -> str:
    """Validate enums at the trust boundary, then parameterized INSERT. Idempotent
    on client_case_uuid (offline retries don't create duplicates)."""
    if case.get("gender") and case["gender"] not in GENDERS:
        raise ValueError(f"Invalid gender: {case['gender']!r}")
    if case.get("age_band") and case["age_band"] not in AGE_BANDS:
        raise ValueError(f"Invalid age_band: {case['age_band']!r}")
    status = case.get("status") or "Pending"
    if status not in STATUSES:
        raise ValueError(f"Invalid status: {status!r}")

    cols = ["case_id", "reported_at", "missing_person_name", "gender", "age_band", "state",
            "district", "language", "last_seen_location", "reporting_center", "reporter_mobile",
            "physical_description", "status", "resolution_hours", "is_duplicate_report",
            "remarks", "client_case_uuid"]
    case = {**case, "status": status}
    vals = [case.get(c) for c in cols]

    con = connect("admin")
    try:
        # Idempotent: if this client_case_uuid already landed, return the existing id.
        uuid = case.get("client_case_uuid")
        if uuid:
            existing = con.execute("SELECT case_id FROM cases WHERE client_case_uuid = ?", (uuid,)).fetchone()
            if existing:
                return existing["case_id"]
        placeholders = ",".join("?" * len(cols))
        con.execute(f"INSERT INTO cases({','.join(cols)}) VALUES ({placeholders})", vals)
        _audit(con, "create", case["case_id"], actor=actor, status=status)
        con.commit()
        return case["case_id"]
    finally:
        con.close()


def set_status(case_id: str, to_status: str, actor: str = "operator", note: str = "") -> None:
    if to_status not in STATUSES:
        raise ValueError(f"Invalid status: {to_status!r}")
    con = connect("admin")
    try:
        cur = con.execute("UPDATE cases SET status = ? WHERE case_id = ?", (to_status, case_id))
        if cur.rowcount == 0:
            raise KeyError(f"No such case: {case_id}")
        _audit(con, "status_change", case_id, actor=actor, to=to_status, note=note)
        con.commit()
    finally:
        con.close()


def soft_delete(case_id: str, actor: str = "operator", reason: str = "") -> None:
    """No hard DELETE — a 'remove' just hides the row. Audit trail stays intact."""
    set_status(case_id, "Withdrawn", actor=actor, note=f"withdrawn: {reason}")


def read_audit(case_id: str | None = None, limit: int = 200) -> list[dict]:
    con = connect("user")
    try:
        if case_id:
            rows = con.execute(
                "SELECT * FROM audit_log WHERE case_id = ? ORDER BY id DESC LIMIT ?",
                (case_id, limit)).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()


if __name__ == "__main__":
    # Runnable self-check (assert-based). Requires a seeded kho.db (run seed.py first).
    assert DB_PATH.exists(), "run `python seed.py` first"

    # 1. user connection is physically read-only
    uro = connect("user")
    try:
        uro.execute("UPDATE cases SET status='Reunited' WHERE 1=0")
        raise AssertionError("read-only role was able to write!")
    except sqlite3.OperationalError as e:
        assert "readonly" in str(e).lower()
    finally:
        uro.close()

    # 2. injection is inert through parameterized search (no crash, no effect)
    _ = search('"; DROP TABLE cases;--')
    assert connect("user").execute("SELECT COUNT(*) c FROM cases").fetchone()["c"] > 0

    # 3. enum validation blocks bad input at the boundary
    try:
        insert_case({"case_id": "KMP-BAD", "gender": "Alien", "age_band": "0-12"})
        raise AssertionError("invalid gender was accepted!")
    except ValueError:
        pass

    # 4. insert → search → soft-delete round-trip
    insert_case({"case_id": "KMP-TEST-9001", "missing_person_name": "Zzdemo Person",
                 "gender": "Male", "age_band": "61-70", "status": "Pending",
                 "last_seen_location": "Ramkund Ghat", "client_case_uuid": "demo-uuid-1"})
    # idempotent: same uuid returns same id, no duplicate
    assert insert_case({"case_id": "KMP-TEST-9002", "client_case_uuid": "demo-uuid-1"}) == "KMP-TEST-9001"
    assert any(r["case_id"] == "KMP-TEST-9001" for r in search("Zzdemo"))
    soft_delete("KMP-TEST-9001", reason="self-check cleanup")
    assert get_case_public("KMP-TEST-9001") is None  # withdrawn → hidden from public view

    # teardown: remove self-check artifacts (raw admin delete — test cleanup only)
    _tc = connect("admin")
    _tc.execute("DELETE FROM cases WHERE case_id LIKE 'KMP-TEST-%'")
    _tc.execute("DELETE FROM audit_log WHERE case_id LIKE 'KMP-TEST-%'")
    _tc.commit(); _tc.close()

    print("db.py self-check passed:", {v["status"]: v["n"] for v in stats("v_status_counts")})

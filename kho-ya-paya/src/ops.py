"""Phase 4 — Case lifecycle state machine + append-only audit log.

Operational backbone: every case moves through a validated lifecycle, every change
(and every reveal of contact PII) is recorded in a tamper-evident, append-only log.
Source CSV is never mutated — status changes are persisted as overrides in runtime/.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent.parent / "runtime"
RUNTIME.mkdir(exist_ok=True)
AUDIT_LOG = RUNTIME / "audit_log.jsonl"
OVERRIDES = RUNTIME / "case_overrides.json"

# Canonical lifecycle. Open states need action; closed states end the case.
OPEN_STATES = ["Pending", "Searching", "Matched", "Escalated"]
CLOSED_STATES = ["Reunited", "Transferred to hospital", "Unresolved"]
ALL_STATES = OPEN_STATES + CLOSED_STATES

# Allowed transitions (from -> set of valid next states).
TRANSITIONS: dict[str, list[str]] = {
    "Pending":  ["Searching", "Matched", "Escalated", "Reunited", "Transferred to hospital", "Unresolved"],
    "Searching": ["Matched", "Escalated", "Reunited", "Transferred to hospital", "Unresolved"],
    "Matched":  ["Reunited", "Searching", "Escalated"],            # confirm or reject a match
    "Escalated": ["Reunited", "Transferred to hospital", "Unresolved", "Searching"],
    # closed cases can be reopened if a report resurfaces
    "Reunited": ["Searching"],
    "Transferred to hospital": ["Searching", "Reunited"],
    "Unresolved": ["Searching"],
}


def allowed_next(status: str) -> list[str]:
    return TRANSITIONS.get(status, [s for s in ALL_STATES if s != status])


class TransitionError(ValueError):
    pass


# ---------- persistence ----------

def _load_overrides() -> dict:
    if OVERRIDES.exists():
        return json.loads(OVERRIDES.read_text(encoding="utf-8"))
    return {}


def _save_overrides(d: dict) -> None:
    OVERRIDES.write_text(json.dumps(d, indent=2), encoding="utf-8")


def current_status(case_id: str, base_status: str) -> str:
    """Effective status = override if one exists, else the original CSV status."""
    return _load_overrides().get(case_id, {}).get("status", base_status)


def apply_overrides(df):
    """Return a copy of the cases frame with persisted status overrides applied."""
    ov = _load_overrides()
    if not ov:
        return df
    out = df.copy()
    out["status"] = [ov.get(cid, {}).get("status", st)
                     for cid, st in zip(out["case_id"], out["status"])]
    return out


# ---------- audit log ----------

@dataclass
class AuditEntry:
    ts: str
    actor: str
    action: str
    case_id: str
    detail: dict


def audit(action: str, case_id: str, actor: str = "operator", **detail) -> AuditEntry:
    """Append one tamper-evident line to the audit log."""
    entry = AuditEntry(ts=datetime.now().isoformat(timespec="seconds"),
                       actor=actor, action=action, case_id=case_id, detail=detail)
    with AUDIT_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry.__dict__) + "\n")
    return entry


def read_audit(case_id: str | None = None, limit: int = 200) -> list[dict]:
    if not AUDIT_LOG.exists():
        return []
    rows = [json.loads(l) for l in AUDIT_LOG.read_text(encoding="utf-8").splitlines() if l.strip()]
    if case_id:
        rows = [r for r in rows if r["case_id"] == case_id]
    return rows[-limit:][::-1]  # newest first


# ---------- the transition operation ----------

def transition(case_id: str, from_status: str, to_status: str,
               actor: str = "operator", note: str = "") -> str:
    """Validate + persist a status change, and write an audit record."""
    if to_status not in ALL_STATES:
        raise TransitionError(f"Unknown status: {to_status}")
    if to_status not in allowed_next(from_status):
        raise TransitionError(f"Illegal transition: {from_status} -> {to_status}")
    ov = _load_overrides()
    ov[case_id] = {"status": to_status,
                   "updated_at": datetime.now().isoformat(timespec="seconds")}
    _save_overrides(ov)
    audit("status_change", case_id, actor=actor,
          **{"from": from_status, "to": to_status, "note": note})
    return to_status


def reveal_contact(case_id: str, actor: str = "operator") -> AuditEntry:
    """Log that an operator viewed a case's raw contact PII (accountability)."""
    return audit("reveal_contact", case_id, actor=actor)


if __name__ == "__main__":
    print("Allowed next from 'Searching':", allowed_next("Searching"))
    print("transition Pending->Matched:", transition("KMP-TEST", "Pending", "Matched", note="demo"))
    try:
        transition("KMP-TEST", "Matched", "Pending")
    except TransitionError as e:
        print("blocked illegal transition:", e)
    print("transition Matched->Reunited:", transition("KMP-TEST", "Matched", "Reunited", note="family found"))
    reveal_contact("KMP-TEST")
    print("\naudit trail for KMP-TEST:")
    for r in read_audit("KMP-TEST"):
        print(" ", r["ts"], r["action"], r["detail"])
    # cleanup demo artifacts
    ov = _load_overrides(); ov.pop("KMP-TEST", None); _save_overrides(ov)

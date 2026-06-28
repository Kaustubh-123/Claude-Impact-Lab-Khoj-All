"""Phase 6 — Non-smartphone intake channel (SMS / IVR-voice / WhatsApp).

Pilgrims without a smartphone can still file or find a report by texting or calling
a helpline. This module is the channel-agnostic brain:

    inbound message  ->  parse_intake  ->  urgency triage  ->  search all centers
                     ->  persist case  ->  compose a reply

A real gateway (Twilio / Gupshup / Exotel) just needs to call `handle_inbound()` from
its webhook and return the `reply`. Voice/IVR works the same way once speech is
transcribed to text (STT) upstream — the text pipeline is identical.

Everything persists under runtime/ so the simulated inbox survives restarts; the
source CSV is never mutated.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent.parent / "runtime"
RUNTIME.mkdir(exist_ok=True)
MESSAGES = RUNTIME / "messages.jsonl"        # inbound + outbound transcript
CHANNEL_CASES = RUNTIME / "channel_cases.jsonl"  # cases created via the channel

VALID_CHANNELS = ("SMS", "IVR-voice", "WhatsApp")


@dataclass
class Message:
    ts: str
    direction: str          # "in" | "out"
    channel: str
    contact: str            # phone number / caller id
    body: str
    case_id: str = ""


def _append(path: Path, obj: dict) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj) + "\n")


def _read(path: Path, limit: int = 500) -> list[dict]:
    if not path.exists():
        return []
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return rows[-limit:]


def _next_case_id() -> str:
    n = len(_read(CHANNEL_CASES, limit=10**9))
    return f"SMS-2027-{n+1:05d}"


def compose_reply(case_id: str, parsed: dict, triage, matches) -> str:
    """A short reply suitable for SMS/IVR read-out. Kept under ~300 chars."""
    name = parsed.get("missing_person_name") or "the person"
    lang = parsed.get("language")
    lang_note = f" (lang: {lang})" if lang else ""
    lines = [f"Kho-Ya-Paya: report received. Case {case_id}.",
             f"Priority {triage.tier}."]
    if matches is not None and len(matches):
        m = matches.iloc[0]
        lines.append(f"Possible match found at {m['reporting_center']} "
                     f"(case {m['case_id']}). A volunteer will call you.")
    else:
        lines.append(f"We are searching all centers for {name}{lang_note}. "
                     "Please stay near a help desk.")
    lines.append("Reply with more details (clothes, age) to improve the search.")
    return " ".join(lines)


def handle_inbound(contact: str, body: str, channel: str = "SMS",
                   cases=None) -> dict:
    """Entry point a real SMS/voice webhook calls. Returns {case_id, reply, parsed, triage}."""
    from src.data import load_cases
    from src.triage import parse_intake, urgency_score
    from src.matching import find_candidates
    import pandas as pd

    if channel not in VALID_CHANNELS:
        channel = "SMS"
    if cases is None:
        cases = load_cases()
    locs = sorted(cases["last_seen_location"].unique())
    langs = sorted(cases["language"].unique())

    parsed = parse_intake(body, locations=locs, languages=langs)
    # the sender's number is the reporter contact if none was written in the text
    if not parsed.get("reporter_mobile"):
        parsed["reporter_mobile"] = contact
    triage = urgency_score(parsed)

    query = pd.Series({**parsed, "case_id": "INBOUND"})
    matches = find_candidates(query, cases, top_k=3, min_score=0.45)

    case_id = _next_case_id()
    now = datetime.now().isoformat(timespec="seconds")
    _append(MESSAGES, asdict(Message(now, "in", channel, contact, body, case_id)))
    _append(CHANNEL_CASES, {"case_id": case_id, "created_at": now, "channel": channel,
                            "contact": contact, "tier": triage.tier,
                            **{k: parsed.get(k, "") for k in
                               ("missing_person_name", "gender", "age_band",
                                "last_seen_location", "language", "physical_description")}})

    reply = compose_reply(case_id, parsed, triage,
                          matches if not matches.empty else None)
    _append(MESSAGES, asdict(Message(now, "out", channel, contact, reply, case_id)))

    return {"case_id": case_id, "reply": reply, "parsed": parsed,
            "triage": triage, "matches": matches}


def inbox(limit: int = 100) -> list[dict]:
    return _read(MESSAGES, limit)[::-1]


def channel_cases(limit: int = 500) -> list[dict]:
    return _read(CHANNEL_CASES, limit)[::-1]


def reset_channel() -> None:
    for p in (MESSAGES, CHANNEL_CASES):
        if p.exists():
            p.unlink()


if __name__ == "__main__":
    reset_channel()
    samples = [
        ("+91 9876543210", "lost my father Ramesh Kumar age 78 diabetic wearing white dhoti near Ramkund Ghat we speak Telugu"),
        ("+91 9000000001", "missing girl age 6 pink dress last seen Sadhugram Gate 2"),
    ]
    for contact, body in samples:
        r = handle_inbound(contact, body, channel="SMS")
        print(f"\nINBOUND [{contact}]: {body}")
        print(f" -> case {r['case_id']} | triage {r['triage'].tier} | "
              f"matches {len(r['matches'])}")
        print(f" REPLY: {r['reply']}")
    print("\nchannel cases:", len(channel_cases()))
    reset_channel()

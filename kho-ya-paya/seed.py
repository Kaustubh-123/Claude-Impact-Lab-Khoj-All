"""Seed kho.db from the CSV registry. Stdlib only — no pandas needed.

Usage:
  python seed.py            # create+populate kho.db (skips rows already present)
  python seed.py --force    # wipe cases and reload from CSV
"""
from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "kho.db"
SCHEMA = ROOT / "schema.sql"
CSV_PATH = ROOT / "data" / "Synthetic_Missing_Persons_2500.csv"

COLS = ["case_id", "reported_at", "missing_person_name", "gender", "age_band", "state",
        "district", "language", "last_seen_location", "reporting_center", "reporter_mobile",
        "physical_description", "status", "resolution_hours", "is_duplicate_report", "remarks"]


def _row(r: dict) -> tuple:
    """Map a CSV row to DB types: blanks→NULL, dup flag→0/1, resolution→REAL|NULL."""
    out = {c: (r.get(c) or "").strip() or None for c in COLS}
    out["is_duplicate_report"] = 1 if (r.get("is_duplicate_report") or "").strip().lower() == "true" else 0
    rh = (r.get("resolution_hours") or "").strip()
    try:
        out["resolution_hours"] = float(rh) if rh else None
    except ValueError:
        out["resolution_hours"] = None  # bad cell shouldn't kill the load
    return tuple(out[c] for c in COLS)


def main(force: bool = False) -> None:
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    if force:
        con.execute("DELETE FROM cases")  # triggers keep cases_fts in sync

    with CSV_PATH.open(encoding="utf-8") as f:
        rows = [_row(r) for r in csv.DictReader(f)]

    placeholders = ",".join("?" * len(COLS))
    con.executemany(
        f"INSERT OR IGNORE INTO cases({','.join(COLS)}) VALUES ({placeholders})", rows
    )
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    nfts = con.execute("SELECT COUNT(*) FROM cases_fts").fetchone()[0]
    con.close()

    assert n == nfts, f"FTS out of sync: cases={n} fts={nfts}"
    assert n >= 2500, f"expected >=2500 seeded rows, got {n}"
    print(f"seeded {n} cases into {DB_PATH.name} (FTS rows: {nfts})")


if __name__ == "__main__":
    main(force="--force" in sys.argv)

# 0001 — SQLite data layer

_Date: 2026-06-27_

Introduced a SQLite database (demo) to replace CSV-read + `runtime/` JSON-file
persistence, giving every center one durable, concurrent, searchable registry.

## Added

- `schema.sql` — `cases` table mirroring the CSV, with `CHECK` constraints on
  `gender` / `age_band` / `status`; `client_case_uuid UNIQUE` for idempotent
  offline sync; `audit_log` and `face_gallery` tables.
- `cases_fts` — FTS5 cross-center search, kept in sync via insert/update/delete
  triggers (canonical external-content pattern).
- `cases_public` VIEW — user-facing surface with PII columns (`reporter_mobile`,
  `physical_description`, `remarks`) absent and `Withdrawn` rows hidden.
- Admin analytics VIEWs — `v_status_counts`, `v_age_counts`, `v_gender_counts`,
  `v_center_counts`, `v_glance` (pie-charts / at-a-glance).
- `db.py` — role-scoped access layer: `connect()`, `search()`, `get_case_public()`,
  `stats()`, `insert_case()`, `set_status()`, `soft_delete()`, `read_audit()`,
  plus an assert-based self-check (`python db.py`).
- `seed.py` — stdlib CSV → DB loader (`python seed.py [--force]`), self-checking
  row + FTS counts.
- `docs/PRODUCTION.md` — demo→production path with mermaid diagrams.

## Security

- **Injection prevented two ways:** every query is parameterized (`?`), and the
  `user` role gets a physically read-only connection (`mode=ro` + `query_only`).
  The frontend never speaks SQL — it calls `db.py`.
- **No hard deletes:** `soft_delete()` sets `status='Withdrawn'`; rows are never
  removed, preserving the audit trail.
- **Enum validation at the trust boundary** in `insert_case()` plus DB-level
  `CHECK` constraints.

## Notes

- `kho.db` (+ `-wal` / `-shm`) is git-ignored; regenerate with `python seed.py`.
- Demo only: single-file SQLite, single admin flag. See `docs/PRODUCTION.md`
  §5 for Postgres + sync, RBAC, encryption, and backups.

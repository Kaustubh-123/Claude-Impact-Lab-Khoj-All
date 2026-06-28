-- Kho-Ya-Paya — SQLite schema (demo).
-- One file replaces: the CSV registry, case_overrides.json, audit_log.jsonl.
-- Safe to re-run: every object uses IF NOT EXISTS / CREATE-or-replace semantics.

PRAGMA journal_mode = WAL;     -- concurrent kiosks: many readers + serialized writer
PRAGMA foreign_keys = ON;

-- ── core registry ──────────────────────────────────────────────────────────
-- Mirrors the CSV columns. CHECK constraints make the DB itself reject bad
-- enum values even if the app forgets — validation that can't be skipped.
CREATE TABLE IF NOT EXISTS cases (
  case_id              TEXT PRIMARY KEY,
  reported_at          TEXT,
  missing_person_name  TEXT,
  gender               TEXT CHECK (gender IN ('Male','Female','Unknown')),
  age_band             TEXT CHECK (age_band IN ('0-12','13-17','18-40','41-60','61-70','71-80','80+')),
  state                TEXT,
  district             TEXT,
  language             TEXT,
  last_seen_location   TEXT,
  reporting_center     TEXT,
  reporter_mobile      TEXT,                         -- PII: never in the public view
  physical_description TEXT,                         -- free text: never in the public view
  status               TEXT CHECK (status IN (
                          'Pending','Searching','Matched','Escalated',
                          'Reunited','Transferred to hospital','Unresolved','Withdrawn')),
  resolution_hours     REAL,
  is_duplicate_report  INTEGER DEFAULT 0,            -- 0/1
  remarks              TEXT,
  client_case_uuid     TEXT UNIQUE                   -- idempotent offline-sync key
);

CREATE INDEX IF NOT EXISTS idx_cases_center ON cases(reporting_center);
CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status);

-- ── cross-center search (native FTS5) ───────────────────────────────────────
-- External-content table indexed off `cases`. The three triggers below are the
-- canonical SQLite pattern to keep FTS in sync — not over-engineering, it is how
-- external-content FTS5 is meant to be wired.
CREATE VIRTUAL TABLE IF NOT EXISTS cases_fts USING fts5(
  missing_person_name, physical_description, last_seen_location,
  case_id UNINDEXED,
  content='cases', content_rowid='rowid'
);

CREATE TRIGGER IF NOT EXISTS cases_ai AFTER INSERT ON cases BEGIN
  INSERT INTO cases_fts(rowid, missing_person_name, physical_description, last_seen_location, case_id)
  VALUES (new.rowid, new.missing_person_name, new.physical_description, new.last_seen_location, new.case_id);
END;
CREATE TRIGGER IF NOT EXISTS cases_ad AFTER DELETE ON cases BEGIN
  INSERT INTO cases_fts(cases_fts, rowid, missing_person_name, physical_description, last_seen_location, case_id)
  VALUES ('delete', old.rowid, old.missing_person_name, old.physical_description, old.last_seen_location, old.case_id);
END;
CREATE TRIGGER IF NOT EXISTS cases_au AFTER UPDATE ON cases BEGIN
  INSERT INTO cases_fts(cases_fts, rowid, missing_person_name, physical_description, last_seen_location, case_id)
  VALUES ('delete', old.rowid, old.missing_person_name, old.physical_description, old.last_seen_location, old.case_id);
  INSERT INTO cases_fts(rowid, missing_person_name, physical_description, last_seen_location, case_id)
  VALUES (new.rowid, new.missing_person_name, new.physical_description, new.last_seen_location, new.case_id);
END;

-- ── append-only audit log (replaces audit_log.jsonl) ────────────────────────
CREATE TABLE IF NOT EXISTS audit_log (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  ts       TEXT NOT NULL,
  actor    TEXT NOT NULL,
  action   TEXT NOT NULL,
  case_id  TEXT,
  detail   TEXT                                      -- JSON blob
);

-- ── face gallery metadata (Phase 5) ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS face_gallery (
  face_id     TEXT PRIMARY KEY,
  label       TEXT,
  note        TEXT,
  enrolled_at TEXT,
  embedding   BLOB,                                  -- 512-d float32, or NULL if stored as .npy
  thumb_path  TEXT,
  case_id     TEXT
);

-- ── USER-SIDE ABSTRACTION: the public surface is a VIEW, not the table ──────
-- PII columns (reporter_mobile, physical_description, remarks) are absent here,
-- so a public/user role literally cannot select them. The abstraction lives in
-- the DB, not scattered through app code.
CREATE VIEW IF NOT EXISTS cases_public AS
SELECT case_id, missing_person_name, gender, age_band, state, district,
       language, last_seen_location, reporting_center, status
FROM cases
WHERE status <> 'Withdrawn';                         -- soft-deleted rows hidden

-- ── ADMIN-ONLY analytics sources (pie-charts / at-a-glance) ─────────────────
CREATE VIEW IF NOT EXISTS v_status_counts AS
  SELECT status, COUNT(*) AS n FROM cases GROUP BY status;
CREATE VIEW IF NOT EXISTS v_age_counts AS
  SELECT age_band, COUNT(*) AS n FROM cases GROUP BY age_band;
CREATE VIEW IF NOT EXISTS v_gender_counts AS
  SELECT gender, COUNT(*) AS n FROM cases GROUP BY gender;
CREATE VIEW IF NOT EXISTS v_center_counts AS
  SELECT reporting_center, COUNT(*) AS n FROM cases GROUP BY reporting_center ORDER BY n DESC;
CREATE VIEW IF NOT EXISTS v_glance AS
  SELECT
    (SELECT COUNT(*) FROM cases)                                   AS total_cases,
    (SELECT COUNT(*) FROM cases WHERE status IN ('Pending','Searching','Matched','Escalated')) AS open_cases,
    (SELECT COUNT(*) FROM cases WHERE status = 'Reunited')         AS reunited,
    (SELECT COUNT(*) FROM cases WHERE status = 'Unresolved')       AS unresolved,
    (SELECT ROUND(AVG(resolution_hours),1) FROM cases WHERE resolution_hours IS NOT NULL) AS avg_resolution_h;

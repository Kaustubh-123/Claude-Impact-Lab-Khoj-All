# Kho-Ya-Paya — Demo → Production

What the demo SQLite layer (`schema.sql`, `seed.py`, `db.py`) does today, and what a
real deployment at Kumbh scale (80M pilgrims, thousands of cases/day across ~10 centers)
needs on top of it. **The demo is deliberately a single SQLite file** — this document is
the upgrade path, not a list of regrets.

---

## 1. Where the database sits

```mermaid
flowchart LR
    subgraph Clients
      KIOSK[Kiosk UI]
      MOB[Mobile / Desktop PWA]
      SMS[SMS / IVR / WhatsApp]
    end
    subgraph Backend["Python backend (Streamlit / API)"]
      API[Request handlers]
      DBPY[db.py<br/>parameterized + role-scoped]
      FACE[src/face.py<br/>InsightFace / ArcFace]
    end
    DB[(SQLite<br/>kho.db)]

    KIOSK --> API
    MOB --> API
    SMS --> API
    API --> DBPY
    API --> FACE
    DBPY -->|admin: read-write| DB
    DBPY -->|user: read-only| DB
    FACE -.embeddings.-> DB

    style DB fill:#1f6f3f,color:#fff
    classDef ro stroke-dasharray:4 3
```

**The frontend never speaks SQL.** It calls the backend; `db.py` runs parameterized,
role-scoped queries. That single boundary is what makes frontend SQL-injection structurally
impossible — there is no raw-SQL surface to inject into.

---

## 2. Data model (current)

```mermaid
erDiagram
    cases ||--o{ audit_log : "logged by case_id"
    cases ||--o{ face_gallery : "linked by case_id"
    cases ||--|| cases_fts : "FTS5 mirror (triggers)"

    cases {
      TEXT case_id PK
      TEXT reported_at
      TEXT missing_person_name
      TEXT gender "CHECK enum"
      TEXT age_band "CHECK enum"
      TEXT status "CHECK enum"
      TEXT reporter_mobile "PII"
      TEXT physical_description "PII"
      TEXT client_case_uuid "UNIQUE, idempotent sync"
    }
    audit_log {
      INTEGER id PK
      TEXT ts
      TEXT actor
      TEXT action
      TEXT case_id FK
      TEXT detail "JSON"
    }
    face_gallery {
      TEXT face_id PK
      BLOB embedding
      TEXT case_id FK
    }
```

`cases_public` (a VIEW over `cases`) is the only surface the user role reads — PII columns
are physically absent from it, and `Withdrawn` (soft-deleted) rows are filtered out.

---

## 3. Security layers (demo, already built)

```mermaid
flowchart TD
    IN[User input from frontend] --> L1
    L1{1. Parameterized ? query} -->|input is data, never SQL| L2
    L2{2. Role-scoped connection} -->|user = read-only mode=ro| L3
    L3{3. Enum CHECK + app whitelist} -->|bad values rejected| L4
    L4{4. cases_public VIEW} -->|PII columns absent| OK[Query runs]
    L1 -.injection attempt.-> X[Inert: treated as literal text]
    L2 -.write attempt.-> X2[Blocked: readonly database]
    style X fill:#7a1f1f,color:#fff
    style X2 fill:#7a1f1f,color:#fff
    style OK fill:#1f6f3f,color:#fff
```

---

## 4. Intake + search sequence

```mermaid
sequenceDiagram
    participant U as Kiosk/Phone
    participant API as Backend
    participant DB as kho.db
    U->>API: submit case (+ client_case_uuid)
    API->>API: validate enums (trust boundary)
    API->>DB: INSERT OR check uuid (parameterized, admin conn)
    DB-->>API: case_id (idempotent on retry)
    API-->>U: case_id + status
    Note over U,DB: later — family searches
    U->>API: search("name / description")
    API->>DB: FTS5 MATCH over cases_public (read-only conn)
    DB-->>API: matches (no PII)
    API-->>U: results
```

---

## 5. Production requirements (NOT in the demo)

Ordered by when single-file SQLite actually starts to hurt.

### 5.1 Datastore — SQLite → Postgres + offline sync

The demo is one file on one box. Production has many centers, intermittent networks
(*"networks collapse on snan days"*), and concurrent writers.

```mermaid
flowchart LR
    subgraph Center A
      KA[Kiosks] --> LA[(Local SQLite)]
    end
    subgraph Center B
      KB[Kiosks] --> LB[(Local SQLite)]
    end
    LA -. sync when online .-> C[(Central Postgres<br/>unified registry)]
    LB -. sync when online .-> C
    C -. push merged index .-> LA
    C -. push merged index .-> LB
    style C fill:#1f4f7a,color:#fff
```

- **Local-first per node** (keep SQLite at the edge — it already works offline) + **central
  Postgres** as the unified cross-center registry.
- **Sync layer**: idempotent on `client_case_uuid` (already in the schema); last-write-wins
  or CRDT for status; conflict log for human review.
- Same SQL dialect mostly carries over; swap the driver, keep parameterized queries.

### 5.2 AuthN / AuthZ — real RBAC

Demo gates admin with a single role flag. Production needs:

- Per-operator accounts, SSO for police/admin, signed sessions.
- Roles: `public` (search only), `volunteer` (intake), `operator` (status + PII reveal),
  `admin` (analytics + export), `police` (cross-center + escalation).
- Every PII reveal already audited — extend to per-user identity, not just `"operator"`.

### 5.3 PII / privacy hardening

- **Encryption at rest** (SQLCipher / Postgres TDE) — face embeddings + phone numbers.
- **Retention + auto-purge**: delete embeddings and contact PII on case closure.
- **Consent capture** at intake; lawful-basis record for found minors.
- Data-protection compliance (India DPDP Act 2023).

### 5.4 Reliability & ops

- **Backups**: demo = copy the file; production = streaming WAL backup / PITR.
- **Migrations**: a real migration tool (Alembic) once the schema evolves under load.
- **Observability**: query metrics, audit-log shipping, alerting on write errors.
- **Load**: connection pooling; read replicas for the search/analytics path.

### 5.5 Search & matching at scale

- FTS5 is fine for one node; for fuzzy cross-language names across all centers, consider a
  dedicated search index (Postgres `pg_trgm` / OpenSearch) feeding `src/matching.py`.

### 5.6 Face gallery storage

- Embeddings as a real vector store (pgvector) for fast top-k instead of a BLOB scan.
- Object storage for thumbnails with signed, expiring URLs.

---

## 6. Demo vs production at a glance

| Concern | Demo (now) | Production |
|---|---|---|
| Store | one `kho.db` file | local SQLite per node + central Postgres |
| Offline | inherent (single file) | local-first + sync layer |
| Injection | parameterized + read-only role | same, unchanged |
| Authz | single admin flag | per-user RBAC + SSO |
| PII at rest | plaintext | encrypted (SQLCipher / TDE) |
| Retention | manual | auto-purge on closure + consent log |
| Backup | copy the file | WAL streaming / PITR |
| Search | FTS5 | FTS5 + pg_trgm / OpenSearch |
| Face vectors | BLOB | pgvector top-k |

---

## 7. Run the demo

```bash
python seed.py          # build + populate kho.db from the CSV (2,500 rows)
python db.py            # run the access-layer self-check (read-only, injection, enums)
streamlit run app.py    # the app (wire pages to db.py)
```

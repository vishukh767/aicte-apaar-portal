# PS#3 Backend Schema: AICTE Student Admission Verification Portal

> **Project context (shared across all 6 files):** AICTE hackathon, Problem Statement #3. Today colleges report admissions to AICTE only as aggregate totals, so quota and intake violations are found months later. This prototype lets institutions submit student-level admission records, validates them against approved intake and quota rules using APAAR IDs, flags duplicates across colleges, and gives AICTE officers a short list of exceptions to review. Working name: **AICTE Student Admission Verification Portal**.
>
> **Sibling files:** 01-prd.md, 02-app-flow.md, 03-trd.md, 04-ui-ux-brief.md, 05-backend-schema.md, 06-implementation-plan.md
>
> **Locked decisions (do not contradict these in any file):**
> - Prototype uses a **mock APAAR gateway** and **100% synthetic student data**. No real Aadhaar, APAAR or student data anywhere. Never claim integration with real APAAR, DigiLocker or NAD.
> - Decision support, not adjudication. The system flags, AICTE officers decide. Quota breaches create exceptions for review; they do not silently delete or auto-reject students.
> - Raw APAAR numbers are **never stored**. Store only a keyed hash (HMAC-SHA256 with a secret key from the environment) plus the last 4 characters.
> - Every rule is data: code, parameters, source reference, and a verified flag. All quota numbers are PROVISIONAL until checked against the real APH and regulations.
> - Stack: Python FastAPI, SQLite for the prototype (portable SQL, Postgres later), server-rendered HTML pages (Jinja2) with minimal vanilla JavaScript. No Redis, no Bloom filter, no CDN, no build step. Runs fully offline.
> - **UI looks like a minimal government website and never shows backend details** (no hashes, JSON, endpoint names, stack traces, internal rule codes, engine scores, database IDs). Show a visible "Prototype, not an official AICTE website" notice.
> - Roles: Institution (admissions officer), AICTE Officer, AICTE Director (read-only aggregates). Public credential check is optional.

## 1. Entities

```
institutions 1--* users
institutions 1--* programs
institutions 1--* batches 1--* students
students 1--* validation_results
students 1--* duplicate_links
students 1--0..1 cases 1--* case_decisions
rules, message_catalog, audit_log: standalone lookups
```

## 2. DDL (portable SQL; SQLite types shown)

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE institutions (
  id            TEXT PRIMARY KEY,
  aicte_code    TEXT UNIQUE NOT NULL,
  name          TEXT NOT NULL,
  state         TEXT NOT NULL,
  region        TEXT NOT NULL,
  institution_type TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE users (
  id            TEXT PRIMARY KEY,
  email         TEXT UNIQUE NOT NULL,
  name          TEXT NOT NULL,
  role          TEXT NOT NULL CHECK (role IN ('institution','officer','director')),
  institution_id TEXT REFERENCES institutions(id),
  pw_hash       TEXT NOT NULL,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE programs (
  id            TEXT PRIMARY KEY,
  institution_id TEXT NOT NULL REFERENCES institutions(id),
  academic_year TEXT NOT NULL,
  name          TEXT NOT NULL,
  level         TEXT,
  approved_intake INTEGER NOT NULL CHECK (approved_intake >= 0),
  UNIQUE (institution_id, academic_year, name)
);

CREATE TABLE batches (
  id            TEXT PRIMARY KEY,
  institution_id TEXT NOT NULL REFERENCES institutions(id),
  academic_year TEXT NOT NULL,
  version       INTEGER NOT NULL DEFAULT 1,
  filename      TEXT NOT NULL,
  storage_path  TEXT NOT NULL,
  row_count     INTEGER,
  state         TEXT NOT NULL CHECK (state IN ('uploaded','file_rejected','validating','validated','complete')),
  progress_pct  INTEGER NOT NULL DEFAULT 0,
  uploaded_by   TEXT REFERENCES users(id),
  uploaded_at   TEXT NOT NULL DEFAULT (datetime('now')),
  finished_at   TEXT,
  UNIQUE (institution_id, academic_year, version)
);

CREATE TABLE students (
  id            TEXT PRIMARY KEY,
  batch_id      TEXT NOT NULL REFERENCES batches(id),
  institution_id TEXT NOT NULL REFERENCES institutions(id),
  program_id    TEXT NOT NULL REFERENCES programs(id),
  apaar_hmac    TEXT,
  apaar_last4   TEXT,
  full_name     TEXT NOT NULL,
  birth_year    INTEGER,
  category      TEXT,
  quota_type    TEXT NOT NULL DEFAULT 'general',
  admission_date TEXT NOT NULL,
  status        TEXT NOT NULL CHECK (status IN (
                  'valid','provisional','exception_duplicate','exception_over_limit',
                  'exception_invalid','exception_expired','cleared_by_officer','withdrawn')),
  reason_code   TEXT,
  provisional_expires_on TEXT,
  superseded    INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_students_hmac ON students (apaar_hmac) WHERE superseded = 0;
CREATE INDEX idx_students_program ON students (program_id, admission_date);
CREATE INDEX idx_students_inst_status ON students (institution_id, status);

CREATE TABLE validation_results (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id    TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  rule_code     TEXT NOT NULL,
  outcome       TEXT NOT NULL CHECK (outcome IN ('pass','fail','not_checked')),
  detail        TEXT
);
CREATE INDEX idx_vr_student ON validation_results (student_id);

CREATE TABLE duplicate_links (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  student_id    TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
  other_student_id TEXT NOT NULL REFERENCES students(id),
  kind          TEXT NOT NULL CHECK (kind IN ('same_file','other_institution')),
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE cases (
  id            TEXT PRIMARY KEY,
  student_id    TEXT NOT NULL REFERENCES students(id),
  case_type     TEXT NOT NULL,
  state         TEXT NOT NULL CHECK (state IN ('open','institution_action_requested','accepted','escalated','closed')),
  reference_no  TEXT UNIQUE NOT NULL,
  opened_at     TEXT NOT NULL DEFAULT (datetime('now')),
  closed_at     TEXT
);
CREATE INDEX idx_cases_state ON cases (state, case_type);

CREATE TABLE case_decisions (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  case_id       TEXT NOT NULL REFERENCES cases(id),
  officer_id    TEXT NOT NULL REFERENCES users(id),
  decision      TEXT NOT NULL CHECK (decision IN ('accept','ask_institution','escalate')),
  note          TEXT,
  decided_at    TEXT NOT NULL DEFAULT (datetime('now')),
  CHECK (decision <> 'accept' OR (note IS NOT NULL AND length(trim(note)) > 0))
);

CREATE TABLE rules (
  code          TEXT PRIMARY KEY,
  rule_type     TEXT NOT NULL,
  params        TEXT NOT NULL,
  source_ref    TEXT,
  verified      INTEGER NOT NULL DEFAULT 0,
  active        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE message_catalog (
  reason_code   TEXT PRIMARY KEY,
  lang          TEXT NOT NULL DEFAULT 'en',
  message       TEXT NOT NULL,
  what_to_do    TEXT NOT NULL
);

CREATE TABLE audit_log (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id      TEXT,
  action        TEXT NOT NULL,
  entity        TEXT NOT NULL,
  entity_id     TEXT,
  detail        TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
```

## 3. Notes

- **No raw APAAR column exists.** Only `apaar_hmac` (HMAC-SHA256 with an environment key) and `apaar_last4`. The key is never in the database.
- **Duplicate detection:** same-file duplicates by grouping on `apaar_hmac`; cross-institution duplicates by an indexed lookup on `apaar_hmac` among non-superseded rows of other institutions. The hash is intentionally not UNIQUE: duplicates must be detectable, not rejected by the database.
- **Resubmission:** a new batch version marks earlier student rows for that institution and year `superseded = 1`.
- **Quota counting:** per program, order by `admission_date` then row order; count valid and provisional rows against `approved_intake` and each quota cap from rules.
- **Director queries** use aggregate views only (counts by state, region, program type). Do not give the director role access to the `students` table.
- **Reason codes** in `students.reason_code` and `validation_results.rule_code` are internal. Pages must read text only from `message_catalog`.
- **Audit log:** application role should have insert-only access.
- **Postgres later:** replace TEXT ids with UUID, datetime defaults with `now()`, partial indexes work as is.

## 4. Seed data

| Table | Seed |
|---|---|
| institutions, users | 40 synthetic institutions across 8 states; 3 demo users (one per role) plus one institution user per institution |
| programs | about 120 with approved intake values |
| rules | total_cap, quota_cap_pct (TFW, EWS; verified = 0), provisional_expiry (30 days), id_format (verified = 0), duplicate_across |
| message_catalog | one row per reason code in 04-ui-ux-brief.md section 3, English now, Hindi later |
| students | 10,000 synthetic rows with seeded violations (see 03-trd.md section 10) and a ground-truth file |

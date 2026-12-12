# PS#3 TRD: AICTE Student Admission Verification Portal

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

## 1. Architecture

```
Browser (server-rendered pages, minimal JS)
   |
FastAPI app: routes, auth/RBAC, templates, message catalog
   |-- ingestion service   (CSV parse, structure check)
   |-- validation service  (format, gateway lookup, duplicates, quota)
   |-- mock APAAR gateway  (separate module, same interface a real one would have)
   |-- reporting service   (aggregates, exports)
   |
SQLite (WAL mode)  +  local file store for uploads and exports
```

The user-facing text never comes from the services directly. Services return reason codes; a **message catalog** maps each code to a plain-language sentence. This is how "no backend stuff on screen" is enforced.

## 2. Stack

| Layer | Choice | Note |
|---|---|---|
| Language and API | Python 3.11, FastAPI | |
| Pages | Jinja2 templates, plain CSS, a little vanilla JS | Core flows work without JavaScript |
| Database | SQLite with WAL, SQLAlchemy | Portable SQL; Postgres later |
| Background work | In-process worker thread with a jobs table | Enough for 10,000 rows |
| Hashing | Python hmac with SHA-256, key from environment | Key is not in the database |
| Tests | pytest | Includes ground-truth tests |
| Deploy | Single process, runs offline | |

## 3. Validation pipeline (per batch)

1. **Structure check:** required columns, types, max rows. Failure rejects the file and saves nothing.
2. **Normalize:** trim, upper-case IDs, parse dates, map category and quota names.
3. **Per-record checks:**
   - Required fields present.
   - APAAR format via a configurable validator.
   - Mock gateway lookup: exists, status active, name similar (loose match). Gateway failure yields "could not be checked", not a rejection.
   - Keyed hash computed; raw ID dropped from memory after the call.
4. **Duplicates:** same hash within the file, and same hash in another institution's active records (indexed lookup).
5. **Quota evaluation per program, in admission-date order:** running counts against approved intake and each quota cap. Records after a limit are marked over limit.
6. **Provisional handling:** records without an APAAR ID get an expiry date from the rules table.
7. **Persist** results with reason codes. Exceptions create cases for officers.

Validation runs set-based where possible (SQL group counts) so 10,000 rows stay fast.

## 4. Rule engine

Rules are rows in the rules table.

| rule_type | Params (summary) | Example |
|---|---|---|
| total_cap | cap = approved intake | Admitted count at most approved intake |
| quota_cap_pct | quota name, percent of intake | TFW at most a percent of intake (PROVISIONAL) |
| provisional_expiry | days | Provisional record expires after 30 days |
| id_format | pattern, length | APAAR format check (PROVISIONAL) |
| duplicate_across | scope | Same student at another institution |

Each rule has a source_ref and a verified flag. The UI shows the source in plain words ("Approval Process Handbook, Chapter X") only when verified; otherwise it says "as configured".

## 5. Mock APAAR gateway

A separate module with the interface: lookup(apaar_id) returns exists, status, name, date of birth year. Backed by the synthetic dataset. Deterministic. Supports injected failures for testing. Clearly labeled as mock in code and docs; never presented as a real service.

## 6. Privacy design

- Raw APAAR never persisted. Store HMAC-SHA256 hash and last 4 characters.
- Plain SHA-256 is not used because the ID space is small and could be brute-forced.
- Names and dates of birth are synthetic; stored only to make the demo realistic.
- UI masks IDs and hides student rows from directors.
- Audit log records who viewed or decided on a case.
- Not legal advice: DPDP Act obligations (including minors) must be checked before any real use.

## 7. Routes (internal; not shown to users)

| Area | Routes (summary) | Roles |
|---|---|---|
| Auth | sign in, sign out | all |
| Institution | programs, upload, batch status, results, exceptions, history | institution |
| Officer | inbox, case detail, decide | AICTE officer |
| Director | overview, by state, by program type | director |
| Help | template download, guide, glossary | all |
| Status | batch progress (JSON polled by a small script) | institution |

Pages are server-rendered. The progress route returns only a percentage and a plain status word, never internals.

## 8. Performance budget (targets, measure them)

- Upload and structure check: under 2 s for 10,000 rows.
- Validation: under 30 s for 10,000 rows on a laptop CPU.
- Pages render in under 1 s after validation.

## 9. Security

- Sessions with signed cookies, role checks on every route, institution scoping on every query.
- CSRF protection on forms. Upload size and row limits.
- No stack traces to users; errors show a reference number and are logged.
- All assets local; no external requests.

## 10. Synthetic data and tests

**Generator (fixed seed):** 40 institutions, about 120 programs, 10,000 students, with seeded cases: 6 programs over intake, 4 over a quota cap, 60 students admitted at two colleges, 300 without APAAR IDs (some expired), 100 invalid IDs, 20 gateway failures.

**Tests:**
- Ground-truth tests: every seeded case appears as an exception with the expected reason; clean records produce none. This proves the rules work as specified. It is **not** an accuracy measurement, because the generator defines the truth.
- Unit tests for each rule type and normalizer.
- Message-catalog test: every reason code has a plain sentence; no UI text contains hashes, "JSON", "API", "HMAC", "Bloom", stack traces, or rule codes.
- Role-access tests: institution A cannot see institution B; director sees no student rows.
- Performance test: 10,000 rows, report the time.

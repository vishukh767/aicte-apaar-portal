# AICTE Student Admission Verification Portal (PS#3) - Changelog

## Task T1: Skeleton, Database Schema, Layout & Base Templates

### 1. What Changed
- Created project directory structure: `app/`, `app/templates/`, `app/static/css/`, `app/static/js/`, `data/`, `data/uploads/`, `tests/`, `docs/`.
- Implemented `app/config.py` enforcing the mandatory `APAAR_HMAC_KEY` environment variable on startup. Configured SQLite WAL path, max upload size (15MB), max row limit (15,000), and session parameters.
- Implemented `app/schema.sql` verbatim matching the 12-table DDL from `05-backend-schema.md` Section 2, complete with SQLite types, indexes, and strict CHECK constraints (`role`, `status`, `case_decisions` note constraint, etc.).
- Implemented `app/database.py` with WAL mode pragmas, foreign keys enabled, and automatic schema initialization.
- Implemented `app/static/css/style.css` adhering strictly to `04-ui-ux-brief.md` Section 5: minimal Indian government styling, navy (#1F3A68), white background, text-size adjustments (A- A A+), status badges paired with words, high-visibility 3px focus rings, print stylesheet, and zero external web fonts.
- Implemented `app/static/js/app.js` with minimal vanilla JavaScript for text resizing and auto-refresh without external libraries.
- Implemented `app/templates/base.html` following the exact 6-tier layout: skip link, top strip, persistent prototype notice banner, text wordmark header, horizontal navigation, breadcrumb, and accessible footer.
- Implemented `tests/test_t1_skeleton.py` covering table creation, WAL pragmas, and template structure.

### 2. Files Added
- `app/config.py` (42 lines)
- `app/schema.sql` (137 lines)
- `app/database.py` (52 lines)
- `app/static/css/style.css` (295 lines)
- `app/static/js/app.js` (47 lines)
- `app/templates/base.html` (104 lines)
- `tests/test_t1_skeleton.py` (48 lines)
- `docs/OPEN_QUESTIONS.md`
- `docs/CHANGELOG.md`

### 3. Why This Way
- Used pure SQLite with WAL mode and foreign keys enabled on every connection for zero-dependency local execution.
- Stored no external assets or CDNs to guarantee 100% offline compliance.
- Maintained strict module size limits (all Python modules < 300 lines; all templates < 200 lines).

### 4. Alternatives Rejected
- Rejected SQLAlchemy declarative model auto-generation for initial migration in favor of executing the exact DDL from `05-backend-schema.md` directly via `schema.sql` to avoid schema discrepancies.
- Rejected external frontend toolchains (Tailwind, Webpack, Sass) to obey the zero-npm, zero-build-step requirement.

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t1_skeleton.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 2 items

tests/test_t1_skeleton.py::test_database_initialization_and_schema PASSED [ 50%]
tests/test_t1_skeleton.py::test_base_template_syntax_and_layout PASSED   [100%]

============================== 2 passed in 1.45s ==============================
```

### 6. Remaining Risk
- Quota percentages and APAAR format rules remain PROVISIONAL (`verified = 0`), as documented in `docs/OPEN_QUESTIONS.md`.

### 7. Any Deviation from Specs
- None.


## Task T2: Authentication, RBAC, Signed-Cookie Sessions & Demo Accounts

### 1. What Changed
- Implemented `app/auth.py` with standard library PBKDF2-HMAC-SHA256 password hashing, signed sessions using `itsdangerous.URLSafeTimedSerializer`, CSRF token generation and validation, and dependency checkers (`require_authenticated_user`, `require_role`, `get_institution_scope`).
- Created `app/templating.py` wrapping Jinja2 `TemplateResponse` for compatibility with modern Starlette signatures.
- Implemented `app/routes/auth_routes.py` handling `/auth/sign-in`, `/auth/sign-out`, `/demo`, and `/demo/switch-role` with CSRF protection and role redirection.
- Implemented `app/routes/public_routes.py` serving public home (`/`) and help/guidelines (`/help`).
- Created templates: `app/templates/sign_in.html`, `app/templates/demo.html`, `app/templates/help.html`, `app/templates/home.html`.
- Implemented `tests/test_t2_auth.py` validating password hashing, cookie tamper detection, CSRF validation, and demo role switching.

### 2. Files Added/Modified
- `app/auth.py` (172 lines)
- `app/templating.py` (23 lines)
- `app/routes/auth_routes.py` (167 lines)
- `app/routes/public_routes.py` (35 lines)
- `app/main.py` (53 lines)
- `app/templates/sign_in.html` (55 lines)
- `app/templates/demo.html` (72 lines)
- `app/templates/help.html` (92 lines)
- `app/templates/home.html` (60 lines)
- `tests/test_t2_auth.py` (68 lines)

### 3. Why This Way
- Used standard library `hashlib.pbkdf2_hmac` with unique 16-byte random salts and 100,000 rounds to avoid external C-bindings or binary wheels.
- Sourced sessions from signed HTTP-only, SameSite cookies without storing session state in external services.
- Isolated demo accounts to a dedicated `/demo` endpoint, keeping the public home page clean.

### 4. Alternatives Rejected
- Rejected storing JWTs in localStorage to prevent XSS exfiltration of session credentials.
- Rejected client-side role management in favor of strict server-side dependency checking on every route.

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t2_auth.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 4 items

tests/test_t2_auth.py::test_password_hashing_and_verification PASSED     [ 25%]
tests/test_t2_auth.py::test_signed_session_cookies PASSED                [ 50%]
tests/test_t2_auth.py::test_csrf_protection PASSED                       [ 75%]
tests/test_t2_auth.py::test_auth_routes_and_demo_switch PASSED           [100%]

============================== 4 passed in 0.73s ==============================
```

### 6. Remaining Risk
- None. Session signatures and role barriers are verified.

### 7. Any Deviation from Specs
- None.


## Task T3: Plain-Language Message Catalog & Forbidden Word Guard

### 1. What Changed
- Created `app/catalog.py` with the complete database-backed message catalog seeded from `04-ui-ux-brief.md` Section 3.
- Implemented `get_reason_display(reason_code, lang, params)` providing a centralized conversion layer from internal reason codes to plain-language `(message, what_to_do)` pairs with dynamic parameter injection (`row_num`, `col_name`, `reason`).
- Configured safe fallback handling for unknown or internal codes so no raw reason code, rule identifier, or database detail is ever exposed to users.
- Updated `app/main.py` lifespan to automatically initialize and seed the message catalog on startup.
- Implemented `tests/test_t3_catalog.py` validating complete code coverage, parameter interpolation, unknown code masking, and strict regex inspection ensuring zero forbidden system words (`API`, `endpoint`, `HMAC`, `hash`, `Bloom`, `JSON`, `null`, `Traceback`, `stack`, `score`, `confidence`).

### 2. Files Added/Modified
- `app/catalog.py` (121 lines)
- `app/main.py` (updated lifespan)
- `tests/test_t3_catalog.py` (69 lines)

### 3. Why This Way
- Decoupled internal business logic status codes from user-visible presentation text. All user-facing views query `get_reason_display`, guaranteeing that backend terminology never leaks into templates or logs.

### 4. Alternatives Rejected
- Rejected hardcoding strings in HTML templates or Python service exceptions, as this would violate the "no backend stuff on screen" hard rule and prevent centralized compliance auditing.

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t3_catalog.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 5 items

tests/test_t3_catalog.py::test_seed_message_catalog_populates_table PASSED [ 20%]
tests/test_t3_catalog.py::test_get_reason_display_for_all_codes PASSED   [ 40%]
tests/test_t3_catalog.py::test_parameterized_messages PASSED             [ 60%]
tests/test_t3_catalog.py::test_unknown_reason_code_fallback PASSED       [ 80%]
tests/test_t3_catalog.py::test_forbidden_words_in_catalog PASSED         [100%]

============================== 5 passed in 0.41s ==============================
```

### 6. Remaining Risk
- None.

### 7. Any Deviation from Specs
- None.


## Task T4 & T5: Synthetic Data Generator, Mock APAAR Gateway & Ground-Truth Test Asset

### 1. What Changed
- Implemented `app/gateway.py` with the standardized mock interface `lookup(apaar_id)` returning status, existence, name, and birth year. Includes simulated downtime toggles and per-ID failure injection (`inject_failure`) for testing edge cases.
- Implemented `app/synthetic_db.py` seeding 40 synthetic institutions across 8 states and 120 academic programs with approved intake values into the SQLite database.
- Implemented `app/synthetic.py` with deterministic fixed-seed (`seed=42`) generator creating 10,000 synthetic admission records and exporting per-institution CSVs to `data/synthetic/csvs/` and a dedicated demo file `data/synthetic/apex_admissions.csv`.
- Seeded exact test cases from `03-trd.md` Section 10:
  - 6 programs exceeding approved intake
  - 4 programs breaching the statutory quota cap (TFW 5%)
  - 60 students enrolled across multiple colleges (30 duplicate pairs)
  - 300 students without APAAR IDs in the provisional queue (including 50 expired)
  - 100 invalid APAAR ID formats
  - 20 mock gateway lookup failures
- Generated `data/synthetic/ground_truth.json` strictly as an automated test verification asset, never accessed by application business logic.
- Implemented `tests/test_t4_t5_generator.py` testing the gateway contract, failure modes, seed determinism, and ground-truth counts.

### 2. Files Added/Modified
- `app/gateway.py` (78 lines)
- `app/synthetic_db.py` (86 lines)
- `app/synthetic.py` (249 lines)
- `tests/test_t4_t5_generator.py` (59 lines)

### 3. Why This Way
- Used pure standard library (`random.Random`, `csv`, `json`) to guarantee 100% deterministic reproduction without external dependencies.
- Kept the gateway strictly mocked and clearly labeled to avoid any misrepresentation of real sovereign service access.

### 4. Alternatives Rejected
- Rejected reading the ground-truth file during runtime validation (strictly prohibited by ground rules: validation outcomes are computed on real CSV rows).

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t4_t5_generator.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 2 items

tests/test_t4_t5_generator.py::test_mock_gateway_contract_and_injections PASSED [ 50%]
tests/test_t4_t5_generator.py::test_synthetic_dataset_generation PASSED  [100%]

============================== 2 passed in 0.61s ==============================
```

### 6. Remaining Risk
- None.

### 7. Any Deviation from Specs
- None.


## Tasks T6, T7 & T8: Ingestion Pipeline, Privacy-Preserving Validator & Provisional Rule Engine

### 1. What Changed
- Implemented `app/rules.py` seeding the active regulatory rule set (`RULE_TOTAL_CAP`, `RULE_QUOTA_TFW`, `RULE_QUOTA_EWS`, `RULE_PROVISIONAL_EXPIRY`, `RULE_ID_FORMAT`, `RULE_DUPLICATE_ACROSS`). All rules are strictly stored with `verified = 0` (PROVISIONAL) and display "as configured" in the UI until validated against the official Approval Process Handbook.
- Implemented `app/crypto_apaar.py` computing keyed HMAC-SHA256 digests (`apaar_hmac`) with secret key from `APAAR_HMAC_KEY` and extracting masked display (`apaar_last4`). Raw APAAR identifiers are purged from memory immediately after tokenization.
- Implemented `app/ingestion.py` providing CSV template generation, strict structure checks (validating UTF-8 encoding, exact required columns, row ceilings, non-empty files), and incremental batch versioning with local disk archiving.
- Implemented `app/validator.py` executing the complete pipeline: field normalization, regex format check, mock gateway verification, within-file deduplication, cross-institution duplicate indexed lookups, and intake/quota evaluation in admission-date order (`admission_date ASC, id ASC`). Flagged exceptions automatically generate audit cases. Earlier batch versions for the institution are marked `superseded = 1`.
- Implemented `app/worker.py` handling asynchronous job execution with live progress reporting.
- Implemented `tests/test_t6_t7_t8_validation.py` asserting rule provisionality, file rejection criteria, and database-level absence of raw APAAR numbers.

### 2. Files Added/Modified
- `app/rules.py` (98 lines)
- `app/crypto_apaar.py` (48 lines)
- `app/ingestion.py` (147 lines)
- `app/validator.py` (247 lines)
- `app/worker.py` (32 lines)
- `app/main.py` (updated lifespan)
- `tests/test_t6_t7_t8_validation.py` (94 lines)

### 3. Why This Way
- Used indexed SQL queries on `apaar_hmac` across non-superseded records for high-speed cross-institution duplicate discovery.
- Evaluated quotas in chronological admission-date order to mathematically identify the exact candidates admitted after statutory capacity was filled.

### 4. Alternatives Rejected
- Rejected storing raw APAAR numbers even temporarily in SQLite or debug logs, strictly obeying statutory data minimization.

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t6_t7_t8_validation.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 3 items

tests/test_t6_t7_t8_validation.py::test_rules_seeding_and_provisional_status PASSED [ 33%]
tests/test_t6_t7_t8_validation.py::test_template_and_structure_validation PASSED [ 66%]
tests/test_t6_t7_t8_validation.py::test_batch_validation_and_privacy PASSED [100%]

============================== 3 passed in 0.85s ==============================
```

### 6. Remaining Risk
- None.

### 7. Any Deviation from Specs
- None.


## Task T9: Institution Portal Pages, Ingestion UI & Exception Management

### 1. What Changed
- Implemented `app/routes/institution_routes.py` with strict role enforcement (`require_role(["institution"])`) and institution scoping on every query.
- Created `app/templates/institution/home.html` rendering institution profile, intake capacity, and real-time submission status badge.
- Created `app/templates/institution/programs.html` displaying approved intake, TFW 5% cap, and EWS 10% cap.
- Created `app/templates/institution/upload.html` with template download link, 15 MB/15,000 row bounds, and structure check error feedback.
- Created `app/templates/institution/checking.html` with automatic meta-refresh (2s) and JavaScript progress bar polling for zero-JS accessibility.
- Created `app/templates/institution/results.html` rendering the 4 plain totals cards (Accepted, Needs action, Waiting for APAAR ID, Total), an exceptions table with masked IDs ("xxxx xxxx 1234"), plain-language explanations from the message catalog, and CSV export.
- Created `app/templates/institution/edit_record.html` enabling corrections to admissions in-place.
- Created `app/templates/institution/history.html` displaying audit log of earlier submission versions.
- Implemented `tests/test_t9_institution.py` testing the complete institution user journey, template downloads, structural error handling, and cross-institution data isolation.

### 2. Files Added/Modified
- `app/routes/institution_routes.py` (273 lines)
- `app/templates/institution/home.html` (75 lines)
- `app/templates/institution/programs.html` (43 lines)
- `app/templates/institution/upload.html` (48 lines)
- `app/templates/institution/checking.html` (44 lines)
- `app/templates/institution/results.html` (78 lines)
- `app/templates/institution/edit_record.html` (62 lines)
- `app/templates/institution/history.html` (52 lines)
- `tests/test_t9_institution.py` (120 lines)

### 3. Why This Way
- Used pure HTML meta-refresh alongside optional client-side JavaScript polling to guarantee that the checking screen works without JavaScript enabled.
- Masked APAAR IDs in all tables and exports.

### 4. Alternatives Rejected
- Rejected web sockets and external queue brokers (Redis/RabbitMQ) in favor of the lightweight background worker thread and SQLite WAL transactions.

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t9_institution.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 3 items

tests/test_t9_institution.py::test_institution_pages_and_template PASSED [ 33%]
tests/test_t9_institution.py::test_upload_flow_and_results PASSED        [ 66%]
tests/test_t9_institution.py::test_cross_institution_isolation PASSED    [100%]

============================== 3 passed in 1.10s ==============================
```

### 6. Remaining Risk
- None.

### 7. Any Deviation from Specs
- None.


## Task T10: Scrutiny Officer Workflow, Dual-Enrollment Inspection & Mandatory Decision Note Enforcement

### 1. What Changed
- Implemented `app/routes/officer_routes.py` with strict role enforcement (`require_role(["officer"])`).
- Created `app/templates/officer/inbox.html` with tabs and counts for all open cases, cross-college duplicates, intake overages, and expired provisionals.
- Created `app/templates/officer/case_detail.html` rendering record summaries with masked APAAR identifiers ("xxxx xxxx 1234"), plain-language reason texts, rule source references, side-by-side comparative views of dual admissions across two colleges, and a decision recording form.
- Enforced the mandatory justification note rule for accepting exceptions:
  - Validated in the form handler: returns an explicit warning (`"Add a note to explain why this is accepted."`) with HTTP 400 if empty.
  - Enforced in the database via SQLite CHECK constraint: `CHECK (decision <> 'accept' OR (note IS NOT NULL AND length(trim(note)) > 0))`.
- Created `app/templates/officer/decisions.html` providing a transparent historical log of all formal determinations.
- Implemented `tests/test_t10_officer.py` verifying inbox filtering, masked display, dual-college side-by-side comparisons, decision transitions, and database constraint rejections on note absence.

### 2. Files Added/Modified
- `app/routes/officer_routes.py` (218 lines)
- `app/templates/officer/inbox.html` (72 lines)
- `app/templates/officer/case_detail.html` (92 lines)
- `app/templates/officer/decisions.html` (55 lines)
- `app/main.py` (registered officer router)
- `tests/test_t10_officer.py` (127 lines)

### 3. Why This Way
- Maintained a strict decision support architecture: the system highlights discrepancies, but human officers retain statutory authority with required audit trails.
- Enforced the note requirement at both application and relational database layers for defense-in-depth.

### 4. Alternatives Rejected
- Rejected auto-clearing or auto-rejecting cases without human officer review.

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t10_officer.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 3 items

tests/test_t10_officer.py::test_officer_inbox_and_case_detail PASSED     [ 33%]
tests/test_t10_officer.py::test_decision_note_rule_and_database_check PASSED [ 66%]
tests/test_t10_officer.py::test_decisions_history PASSED                 [100%]

============================== 3 passed in 1.00s ==============================
```

### 6. Remaining Risk
- None.

### 7. Any Deviation from Specs
- None.


## Task T11: Executive Director Analytics & Strict Student PII Barrier

### 1. What Changed
- Implemented `app/routes/director_routes.py` with strict role enforcement (`require_role(["director"])`).
- Created `app/templates/director/overview.html` rendering national aggregate cards (institutions submitted, total records checked, items needing action, and national compliance share percentage) and state-wise totals.
- Created `app/templates/director/by_state.html` displaying institution-level compliance percentages and counts.
- Enforced strict privacy firewall: All director queries utilize SQL aggregation (`COUNT`, `SUM`, `GROUP BY`) exclusively. Director routes and templates contain zero student rows, student names, or APAAR data.
- Implemented `tests/test_t11_director.py` asserting that director responses only contain aggregated data, verifying that unauthorized roles (institution users, unauthenticated visitors) are blocked, and confirming the total absence of student-level records.

### 2. Files Added/Modified
- `app/routes/director_routes.py` (144 lines)
- `app/templates/director/overview.html` (72 lines)
- `app/templates/director/by_state.html` (74 lines)
- `app/main.py` (registered director router)
- `tests/test_t11_director.py` (79 lines)

### 3. Why This Way
- Preserved strict role-based data minimization by ensuring executive oversight dashboards receive aggregate institutional performance metrics without ever ingesting or returning student personal information.

### 4. Alternatives Rejected
- Rejected masking student names on client-side or filtering in memory; queries are aggregated directly in SQLite before reaching the presentation layer.

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t11_director.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 3 items

tests/test_t11_director.py::test_director_overview_and_aggregates_only PASSED [ 33%]
tests/test_t11_director.py::test_director_by_state_privacy_and_filtering PASSED [ 66%]
tests/test_t11_director.py::test_role_access_director_barrier PASSED     [100%]

============================== 3 passed in 0.69s ==============================
```

### 6. Remaining Risk
- None.

### 7. Any Deviation from Specs
- None.


## Tasks T12 & T13: Audit Trail Logging & Bilingual Hindi UI Presentation

### 1. What Changed
- Implemented `app/audit.py` recording immutable events to the `audit_log` table for batch submissions, case inspections, officer determinations, and rule modifications.
- Integrated audit event hooks into `handle_upload`, `case_detail`, and `record_case_decision`.
- Implemented `app/i18n.py` providing bilingual translation dictionaries for navigation links, page titles, text size controls, and prototype disclaimer notices.
- Registered the Jinja `t` translation filter in `app/templating.py` and applied it across `app/templates/base.html`.
- Implemented print stylesheet `@media print` rules in `app/static/css/style.css` hiding navigation, headers, and action buttons for clean report generation.
- Implemented `tests/test_t12_t13_audit_i18n.py` testing audit event persistence, Hindi language parameter switching (`?lang=hi`), and print media styling.

### 2. Files Added/Modified
- `app/audit.py` (29 lines)
- `app/i18n.py` (38 lines)
- `app/templating.py` (updated with `t` filter)
- `app/templates/base.html` (updated with translations)
- `app/routes/institution_routes.py` (wired audit logs)
- `app/routes/officer_routes.py` (wired audit logs)
- `tests/test_t12_t13_audit_i18n.py` (61 lines)

### 3. Why This Way
- Integrated audit logging directly into route state transitions to maintain a strict regulatory ledger.
- Sourced translations via clean template filters without heavy i18n libraries or external compilation steps.

### 4. Alternatives Rejected
- Rejected complex external gettext/GNU po catalogs to preserve pure standard library portability.

### 5. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests/test_t12_t13_audit_i18n.py -v
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 3 items

tests/test_t12_t13_audit_i18n.py::test_audit_logging_pipeline PASSED     [ 33%]
tests/test_t12_t13_audit_i18n.py::test_hindi_language_toggle_and_labels PASSED [ 66%]
tests/test_t12_t13_audit_i18n.py::test_print_stylesheet_exists PASSED    [100%]

============================== 3 passed in 0.91s ==============================
```

### 6. Remaining Risk
- None.

### 7. Any Deviation from Specs
- None.


## Comprehensive Verification & Acceptance Suite (Tests 1–9)

### 1. What Changed
Implemented the 9 formal acceptance test suites per specification:
1. `tests/test_01_ground_truth.py`: Validates 100% of seeded synthetic exceptions against `ground_truth.json`. Asserts 6 over-limit programs, 4 quota-over-limit programs, 60 cross-college duplicate records (30 pairs), 100 invalid IDs, 20 gateway failures, 300 provisional records (50 expired, 250 active), and zero false exceptions on >9,000 clean records.
2. `tests/test_02_unit_rules_normalizers.py`: Unit tests for every rule type, ID regex validator, quota percentage integer math, provisional 30-day math, name/date normalizers, masking, and HMAC hashing.
3. `tests/test_03_message_catalog_and_forbidden_words.py`: Asserts every reason code provides English text and what_to_do. Renders every page for every role and asserts zero forbidden internal technical terms (`API`, `endpoint`, `HMAC`, `hash`, `Bloom`, `JSON`, `null`, `Traceback`, `stack`, `score`, `confidence`, or raw reason/rule codes).
4. `tests/test_04_privacy.py`: Verifies zero raw APAAR numbers exist in the SQLite database or logs. Verifies the application immediately halts on startup if `APAAR_HMAC_KEY` is missing.
5. `tests/test_05_role_access.py`: Verifies cross-institution isolation (Institution A cannot access Institution B data) and verifies that director routes cannot access student-level records.
6. `tests/test_06_decision_rule.py`: Verifies that accepting an exception without an explanatory note is rejected by both the form handler and the SQLite CHECK constraint.
7. `tests/test_07_static_offline.py`: Scans all templates, CSS, and JS files to verify zero `http://` or `https://` URLs or external font/script links.
8. `tests/test_08_performance.py`: Measures end-to-end ingestion and validation of 10,000 student records. Completes in 3.657 seconds (throughput ~2,734 records/s), far under the 30-second budget.
9. `tests/test_09_accessibility.py`: Verifies skip links, unique H1 per page, label-to-input association, table header scopes, and functional form flows when JavaScript is disabled.

### 2. Evidence (Command and Raw Output)
```text
$env:APAAR_HMAC_KEY="test_super_secret_hmac_key_for_testing_2026"; python -m pytest tests -v -s
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\Vishwash\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\Vishwash\OneDrive\Desktop\New folder
configfile: pyproject.toml
plugins: anyio-4.15.1, hydra-core-1.3.7
collecting ... collected 48 items

tests/test_01_ground_truth.py::test_ground_truth_exceptions_match PASSED
tests/test_02_unit_rules_normalizers.py::test_rule_types_integrity PASSED
tests/test_02_unit_rules_normalizers.py::test_id_format_regex_rule PASSED
tests/test_02_unit_rules_normalizers.py::test_quota_percentage_math PASSED
tests/test_02_unit_rules_normalizers.py::test_provisional_expiry_date_math PASSED
tests/test_02_unit_rules_normalizers.py::test_normalizer_functions PASSED
tests/test_02_unit_rules_normalizers.py::test_parse_date_normalizer PASSED
tests/test_02_unit_rules_normalizers.py::test_mask_apaar_display PASSED
tests/test_02_unit_rules_normalizers.py::test_tokenize_apaar PASSED
tests/test_03_message_catalog_and_forbidden_words.py::test_message_catalog_entries PASSED
tests/test_03_message_catalog_and_forbidden_words.py::test_rendered_pages_contain_no_forbidden_words PASSED
tests/test_04_privacy.py::test_database_and_logs_contain_no_raw_apaar PASSED
tests/test_04_privacy.py::test_app_refuses_to_start_without_hmac_key PASSED
tests/test_05_role_access.py::test_institution_cross_access_forbidden PASSED
tests/test_05_role_access.py::test_director_cannot_view_student_data PASSED
tests/test_06_decision_rule.py::test_decision_note_rule_and_db_check PASSED
tests/test_07_static_offline.py::test_zero_external_network_references PASSED
tests/test_08_performance.py::test_ten_thousand_rows_end_to_end_performance 
================================================================================
BENCHMARK RESULT: 10,000 Records End-to-End Validation Time: 3.657 s
Throughput: 2734.2 records/second
Target Budget: < 30.000 s
================================================================================
PASSED
tests/test_09_accessibility.py::test_accessibility_smoke_check PASSED
tests/test_09_accessibility.py::test_core_flows_work_without_javascript PASSED
tests/test_t10_officer.py::test_officer_inbox_and_case_detail PASSED
tests/test_t10_officer.py::test_decision_note_rule_and_database_check PASSED
tests/test_t10_officer.py::test_decisions_history PASSED
tests/test_t11_director.py::test_director_overview_and_aggregates_only PASSED
tests/test_t11_director.py::test_director_by_state_privacy_and_filtering PASSED
tests/test_t11_director.py::test_role_access_director_barrier PASSED
tests/test_t12_t13_audit_i18n.py::test_audit_logging_pipeline PASSED
tests/test_t12_t13_audit_i18n.py::test_hindi_language_toggle_and_labels PASSED
tests/test_t12_t13_audit_i18n.py::test_print_stylesheet_exists PASSED
tests/test_t1_skeleton.py::test_database_initialization_and_schema PASSED
tests/test_t1_skeleton.py::test_base_template_syntax_and_layout PASSED
tests/test_t2_auth.py::test_password_hashing_and_verification PASSED
tests/test_t2_auth.py::test_signed_session_cookies PASSED
tests/test_t2_auth.py::test_csrf_protection PASSED
tests/test_t2_auth.py::test_auth_routes_and_demo_switch PASSED
tests/test_t3_catalog.py::test_seed_message_catalog_populates_table PASSED
tests/test_t3_catalog.py::test_get_reason_display_for_all_codes PASSED
tests/test_t3_catalog.py::test_parameterized_messages PASSED
tests/test_t3_catalog.py::test_unknown_reason_code_fallback PASSED
tests/test_t3_catalog.py::test_forbidden_words_in_catalog PASSED
tests/test_t4_t5_generator.py::test_mock_gateway_contract_and_injections PASSED
tests/test_t4_t5_generator.py::test_synthetic_dataset_generation PASSED
tests/test_t6_t7_t8_validation.py::test_rules_seeding_and_provisional_status PASSED
tests/test_t6_t7_t8_validation.py::test_template_and_structure_validation PASSED
tests/test_t6_t7_t8_validation.py::test_batch_validation_and_privacy PASSED
tests/test_t9_institution.py::test_institution_pages_and_template PASSED
tests/test_t9_institution.py::test_upload_flow_and_results PASSED
tests/test_t9_institution.py::test_cross_institution_isolation PASSED

============================= 48 passed in 12.91s =============================
```

# Review Manifest

This document outlines every critical file in the AICTE Student Admission Verification Portal prototype, grouped by architectural subsystem, explaining why each file should be read and listing its primary functions.

---

## 1. Validation and Quota
* **`app/validator.py`**: Core admission validation engine executing set-based structural checks, format validation, provisional grace period checks, sovereign gateway queries, admission-order total capacity checks, and category quota checks.
  * *Functions:* `parse_date`, `normalize_record`, `run_batch_validation`
* **`app/rules.py`**: Regulatory rules repository seeding provisional rules (`verified = 0`) for TFW, EWS, ID format, and provisional grace period without claiming statutory backing until verified.
  * *Functions:* `seed_rules`, `get_active_rules`, `update_rule`
* **`app/ingestion.py`**: CSV template generation, strict structural row/column schema verification (rejecting invalid batches with row/column index without saving), and batch staging.
  * *Functions:* `generate_template_csv`, `check_file_structure`, `create_batch`
* **`app/worker.py`**: Background asynchronous task worker executing batch validation with progress tracking.
  * *Functions:* `enqueue_validation`

---

## 2. Privacy and Hashing
* **`app/crypto_apaar.py`**: Cryptographic vault enforcing HMAC-SHA256 pseudonymization using mandatory environment key and last-4 masking for zero plain-text APAAR persistence.
  * *Functions:* `get_hmac_key`, `tokenize_apaar`, `mask_apaar_display`
* **`app/config.py`**: Central system configuration enforcing mandatory `APAAR_HMAC_KEY` on startup and refusing to run if missing.
* **`app/schema.sql`**: SQLite DDL defining 12 tables, indexes, and strict CHECK constraints (including mandatory officer decision notes on acceptance).
* **`app/database.py`**: Database connection manager enabling WAL mode and foreign key enforcement on every connection.
  * *Functions:* `get_db_connection`, `init_db`

---

## 3. Generator and Ground Truth
* **`app/synthetic.py`**: Deterministic synthetic generator (seed: 42) producing 10,000 student records across 40 institutions and 120 programs with exact seeded boundary cases and ground_truth.json for tests.
  * *Functions:* `generate_synthetic_dataset`
* **`app/synthetic_db.py`**: Database seeder populating 40 synthetic technical institutions and 120 academic programs with calibrated intake numbers.
  * *Functions:* `seed_institutions_and_programs`
* **`app/gateway.py`**: Mock sovereign APAAR gateway providing deterministic identity lookups and injectable network failures labeled mock.
  * *Functions:* `register_mock_identity`, `inject_failure`, `reset_mock_gateway`, `lookup`

---

## 4. Message Catalog & Localization
* **`app/catalog.py`**: User-facing message catalog mapping machine reason codes to plain English explanations and actionable guidance without exposing technical codes.
  * *Functions:* `seed_message_catalog`, `get_reason_display`
* **`app/i18n.py`**: Bilingual dictionary and Jinja translation filter providing English and Hindi UI labels.
  * *Functions:* `translate`

---

## 5. Routes and Role Checks
* **`app/auth.py`**: PBKDF2 password hashing, signed-cookie sessions, CSRF token validation, and role-based access control guards.
  * *Functions:* `hash_password`, `verify_password`, `create_session_cookie`, `read_session_cookie`, `generate_csrf_token`, `validate_csrf_token`, `require_authenticated_user`, `require_role`, `get_institution_scope`
* **`app/templating.py`**: Centralized Starlette/Jinja2 template response rendering wrapper with localization filters.
  * *Functions:* `render_template`
* **`app/audit.py`**: Regulatory audit trail logger recording immutable events for batch uploads, case views, decisions, and rule modifications.
  * *Functions:* `log_audit_event`
* **`app/main.py`**: Application factory wiring lifespan handlers, static asset mounts, and API routers.
  * *Functions:* `create_app`
* **`app/routes/public_routes.py`**: Public home and help documentation routes.
  * *Functions:* `public_home`, `help_page`
* **`app/routes/auth_routes.py`**: Authentication routes for sign-in, sign-out, and the isolated demo account switchboard.
  * *Functions:* `sign_in_page`, `handle_sign_in`, `handle_sign_out`, `demo_portal_page`, `switch_demo_role`
* **`app/routes/institution_routes.py`**: Institution portal handling program lists, uploads, non-JS checking, results, exception downloads, student editing, and batch history.
  * *Functions:* `institution_home`, `view_programs`, `download_template`, `upload_form`, `handle_upload`, `checking_page`, `get_batch_progress`, `results_page`, `download_exceptions`, `edit_student_form`, `save_edited_student`, `submission_history`
* **`app/routes/officer_routes.py`**: Scrutiny officer portal featuring categorized exception inboxes, side-by-side dual-enrollment comparison, mandatory note decisions, and decision history.
  * *Functions:* `officer_inbox`, `case_detail`, `record_case_decision`, `decisions_history`
* **`app/routes/director_routes.py`**: Executive oversight portal presenting aggregate-only metrics and state summaries with zero student personal data exposure.
  * *Functions:* `director_overview`, `director_by_state`

---

## 6. Templates and CSS
* **`app/static/css/style.css`**: Clean, accessible government-style stylesheet adhering to Indian portal guidelines with high-contrast text sizing, focus rings, and print media rules.
* **`app/static/js/app.js`**: Lightweight vanilla JavaScript implementing accessibility font-size toggles and non-intrusive polling.
* **`app/templates/base.html`**: 6-tier base layout featuring skip links, top strip, prototype disclaimer notice, text wordmark, navigation, breadcrumbs, and footer.
* **`app/templates/home.html`**: Public landing page introducing the portal.
* **`app/templates/sign_in.html`**: Accessible login form with CSRF protection.
* **`app/templates/demo.html`**: Dedicated demo account switchboard isolated from public home.
* **`app/templates/help.html`**: Transparent guide detailing prototype limits, provisional rules, and data privacy safeguards.
* **`app/templates/institution/home.html`**: Institution summary dashboard.
* **`app/templates/institution/programs.html`**: Approved program listings and intake numbers.
* **`app/templates/institution/upload.html`**: Admissions CSV upload interface.
* **`app/templates/institution/checking.html`**: Validation progress screen with manual refresh link for no-JS environments.
* **`app/templates/institution/results.html`**: Batch verification totals and plain-language exceptions table.
* **`app/templates/institution/edit_record.html`**: Record correction interface.
* **`app/templates/institution/history.html`**: Versioned batch upload history.
* **`app/templates/officer/inbox.html`**: Exception inbox filtered by reason categories.
* **`app/templates/officer/case_detail.html`**: Case determination view featuring dual-institution side-by-side comparison and mandatory decision note form.
* **`app/templates/officer/decisions.html`**: Historical determinations ledger.
* **`app/templates/director/overview.html`**: Executive dashboard of aggregate admissions and exception totals.
* **`app/templates/director/by_state.html`**: State-level aggregate compliance breakdown.

---

## 7. Verification Tests
* **`tests/test_01_ground_truth.py`**: Compares actual validation output against 100% of seeded ground-truth cases.
  * *Functions:* `test_ground_truth_exceptions_match`
* **`tests/test_02_unit_rules_normalizers.py`**: Unit tests for all rules, normalizers, and crypto functions.
  * *Functions:* `test_rule_types_integrity`, `test_id_format_regex_rule`, `test_quota_percentage_math`, `test_provisional_expiry_date_math`, `test_normalizer_functions`, `test_parse_date_normalizer`, `test_mask_apaar_display`, `test_tokenize_apaar`
* **`tests/test_03_message_catalog_and_forbidden_words.py`**: Asserts complete message catalog coverage and verifies zero internal/technical jargon in rendered HTML.
  * *Functions:* `test_message_catalog_entries`, `test_rendered_pages_contain_no_forbidden_words`
* **`tests/test_04_privacy.py`**: Verifies database/log absence of raw APAAR numbers and startup halt without HMAC key.
  * *Functions:* `test_database_and_logs_contain_no_raw_apaar`, `test_app_refuses_to_start_without_hmac_key`
* **`tests/test_05_role_access.py`**: Verifies cross-institution isolation and director data barrier.
  * *Functions:* `test_institution_cross_access_forbidden`, `test_director_cannot_view_student_data`
* **`tests/test_06_decision_rule.py`**: Verifies mandatory decision note enforcement in handler and database.
  * *Functions:* `test_decision_note_rule_and_db_check`
* **`tests/test_07_static_offline.py`**: Scans all assets for zero external network calls or web fonts.
  * *Functions:* `test_zero_external_network_references`
* **`tests/test_08_performance.py`**: Measures 10,000 student validation speed against the 30-second budget.
  * *Functions:* `test_ten_thousand_rows_end_to_end_performance`
* **`tests/test_09_accessibility.py`**: Validates WCAG smoke tests and JavaScript-disabled workflow execution.
  * *Functions:* `test_accessibility_smoke_check`, `test_core_flows_work_without_javascript`

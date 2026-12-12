# PS#3 Implementation Plan: AICTE Student Admission Verification Portal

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

Assumption: a team of 4 and about 48 hours. Adjust if different.

## 1. Roles

| Person | Owns |
|---|---|
| A: Backend | App skeleton, auth, database, ingestion, jobs |
| B: Rules and data | Validation service, rule engine, mock gateway, synthetic data generator, ground truth |
| C: Frontend | Templates, CSS, accessibility, message catalog pages, Hindi labels |
| D: Quality and demo | Tests, privacy checks, plain-language review, demo script, pitch |

## 2. Timeline

| Hours | Work | Exit criterion |
|---|---|---|
| 0 to 4 | Repo, environment, migrations from 05-backend-schema.md, config with HMAC key, base template with top strip, notice, header, footer. D drafts the message catalog | App boots; empty pages render with the layout |
| 4 to 12 | A: auth and roles, programs, CSV upload and structure check. B: synthetic generator and mock gateway. C: institution pages (home, upload, checking) | Upload a generated file and see a structure result |
| 12 to 22 | B: per-record validation, duplicates, quota evaluation, provisional handling. A: background worker and progress. C: results and edit pages | Results page shows seeded exceptions with plain reasons |
| 22 to 30 | A: cases and officer decisions with the note rule. C: officer inbox and case detail, director overview. D: ground-truth and privacy tests | Officer can clear an exception; director sees aggregates only |
| 30 to 38 | Hardening: gateway failures, resubmission versions, audit log, role-access tests, 10,000-row timing, text-size and keyboard pass | All tests pass; timing recorded |
| 38 to 44 | Plain-language review of every screen; remove any system term; Hindi labels; print stylesheet | Message-catalog test and text-check pass |
| 44 to 48 | Freeze. Rehearse 3 times. Record a backup video. Prepare answers about privacy and mock data | Demo runs offline from a clean start |

## 3. Cut lines (drop in this order if behind)

1. Hindi labels and the optional public status check.
2. Exportable exceptions file and print stylesheet.
3. Provisional queue expiry handling (keep provisional status).
4. Director by-program-type view (keep by-state).

**Never cut:** structure check, mock gateway, duplicate detection, quota evaluation, officer decision with note, message catalog, privacy rules.

## 4. Tests required

- Ground-truth tests: every seeded case appears with the expected reason; clean records produce none (states the rules work as specified, not accuracy).
- Unit tests per rule type and normalizer.
- Message-catalog test: every reason code has English text and a "what to do"; forbidden words never appear on any rendered page (API, endpoint, hash, HMAC, Bloom, JSON, null, trace, score, rule code).
- Privacy tests: no column holds a full APAAR number; masked display only; director queries return no student rows.
- Role tests: institution A cannot open institution B's pages.
- Performance test: 10,000 rows, report the time honestly.
- Accessibility check: keyboard-only run of sign in, upload, results and a decision; text-size controls; pages usable without JavaScript.

## 5. Demo script (3 minutes)

- **0:00 to 0:30:** the problem in one sentence: aggregate totals and late checks. State that data is synthetic and the APAAR service is a mock.
- **0:30 to 1:30 (institution):** upload the 10,000-row file, show the checking page and then the Results: totals and a short exceptions list, each with a plain reason and what to do. Correct one record and submit again.
- **1:30 to 2:20 (officer):** open a cross-college duplicate, see both institutions, record a decision. Try to accept without a note and show the message.
- **2:20 to 3:00 (director):** state-wise overview with counts only. Close with: flags go to officers, officers decide; student-level data stays hidden from directors.

Say the limits out loud: mock gateway, provisional quota rules, synthetic data.

## 6. Risk register

| Risk | Likelihood | Mitigation |
|---|---|---|
| Quota percentages are wrong | Medium (unverified) | Rules table, PROVISIONAL label, verify before demo |
| Reviewers think the gateway is real | Medium | Say "mock" in the pitch and the demo page; no real names or logos |
| System terms leak into pages | High | Message catalog, forbidden-word test, plain-language review |
| 10,000-row validation too slow | Medium | Set-based SQL, measure at hour 12, trim checks if needed |
| Privacy questions about Aadhaar-linked data | High | No raw IDs stored, HMAC with external key, masked display, synthetic data |
| Looks too plain | Medium | That is the brief; polish through spacing, clear headings and tight copy |

## 7. Definition of done

- Clean start (migrate, seed, run) reaches the demo state offline.
- No page shows a hash, ID from the database, JSON, trace, endpoint name or score.
- Every exception shows a plain reason and what to do.
- Three roles see only what they should; directors never see student rows.
- Ground-truth, privacy, role, message and performance tests pass.
- Limits (mock gateway, provisional rules, synthetic data) are stated in the pitch.

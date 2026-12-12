# PS#3 PRD: AICTE Student Admission Verification Portal (APAAR-based)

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

## 0. Honest assessment

Idea rating: **6.5/10**. The analysis file scored it 7.7. It is a solid, clearly bounded problem, but most of it is data validation with rules, so it demos less dramatically than document forensics.

| # | Weak point | Design response |
|---|---|---|
| 1 | Mostly CRUD plus rules; the wow factor is low | Lead the demo with the exceptions inbox: 10,000 records in, 14 reasons to act out. Make the result page clear and fast |
| 2 | Bloom filters in the source plan are premature at 10,000 records | Use a database index on the keyed hash. Mention Bloom filters only as a scaling option |
| 3 | The source says SHA-256 hashes of APAAR numbers; plain SHA-256 of a short ID space can be brute-forced | Use HMAC with a secret key that is not in the database |
| 4 | Quota figures (TFW 5%, EWS 10%) are unverified | Rules table with PROVISIONAL status and a source field. Verify before any demo claim |
| 5 | "Hard-stop reject the whole batch" is unrealistic for admissions season | Accept the batch, flag exceptions, hard-stop only on a broken file format |
| 6 | Signed QR verifiable credentials are scope creep | Won't have. Optional plain "check admission status" page later |
| 7 | Synthetic ground truth makes any "accuracy" number meaningless | Report exact-match tests against the seeded violations as tests, not as accuracy |
| 8 | A government-looking site can be mistaken for an official one | Visible prototype notice; text wordmark only; no official emblem |

## 1. Problem

Non-PGDM technical colleges report admissions to AICTE as aggregate totals. With no student-level identity, institutions can admit beyond approved intake, fill fee-waiver (TFW), EWS or other quota seats with ineligible students, or admit the same student at two colleges. Verification happens months after admissions close.

## 2. Users

| Persona | Goal | Pain today |
|---|---|---|
| Institution admissions officer | Submit admissions once, correctly | Annual Excel sheets; late, unclear rejections |
| AICTE officer | Review only the cases that need attention | No student-level data; discovers problems after the fact |
| AICTE director | See compliance by state and program | No aggregate view during the admission window |
| Student or employer (optional) | Check that an admission is on record | No simple way to check |

## 3. Goals and non-goals

**Goals**
- G1: An institution can upload a student-level admissions file and get a clear result in under 30 seconds for 10,000 rows (target; measure).
- G2: Every exception names the record, the reason in plain language, and the rule reference.
- G3: An officer can clear the exceptions inbox without leaving the portal.
- G4: A director sees aggregate compliance with no student personal data.

**Non-goals**
- Real APAAR, DigiLocker or NAD integration. Real Aadhaar handling. Payments. Mobile app. Signed QR credentials. Model training.

## 4. Scope (MoSCoW)

| Priority | Items |
|---|---|
| Must | Login for 3 roles; program setup with approved intake and quota caps; CSV upload; per-record validation (format, mock APAAR lookup, duplicates, quota); results page with exceptions; fix-and-resubmit; officer exceptions inbox with decision and note; director dashboard; audit log; synthetic data generator; plain-language messages |
| Should | Provisional queue with 30-day expiry for students without an APAAR ID; downloadable exceptions CSV; Hindi and English labels; text-size controls |
| Could | Public admission status check; email-style notifications (shown in the portal only) |
| Won't | Real integrations; signed credentials; Bloom filters; model training |

## 5. Functional requirements

- FR-1: Institution admin signs in and sees only its own institution.
- FR-2: Institution defines programs for the academic year: name, approved intake, and quota caps (from rules).
- FR-3: Institution uploads a CSV of admitted students with a downloadable template. A broken file is rejected with the exact row and column of the first problems.
- FR-4: For each record the system checks: required fields, APAAR format (configurable), mock gateway lookup (exists, name matches loosely), duplicate across institutions, and quota counts per program.
- FR-5: Quota is evaluated in admission-date order. Records beyond the approved intake or a quota cap become "Over limit" exceptions. Other records stay valid.
- FR-6: Students with no APAAR ID go to a provisional queue with an expiry date 30 days out (configurable). Expired entries become exceptions.
- FR-7: The results page shows counts by outcome, the exceptions table, and a downloadable exceptions file.
- FR-8: Institution can correct records and resubmit; earlier versions are kept.
- FR-9: AICTE officer sees an inbox of exceptions, opens a case, sees both institutions for a cross-college duplicate, and records a decision with a note: accept, ask institution to act, or escalate.
- FR-10: Overriding an exception to accepted requires a note.
- FR-11: Director sees aggregate compliance by state, region and program type, with no student-level personal data.
- FR-12: Every upload, decision and rule change is written to an audit log.
- FR-13: APAAR numbers appear only masked (last 4) in the UI.

## 6. Non-functional requirements

- Performance: validate 10,000 rows in under 30 s on a laptop CPU (target).
- Privacy: no raw APAAR storage; masked display; data minimization; synthetic data only.
- Offline: runs with no internet.
- Accessibility: WCAG 2.1 AA target; keyboard operable; works without JavaScript for core flows.
- Plain language: no system terms visible to users.
- Reliability: a failed row never fails the whole batch.

## 7. Success metrics

| Metric | Target | Measured by |
|---|---|---|
| Seeded violations found | All seeded cases appear as exceptions with correct reason (test, not accuracy) | Automated test against ground truth |
| False exceptions on clean records | 0 on the seeded clean set | Automated test |
| 10,000-row validation time | 30 s or less | Timed run |
| Messages free of system terms | 100% | Automated text check |

## 8. Assumptions and open questions

- Assumed: 2 days of build time and a team of 4. Adjust if different.
- Open: APAAR ID format and validation rules (assumed 12 characters, configurable).
- Open: exact TFW, EWS and other quota percentages and how they apply per program. Verify against the real APH.
- Open: DPDP Act obligations for minors' data. Not legal advice; check before any real deployment.
- Open: whether the AICTE name and styling may be used. Prototype uses a text wordmark and a clear prototype notice.

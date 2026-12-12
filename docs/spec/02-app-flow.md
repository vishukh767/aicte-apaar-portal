# PS#3 App Flow: AICTE Student Admission Verification Portal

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

## 1. Roles and entry points

| Role | Signs in to | Can do |
|---|---|---|
| Institution admissions officer | My institution | Set up programs, upload admissions, fix exceptions, resubmit |
| AICTE officer | Exceptions inbox | Review exceptions, decide with a note |
| AICTE director | Overview | View aggregate compliance (no student-level data) |
| Public (optional) | Check admission status | Enter a reference and see if an admission is on record |

## 2. Site map

```
Home (public notice, sign in)
Institution:  My institution > Programs > Upload admissions > Results > Exceptions > History
AICTE officer: Exceptions inbox > Case detail > Decisions history
Director:      Overview > By state > By program type
Help:          Upload guide, template download, plain-language glossary
```

## 3. Primary flow: institution

1. Sign in. Land on "My institution" showing academic year, programs, and last upload status.
2. Programs: confirm each program's approved intake and quota limits (pre-filled from the synthetic setup; editable only for demo).
3. Upload admissions: download the template, choose a CSV, press "Check file".
4. If the file structure is wrong, show the first problems with row and column and stop. Nothing is saved.
5. If the structure is fine, show a "Checking records" page with elapsed time. The page updates when finished.
6. Results page: totals (accepted, needs action, provisional), then the exceptions table (student, program, reason in plain language, what to do).
7. Institution corrects records (edit in place or upload a corrected file) and presses "Submit again". A new version is created; earlier versions stay in History.
8. When no open exceptions remain, status becomes "Complete for this year".

## 4. Primary flow: AICTE officer

1. Sign in. The inbox lists open exceptions grouped by type (cross-college duplicate, over limit, provisional expired, other), oldest first.
2. Open a case: record details with masked APAAR, the reason, the rule reference in plain words, and for duplicates both institutions and admission dates.
3. Decide: accept, ask institution to act, or escalate. A note is required to accept an exception.
4. The decision is shown to the institution on its Results page. The case leaves the inbox.

## 5. Director flow

Overview shows counts only: institutions submitted, records checked, exceptions open, and share cleared, by state and program type. Clicking a state shows institutions with counts. No student rows.

## 6. State machines

**Upload (batch):** uploaded, file_checked (or file_rejected), validating, validated, complete. A resubmission creates a new batch version.

**Student record:** valid, provisional, exception_duplicate, exception_over_limit, exception_invalid, exception_expired, cleared_by_officer, withdrawn_by_institution.

**Exception case:** open, institution_action_requested, accepted, escalated, closed.

## 7. Edge flows

- Row with a missing required field: exception "Information missing" with the column name. Other rows continue.
- Same student appears twice in one file: second row flagged as duplicate within the file.
- Same student at two colleges: both records flagged "Possible duplicate admission"; officer sees both institutions.
- No APAAR ID: row goes to provisional with an expiry date; reminder text on the Results page.
- Over intake: records after the limit (by admission date) are "Over limit"; earlier records stay valid.
- Mock gateway unavailable: records are marked "Could not be checked, try again", not rejected.
- Session expiry: return to sign-in with a plain message; unsaved edits are kept in the page.
- Any error: plain sentence plus a reference number the user can quote. No technical text.

# PS#3 UI/UX Design Brief: AICTE Student Admission Verification Portal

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

## 1. Look and feel

A plain, calm Indian government portal. Pages feel like a well-run public service website: lots of white space, clear headings, ordinary tables, one primary button per page. No dashboards styled like software products, no charts that need explaining, no animations, no dark mode, no emojis, no gradients, no shadows, no icons that carry meaning without text.

## 2. Hard rule: show no backend stuff

Never show on any screen, in any message, or in page source comments visible to users:
- Hashes, tokens, IDs from the database, UUIDs, raw JSON, file paths, stack traces.
- Words: API, endpoint, gateway, HMAC, hash, Bloom, query, schema, null, exception (as a code term), engine, pipeline, score, confidence, rule code.
- Percent-confidence, risk scores, or probabilities. Use plain statuses.
- Full APAAR numbers. Show the last 4 characters only (for example "xxxx xxxx 4821").

Every reason shown is one plain sentence from a message catalog, followed by "What to do". Errors show a short reference number the user can quote.

## 3. Message catalog (examples; extend it)

| Internal outcome | Text the user sees | What to do |
|---|---|---|
| over_limit | This admission is beyond the approved intake for this program. | Confirm the admission date or remove the record. |
| duplicate_other_college | This student appears to be admitted at another institution as well. | Check the student's details and reply to the officer. |
| id_invalid | The APAAR ID is not in the expected format. | Correct the ID and submit again. |
| id_not_found | We could not find this APAAR ID on record. | Check the ID with the student. |
| provisional | No APAAR ID yet. This record is kept for 30 days. | Add the APAAR ID before the date shown. |
| provisional_expired | The waiting period for the APAAR ID has ended. | Add the ID or withdraw the admission. |
| info_missing | A required detail is missing: [column name in plain words]. | Fill in the detail. |
| could_not_check | We could not check this record right now. | Try again in a few minutes. |
| file_problem | The file could not be read. Row [n], column [name]: [plain reason]. | Fix the file and upload again. |

## 4. Layout

Fixed, simple structure on every page:
1. **Top strip:** "Skip to main content", text size (A-, A, A+), language (English | हिन्दी), sign out. Light grey.
2. **Prototype notice:** one line, always visible: "Prototype for demonstration. Not an official AICTE website. All data is synthetic."
3. **Header:** text wordmark "Student Admission Verification Portal" and the signed-in institution or role. No official emblem or logo.
4. **Navigation:** a single horizontal list of 3 to 5 links per role.
5. **Breadcrumb**, then the **page title** (one H1), then content, max width about 1100 px, single column for most pages.
6. **Footer:** help, accessibility statement, "Last updated" date, prototype notice.

## 5. Visual language

- White background, near-black text, navy for header and links (suggested #1F3A68), one restrained saffron accent (#C4670A) for the primary button focus and active nav only.
- Status colors muted and always paired with a word: Cleared (green text), Needs action (amber text), Waiting (grey text). Never color alone.
- System font stack (Segoe UI, Noto Sans, Arial); Noto Sans Devanagari for Hindi. Body 16 px minimum, 1.6 line height. Headings in the same family, bold, no decorative type.
- Tables: simple borders, zebra off, header row bold, 14 to 16 px, row height generous.
- Buttons: rectangular, 2 px radius, text only, one primary per page.
- Focus ring 3 px visible on every control.

## 6. Pages

| Page | Contents |
|---|---|
| Home | Short purpose paragraph, "Sign in" button, how it works in 3 plain steps, help link |
| Institution home | Year, program list with approved intake and admitted so far, status line "Complete / Needs action / Not started", primary button "Upload admissions" |
| Upload | Template download link, one file chooser, one button "Check file", plain instructions, size and row limits |
| Checking | "Checking your records. This usually takes under a minute." Elapsed time. Page refreshes itself; works without JavaScript via refresh link |
| Results | Four plain totals (Accepted, Needs action, Waiting for APAAR ID, Total), table of items needing action with reason and what to do, buttons "Download list" and "Submit again" |
| Edit record | Short form with the fields; inline message under any field with a problem |
| History | Table of earlier submissions with date, version, outcome |
| Officer inbox | Tabs by type with counts, table: case, institution, reason, date opened |
| Case detail | Record summary (masked ID), plain reason, rule in plain words, for duplicates two side-by-side summaries of the institutions, decision radio buttons, note box, button "Save decision" |
| Director overview | Four counts at the top, then a plain table by state: institutions submitted, records checked, items needing action, share cleared. Optional simple bar made of table cells |
| Help | Template guide, glossary of plain terms, contact placeholder |

## 7. Forms and validation

- Labels above fields, always visible; hints under labels; no placeholder-only labels.
- Errors: a summary at the top ("There are 2 problems") with links to each field, and a message next to each field. Plain sentences; no codes.
- Destructive or overriding actions need a confirmation page, not a popup.
- Accept-an-exception requires a note; the message says "Add a note to explain why this is accepted."

## 8. States

- Loading: a plain sentence and elapsed time; no spinners alone.
- Empty: say what is empty and what to do ("No items need action. You can mark this year complete.").
- Error: what happened, what to do, reference number.
- Long-running: allow the user to leave the page and return; status stays on the institution home.

## 9. Accessibility and language

- Target WCAG 2.1 AA; the Indian government guidelines (GIGW 3.0) as a reference to check, not a claim of compliance.
- Full keyboard use, logical tab order, skip link, landmarks, table headers with scope, language attribute set per page.
- Works without JavaScript for sign in, upload, results and decisions.
- Hindi labels for navigation and headings (Could); reason messages in English first.
- Print stylesheet for the results page.
- Responsive to tablet width; phone is not a goal.

## 10. Demo notes

- Keep the notice visible in screenshots.
- A "Reset demo data" control is available only on a separate, clearly labeled demo page, not in the main navigation.
- Sign in with three demo accounts shown on that demo page (institution, officer, director), not on the home page.

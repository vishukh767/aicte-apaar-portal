# Open Questions and Unverified Assumptions

This document records all unverified assumptions, regulatory gaps, and open questions identified in the specifications and implementation for the AICTE Student Admission Verification Portal prototype (PS#3, APAAR-based).

---

## 1. Statutory & Regulatory Approvals (APH)
* **Quota Percentages (Provisional):** 
  - Tuition Fee Waiver (TFW) is assumed at 5% supernumerary over approved intake.
  - Economically Weaker Sections (EWS) is assumed at 10% supernumerary over approved intake.
  - Other state/central categories (e.g., PMSSS, Kashmiri Migrants, NRI/OCI, Lateral Entry) follow regional reservation rosters which are not standardized nationwide in the prompt.
  - *Mitigation:* All quota rules in the `rules` table are marked `verified = 0` (PROVISIONAL) and cite no official statutory chapter until verified against the official AICTE Approval Process Handbook (APH 2024–25 / 2025–26).
* **Admission Priority Order:**
  - The specification dictates evaluating quotas in admission-date order (`admission_date ASC, id ASC`). When two candidates possess identical admission timestamps, tie-breaking criteria (e.g. merit rank) are not currently mandated in the specification.

## 2. APAAR Identifier Standards
* **Format & Checksum:**
  - APAAR (Automated Permanent Academic Account Registry / One Nation One Student ID) is assumed to follow a 12-digit numeric identifier scheme (e.g., `^\d{12}$`).
  - Formal check-digit algorithms (e.g., Verhoeff or Luhn) are unconfirmed for APAAR public issuance specifications.
  - *Mitigation:* The `id_format` rule in `rules` is marked `verified = 0` (PROVISIONAL) with a configurable pattern parameter.
* **Privacy & Cryptographic Vault:**
  - Raw 12-digit APAAR numbers are never persisted, logged, or displayed.
  - Stored format is strictly HMAC-SHA256 (`apaar_hmac`) with secret key `APAAR_HMAC_KEY` sourced from the operating environment, plus the unmasked last 4 characters (`apaar_last4`, e.g. "xxxx xxxx 1234").
  - The secret key must never reside inside the codebase or database.

## 3. Digital Personal Data Protection (DPDP) Act 2023
* **Minors' Data & Verifiable Parental Consent:**
  - Many first-year diploma and undergraduate engineering students are minors (under 18 years old). The DPDP Act 2023 mandates verifiable parental/guardian consent before processing minors' personal identifiers.
  - *Mitigation:* The prototype operates strictly on 100% synthetic student records. In production, an authorized DigiLocker / consent-artefact token must be mandated.

## 4. Institutional Branding & Public Representation
* **Prototype Disclaimer:**
  - To prevent public or institutional confusion with the official AICTE web portal, the application uses a plain text wordmark ("Student Admission Verification Portal") without the official AICTE emblem or national insignia, and displays an unmissable top prototype notice: *"Prototype for demonstration. Not an official AICTE website. All data is synthetic."*

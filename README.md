# AICTE Student Admission Verification Portal (PS#3)

Offline-capable APAAR verification, quota compliance (TFW/EWS), and multi-tenant regulatory scrutiny prototype built with Python, Starlette/FastAPI, Jinja2, and SQLite WAL mode.

- **Privacy by Design:** Fail-closed `HMAC-SHA256` APAAR tokenization (`APAAR_HMAC_KEY`) + last-4 masking (DPDP Act 2023 aligned).
- **Role Isolation:** Institution Admissions Officer, Regulatory Scrutiny Officer (dual-college comparison & DB `CHECK`-enforced notes), and Executive Director (aggregates only).
- **Accessibility & Localization:** Bilingual English/Hindi UI (`?lang=hi`), WCAG 2.1 AA styling, and zero-JS form workflows.

## Quickstart
```bash
pip install -r requirements.txt
# Set a local HMAC key in your environment before launching:
export APAAR_HMAC_KEY="dev-local-hmac-key-change-me"
uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
pytest tests/ -v
```

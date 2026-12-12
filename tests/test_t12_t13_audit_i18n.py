import os
import pytest
from fastapi.testclient import TestClient

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.main import app
from app.database import init_db, get_db_connection
from app.auth import create_session_cookie, generate_csrf_token
from app.config import SESSION_COOKIE_NAME
from app.synthetic import generate_synthetic_dataset
from app.audit import log_audit_event


@pytest.fixture(scope="module", autouse=True)
def setup_audit_i18n_test():
    init_db()
    generate_synthetic_dataset(seed=42)


def test_audit_logging_pipeline():
    conn = get_db_connection()
    try:
        init_count = conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]

        # Log direct events
        log_audit_event("user_officer_demo", "view_case", "case", "case_test_1")
        log_audit_event("user_officer_demo", "record_decision", "case", "case_test_1", "Decision: accept")

        new_count = conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]
        assert new_count == init_count + 2

        latest = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        assert latest["action"] == "record_decision"
        assert latest["entity"] == "case"
        assert "Decision: accept" in latest["detail"]
    finally:
        conn.close()


def test_hindi_language_toggle_and_labels():
    client = TestClient(app)

    # 1. English default
    res_en = client.get("/?lang=en")
    assert res_en.status_code == 200
    assert "Student Admission Verification Portal" in res_en.text
    assert "Skip to main content" in res_en.text

    # 2. Hindi toggle
    res_hi = client.get("/?lang=hi")
    assert res_hi.status_code == 200
    assert "छात्र प्रवेश सत्यापन पोर्टल" in res_hi.text
    assert "मुख्य पृष्ठ" in res_hi.text
    assert "प्रदर्शन हेतु प्रोटोटाइप" in res_hi.text


def test_print_stylesheet_exists():
    css_path = os.path.join("app", "static", "css", "style.css")
    with open(css_path, "r", encoding="utf-8") as f:
        css = f.read()
    assert "@media print" in css
    assert "display: none !important" in css

import os
import sqlite3
import pytest
from fastapi.testclient import TestClient

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.main import app
from app.database import get_db_connection
from app.auth import create_session_cookie, generate_csrf_token
from app.config import SESSION_COOKIE_NAME


def test_decision_note_rule_and_db_check():
    client = TestClient(app)
    off_cookie = create_session_cookie({
        "user_id": "user_officer_demo",
        "role": "officer",
        "institution_id": None,
        "email": "officer@demo.aicte.gov.in",
        "name": "Priya Sharma"
    })
    client.cookies.set(SESSION_COOKIE_NAME, off_cookie)

    conn = get_db_connection()
    try:
        case = conn.execute("SELECT id FROM cases LIMIT 1").fetchone()
        if not case:
            # Create a test case if none exists
            conn.execute("INSERT OR IGNORE INTO institutions (id, aicte_code, name, state, region) VALUES ('inst_test', 'TEST-01', 'Test Inst', 'Delhi', 'North')")
            conn.execute("INSERT OR IGNORE INTO programs (id, institution_id, academic_year, name, approved_intake) VALUES ('prog_test', 'inst_test', '2026-2027', 'CSE', 60)")
            conn.execute("INSERT OR IGNORE INTO batches (id, institution_id, academic_year, version, filename, storage_path, state) VALUES ('b_test', 'inst_test', '2026-2027', 1, 'test.csv', 'dummy', 'validated')")
            conn.execute("INSERT OR IGNORE INTO students (id, batch_id, institution_id, program_id, row_number, full_name, admission_date, status, reason_code) VALUES ('s_test', 'b_test', 'inst_test', 'prog_test', 1, 'Test Student', '2026-08-01', 'exception_duplicate', 'duplicate_other_college')")
            conn.execute("INSERT OR IGNORE INTO cases (id, student_id, case_type, state, reference_no) VALUES ('case_test_01', 's_test', 'duplicate_other_college', 'open', 'REF-TEST-01')")
            conn.commit()
            case_id = "case_test_01"
        else:
            case_id = case["id"]
    finally:
        conn.close()

    # 1. Form handler error check
    csrf_sid = "test_decision_sid"
    client.cookies.set("csrf_sid", csrf_sid)
    csrf_tok = generate_csrf_token(csrf_sid)

    res = client.post(
        f"/officer/case/{case_id}/decide",
        data={"decision": "accept", "note": "   ", "csrf_token": csrf_tok}
    )
    assert res.status_code == 400
    assert "Add a note to explain why this is accepted." in res.text

    # 2. Database CHECK constraint rejection check
    conn = get_db_connection()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO case_decisions (case_id, officer_id, decision, note) VALUES (?, ?, 'accept', '')",
                (case_id, "user_officer_demo")
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO case_decisions (case_id, officer_id, decision, note) VALUES (?, ?, 'accept', NULL)",
                (case_id, "user_officer_demo")
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO case_decisions (case_id, officer_id, decision, note) VALUES (?, ?, 'accept', '\t\t')",
                (case_id, "user_officer_demo")
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO case_decisions (case_id, officer_id, decision, note) VALUES (?, ?, 'accept', '\n\n')",
                (case_id, "user_officer_demo")
            )
    finally:
        conn.close()

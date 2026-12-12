import os
import sqlite3
import pytest
from fastapi.testclient import TestClient

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.main import app
from app.database import init_db, get_db_connection
from app.auth import create_session_cookie, generate_csrf_token
from app.config import SESSION_COOKIE_NAME
from app.synthetic import generate_synthetic_dataset
from app.validator import run_batch_validation
from app.ingestion import create_batch
from app.synthetic import SYNTHETIC_DIR


@pytest.fixture(scope="module", autouse=True)
def setup_officer_test():
    init_db()
    generate_synthetic_dataset(seed=42)
    # Ensure there is a validated batch with cases
    apex_csv = SYNTHETIC_DIR / "apex_admissions.csv"
    with open(apex_csv, "rb") as f:
        content = f.read()
    b_id, ver, p = create_batch("inst_apex", "apex.csv", content, "user_inst_apex")
    run_batch_validation(b_id)


def get_officer_client():
    client = TestClient(app)
    session_data = {
        "user_id": "user_officer_demo",
        "role": "officer",
        "email": "officer@demo.aicte.gov.in",
        "name": "Priya Sharma (Scrutiny Officer)",
        "institution_id": None
    }
    client.cookies.set(SESSION_COOKIE_NAME, create_session_cookie(session_data))
    return client


def test_officer_inbox_and_case_detail():
    client = get_officer_client()

    # 1. Inbox loads
    res = client.get("/officer/inbox")
    assert res.status_code == 200
    assert "Scrutiny Exceptions Inbox" in res.text
    assert "Case Ref" in res.text

    # 2. Get an open case ID
    conn = get_db_connection()
    try:
        case = conn.execute("SELECT id, reference_no FROM cases WHERE state = 'open' LIMIT 1").fetchone()
        assert case is not None
        case_id = case["id"]
        ref_no = case["reference_no"]
    finally:
        conn.close()

    # 3. Case detail loads with masked ID
    res_case = client.get(f"/officer/case/{case_id}")
    assert res_case.status_code == 200
    assert ref_no in res_case.text
    assert "xxxx xxxx" in res_case.text
    assert "Record Official Decision" in res_case.text


def test_decision_note_rule_and_database_check():
    client = get_officer_client()

    conn = get_db_connection()
    try:
        case = conn.execute("SELECT id FROM cases WHERE state = 'open' LIMIT 1").fetchone()
        case_id = case["id"]
    finally:
        conn.close()

    csrf_sid = "test_officer_csrf"
    client.cookies.set("csrf_sid", csrf_sid)
    csrf_tok = generate_csrf_token(csrf_sid)

    # 1. Attempt to accept WITHOUT a note -> Must return 400 with specific plain error
    res_bad = client.post(
        f"/officer/case/{case_id}/decide",
        data={"decision": "accept", "note": "   ", "csrf_token": csrf_tok}
    )
    assert res_bad.status_code == 400
    assert "Add a note to explain why this is accepted." in res_bad.text

    # 2. Verify database CHECK constraint also rejects accept without note
    conn = get_db_connection()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO case_decisions (case_id, officer_id, decision, note) VALUES (?, ?, ?, ?)",
                (case_id, "user_officer_demo", "accept", None)
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO case_decisions (case_id, officer_id, decision, note) VALUES (?, ?, ?, ?)",
                (case_id, "user_officer_demo", "accept", "   ")
            )
    finally:
        conn.close()

    # 3. Submit accept WITH a valid note -> Succeeds
    client.cookies.delete("csrf_sid")
    client.cookies.set("csrf_sid", csrf_sid)
    csrf_tok_good = generate_csrf_token(csrf_sid)

    res_good = client.post(
        f"/officer/case/{case_id}/decide",
        data={
            "decision": "accept",
            "note": "Verified under special state counsel quota with statutory waiver certificate.",
            "csrf_token": csrf_tok_good
        },
        follow_redirects=False
    )
    assert res_good.status_code == 303
    assert res_good.headers["Location"] == "/officer/inbox"

    # Verify case state is now accepted and student is cleared
    conn = get_db_connection()
    try:
        updated_case = conn.execute("SELECT state, student_id FROM cases WHERE id = ?", (case_id,)).fetchone()
        assert updated_case["state"] == "accepted"
        stud = conn.execute("SELECT status FROM students WHERE id = ?", (updated_case["student_id"],)).fetchone()
        assert stud["status"] == "cleared_by_officer"
    finally:
        conn.close()


def test_decisions_history():
    client = get_officer_client()
    res = client.get("/officer/decisions")
    assert res.status_code == 200
    assert "Officer Decisions History" in res.text
    assert "Accepted" in res.text

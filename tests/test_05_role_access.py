import os
import pytest
from fastapi.testclient import TestClient

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.main import app
from app.database import get_db_connection
from app.auth import create_session_cookie
from app.config import SESSION_COOKIE_NAME


def test_institution_cross_access_forbidden():
    client = TestClient(app)

    # Session for Institution 02
    inst2_cookie = create_session_cookie({
        "user_id": "user_inst_02",
        "role": "institution",
        "institution_id": "inst_02",
        "email": "admissions_02@demo.aicte.gov.in",
        "name": "Admissions Officer (Inst 2)"
    })
    client.cookies.set(SESSION_COOKIE_NAME, inst2_cookie)

    # Find a batch and student belonging to Apex Institute (inst_apex)
    conn = get_db_connection()
    try:
        apex_batch = conn.execute("SELECT id FROM batches WHERE institution_id = 'inst_apex' LIMIT 1").fetchone()
        apex_student = conn.execute("SELECT id FROM students WHERE institution_id = 'inst_apex' LIMIT 1").fetchone()
    finally:
        conn.close()

    if apex_batch:
        # Inst 2 accessing Apex batch results must be 404 (scoped query)
        res = client.get(f"/institution/results/{apex_batch['id']}")
        assert res.status_code == 404

    if apex_student:
        # Inst 2 attempting to edit Apex student must be 404
        res = client.get(f"/institution/student/{apex_student['id']}/edit")
        assert res.status_code == 404


def test_director_cannot_view_student_data():
    client = TestClient(app)
    dir_cookie = create_session_cookie({
        "user_id": "user_director_demo",
        "role": "director",
        "institution_id": None,
        "email": "director@demo.aicte.gov.in",
        "name": "Dr. Rajesh Varma"
    })
    client.cookies.set(SESSION_COOKIE_NAME, dir_cookie)

    # Overview route: returns aggregate statistics only
    res_ov = client.get("/director/overview")
    assert res_ov.status_code == 200
    assert "records_checked" in res_ov.text or "Total Records Checked" in res_ov.text
    assert "stud_" not in res_ov.text
    assert "xxxx xxxx" not in res_ov.text

    # By state route: returns institution counts only
    res_st = client.get("/director/by-state")
    assert res_st.status_code == 200
    assert "Records Checked" in res_st.text
    assert "stud_" not in res_st.text
    assert "xxxx xxxx" not in res_st.text

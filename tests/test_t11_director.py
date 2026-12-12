import os
import pytest
from fastapi.testclient import TestClient

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.main import app
from app.database import init_db
from app.auth import create_session_cookie
from app.config import SESSION_COOKIE_NAME
from app.synthetic import generate_synthetic_dataset


@pytest.fixture(scope="module", autouse=True)
def setup_director_test():
    init_db()
    generate_synthetic_dataset(seed=42)


def get_director_client():
    client = TestClient(app)
    session_data = {
        "user_id": "user_director_demo",
        "role": "director",
        "email": "director@demo.aicte.gov.in",
        "name": "Dr. Rajesh Varma",
        "institution_id": None
    }
    client.cookies.set(SESSION_COOKIE_NAME, create_session_cookie(session_data))
    return client


def test_director_overview_and_aggregates_only():
    client = get_director_client()

    # 1. Overview loads aggregate metrics
    res = client.get("/director/overview")
    assert res.status_code == 200
    assert "National Admission Compliance Overview" in res.text
    assert "Institutions Submitted" in res.text
    assert "National Compliance Share" in res.text
    assert "State-Wise Compliance Summary" in res.text

    # 2. Privacy check: verify NO individual student names or IDs are leaked in HTML
    # Check that forbidden student attributes don't appear in the director page
    assert "xxxx xxxx" not in res.text
    assert "Aarav Sharma" not in res.text
    assert "DuplicateStudent" not in res.text


def test_director_by_state_privacy_and_filtering():
    client = get_director_client()

    # 1. State view loads
    res = client.get("/director/by-state?state=Delhi")
    assert res.status_code == 200
    assert "State Compliance: Delhi" in res.text
    assert "Apex Institute of Technology" in res.text
    assert "Records Checked" in res.text

    # 2. Privacy check: no student rows returned
    assert "xxxx xxxx" not in res.text
    assert "stud_" not in res.text


def test_role_access_director_barrier():
    client = TestClient(app)

    # 1. Unauthenticated redirect
    res_anon = client.get("/director/overview", follow_redirects=False)
    assert res_anon.status_code in (303, 307)

    # 2. Institution user forbidden
    inst_session = {
        "user_id": "user_inst_apex",
        "role": "institution",
        "email": "institution@demo.aicte.gov.in",
        "name": "Admissions Officer",
        "institution_id": "inst_apex"
    }
    client.cookies.set(SESSION_COOKIE_NAME, create_session_cookie(inst_session))
    res_inst = client.get("/director/overview")
    assert res_inst.status_code == 403

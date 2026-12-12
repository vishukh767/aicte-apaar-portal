import os
import pytest
from fastapi.testclient import TestClient

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.main import app
from app.auth import (
    hash_password,
    verify_password,
    create_session_cookie,
    parse_session_cookie,
    generate_csrf_token,
    validate_csrf_token,
    get_institution_scope
)
from app.database import init_db
from app.config import SESSION_COOKIE_NAME


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    init_db()


def test_password_hashing_and_verification():
    pw = "SecretPass#2026"
    h = hash_password(pw)
    assert h != pw
    assert ":" in h
    assert verify_password(pw, h) is True
    assert verify_password("WrongPass", h) is False


def test_signed_session_cookies():
    data = {"user_id": "u1", "role": "institution", "institution_id": "inst_1"}
    cookie = create_session_cookie(data)
    parsed = parse_session_cookie(cookie)
    assert parsed == data

    # Tampered cookie fails
    tampered = cookie + "tamper"
    assert parse_session_cookie(tampered) is None


def test_csrf_protection():
    sid = "session_xyz"
    token = generate_csrf_token(sid)
    assert validate_csrf_token(token, sid) is True
    assert validate_csrf_token("invalid_token", sid) is False
    assert validate_csrf_token(token, "other_session") is False


def test_auth_routes_and_demo_switch():
    client = TestClient(app)

    # 1. Public home page loads
    res = client.get("/")
    assert res.status_code == 200
    assert "Student Admission Verification Portal" in res.text

    # 2. Demo page loads
    res = client.get("/demo")
    assert res.status_code == 200
    assert "Prototype Demonstration Accounts" in res.text

    # 3. Sign in with bad credentials returns 401 with plain text message
    csrf_sid = client.cookies.get("csrf_sid") or "test_sid"
    csrf_tok = generate_csrf_token(csrf_sid)
    client.cookies.set("csrf_sid", csrf_sid)

    bad_login = client.post(
        "/auth/sign-in",
        data={"email": "wrong@demo.com", "password": "wrong", "csrf_token": csrf_tok}
    )
    assert bad_login.status_code == 401
    assert "Invalid official email address or password" in bad_login.text

    # 4. Sign in as officer
    good_login = client.post(
        "/auth/sign-in",
        data={"email": "officer@demo.aicte.gov.in", "password": "Password@123", "csrf_token": csrf_tok},
        follow_redirects=False
    )
    assert good_login.status_code == 303
    assert good_login.headers["Location"] == "/officer/inbox"
    assert SESSION_COOKIE_NAME in good_login.cookies

import os
import re
import pytest
from fastapi.testclient import TestClient

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.main import app
from app.database import init_db, get_db_connection
from app.auth import create_session_cookie
from app.config import SESSION_COOKIE_NAME
from app.catalog import seed_message_catalog, get_reason_display, CATALOG_ENTRIES
from app.synthetic import generate_synthetic_dataset, SYNTHETIC_DIR
from app.ingestion import create_batch
from app.validator import run_batch_validation

FORBIDDEN_WORDS = [
    r"\bAPI\b", r"\bendpoint\b", r"\bHMAC\b", r"\bhash\b", r"\bBloom\b",
    r"\bJSON\b", r"\bnull\b", r"\bTraceback\b", r"\bstack\b", r"\bscore\b",
    r"\bconfidence\b", r"\bRULE_\w+\b",
    r"\bover_limit\b", r"\bduplicate_other_college\b", r"\bid_invalid\b",
    r"\bid_not_found\b", r"\bprovisional_expired\b", r"\bcould_not_check\b",
    r"\bfile_problem\b"
]


@pytest.fixture(scope="module", autouse=True)
def setup_catalog_test():
    init_db()
    seed_message_catalog()
    generate_synthetic_dataset(seed=42)
    # Ingest Apex admissions
    apex_csv = SYNTHETIC_DIR / "apex_admissions.csv"
    with open(apex_csv, "rb") as f:
        content = f.read()
    b_id, ver, p = create_batch("inst_apex", "apex.csv", content, "user_inst_apex")
    run_batch_validation(b_id)


def test_message_catalog_entries():
    for entry in CATALOG_ENTRIES:
        msg, what = get_reason_display(entry["reason_code"])
        assert msg is not None and len(msg) > 0
        assert what is not None and len(what) > 0


def test_rendered_pages_contain_no_forbidden_words():
    client = TestClient(app)

    # 1. Public Pages
    public_urls = ["/", "/help", "/demo", "/auth/sign-in"]
    for url in public_urls:
        res = client.get(url)
        assert res.status_code == 200
        for pat in FORBIDDEN_WORDS:
            match = re.search(pat, res.text, re.IGNORECASE)
            assert match is None, f"Forbidden word '{pat}' found in {url}!"

    # 2. Institution Pages
    inst_cookie = create_session_cookie({
        "user_id": "user_inst_apex",
        "role": "institution",
        "institution_id": "inst_apex",
        "email": "institution@demo.aicte.gov.in",
        "name": "Admissions Officer"
    })
    client.cookies.set(SESSION_COOKIE_NAME, inst_cookie)

    conn = get_db_connection()
    try:
        b_row = conn.execute("SELECT id FROM batches WHERE institution_id = 'inst_apex' LIMIT 1").fetchone()
        s_row = conn.execute("SELECT id FROM students WHERE institution_id = 'inst_apex' LIMIT 1").fetchone()
    finally:
        conn.close()

    inst_urls = [
        "/institution/my-institution",
        "/institution/programs",
        "/institution/upload",
        "/institution/history",
        f"/institution/results/{b_row['id']}",
        f"/institution/student/{s_row['id']}/edit"
    ]
    for url in inst_urls:
        res = client.get(url)
        assert res.status_code == 200
        for pat in FORBIDDEN_WORDS:
            match = re.search(pat, res.text, re.IGNORECASE)
            assert match is None, f"Forbidden word '{pat}' found in {url}!"

    # 3. Officer Pages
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
        case_row = conn.execute("SELECT id FROM cases LIMIT 1").fetchone()
    finally:
        conn.close()

    off_urls = [
        "/officer/inbox",
        "/officer/decisions",
        f"/officer/case/{case_row['id']}"
    ]
    for url in off_urls:
        res = client.get(url)
        assert res.status_code == 200
        for pat in FORBIDDEN_WORDS:
            match = re.search(pat, res.text, re.IGNORECASE)
            assert match is None, f"Forbidden word '{pat}' found in {url}!"

    # 4. Director Pages
    dir_cookie = create_session_cookie({
        "user_id": "user_director_demo",
        "role": "director",
        "institution_id": None,
        "email": "director@demo.aicte.gov.in",
        "name": "Dr. Rajesh Varma"
    })
    client.cookies.set(SESSION_COOKIE_NAME, dir_cookie)

    dir_urls = [
        "/director/overview",
        "/director/by-state",
        "/director/by-state?state=Delhi"
    ]
    for url in dir_urls:
        res = client.get(url)
        assert res.status_code == 200
        for pat in FORBIDDEN_WORDS:
            match = re.search(pat, res.text, re.IGNORECASE)
            assert match is None, f"Forbidden word '{pat}' found in {url}!"

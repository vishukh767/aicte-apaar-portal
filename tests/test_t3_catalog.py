import os
import pytest
import re

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.database import init_db, get_db_connection
from app.catalog import seed_message_catalog, get_reason_display, CATALOG_ENTRIES

FORBIDDEN_WORDS = [
    r"\bAPI\b", r"\bendpoint\b", r"\bHMAC\b", r"\bhash\b", r"\bBloom\b",
    r"\bJSON\b", r"\bnull\b", r"\bTraceback\b", r"\bstack\b", r"\bscore\b",
    r"\bconfidence\b"
]


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()
    seed_message_catalog()


def test_seed_message_catalog_populates_table():
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT reason_code, message, what_to_do FROM message_catalog").fetchall()
        codes_in_db = {r["reason_code"] for r in rows}
        for entry in CATALOG_ENTRIES:
            assert entry["reason_code"] in codes_in_db
    finally:
        conn.close()


def test_get_reason_display_for_all_codes():
    for entry in CATALOG_ENTRIES:
        code = entry["reason_code"]
        msg, what = get_reason_display(code)
        assert msg is not None and len(msg) > 0
        assert what is not None and len(what) > 0
        # Must not return the raw code in the display text
        assert code not in msg
        assert code not in what


def test_parameterized_messages():
    msg, what = get_reason_display("info_missing", params={"col_name": "Full Name"})
    assert "Full Name" in msg
    assert "{col_name}" not in msg

    msg, what = get_reason_display("file_problem", params={"row_num": 14, "col_name": "admission_date", "reason": "invalid date format"})
    assert "14" in msg
    assert "admission_date" in msg


def test_unknown_reason_code_fallback():
    msg, what = get_reason_display("internal_unrecognized_code_123")
    assert "internal_unrecognized_code_123" not in msg
    assert "internal_unrecognized_code_123" not in what
    assert "administrative review" in msg.lower()


def test_forbidden_words_in_catalog():
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT reason_code, message, what_to_do FROM message_catalog").fetchall()
        for r in rows:
            text = f"{r['message']} {r['what_to_do']}"
            for pattern in FORBIDDEN_WORDS:
                match = re.search(pattern, text, re.IGNORECASE)
                assert match is None, f"Forbidden word '{pattern}' found in {r['reason_code']}: {text}"
    finally:
        conn.close()

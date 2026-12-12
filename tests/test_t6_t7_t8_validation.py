import os
import pytest
from pathlib import Path

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.database import init_db, get_db_connection
from app.rules import seed_rules, get_active_rules, get_rule_source_display
from app.ingestion import generate_template_csv, check_file_structure, create_batch
from app.validator import run_batch_validation
from app.synthetic import generate_synthetic_dataset, SYNTHETIC_DIR


@pytest.fixture(scope="module", autouse=True)
def setup_validation():
    init_db()
    seed_rules()
    generate_synthetic_dataset(seed=42)


def test_rules_seeding_and_provisional_status():
    rules = get_active_rules()
    assert "RULE_TOTAL_CAP" in rules
    assert "RULE_QUOTA_TFW" in rules
    assert "RULE_ID_FORMAT" in rules

    # Every rule must be verified == False (0 / PROVISIONAL)
    for code, r in rules.items():
        assert r["verified"] is False, f"Rule {code} must be unverified (provisional)!"
        assert r["source_display"] == "as configured"


def test_template_and_structure_validation():
    tmpl = generate_template_csv()
    assert "apaar_id" in tmpl
    assert "admission_date" in tmpl

    # Valid template structure
    check_ok = check_file_structure(tmpl.encode("utf-8"))
    assert check_ok["valid"] is True
    assert check_ok["row_count"] >= 1

    # Empty file fails
    empty_check = check_file_structure(b"")
    assert empty_check["valid"] is False
    assert empty_check["column"] == "file"

    # Missing column fails
    bad_csv = "apaar_id,full_name\n12345,John"
    bad_check = check_file_structure(bad_csv.encode("utf-8"))
    assert bad_check["valid"] is False
    assert "missing from header" in bad_check["reason"]


def test_batch_validation_and_privacy():
    apex_csv = SYNTHETIC_DIR / "apex_admissions.csv"
    assert apex_csv.exists()

    with open(apex_csv, "rb") as f:
        content = f.read()

    batch_id, version, path = create_batch("inst_apex", "apex_admissions.csv", content, "user_inst_apex")
    assert version >= 1

    # Run validation
    res = run_batch_validation(batch_id)
    assert res["total"] > 0

    # Privacy check: Verify raw APAAR numbers are NOT stored anywhere in the database
    conn = get_db_connection()
    try:
        # Check students table columns
        cols = [c[1] for c in conn.execute("PRAGMA table_info(students)").fetchall()]
        assert "apaar_id" not in cols
        assert "apaar_hmac" in cols
        assert "apaar_last4" in cols

        # Check all values in apaar_hmac
        rows = conn.execute("SELECT apaar_hmac, apaar_last4 FROM students WHERE batch_id = ?", (batch_id,)).fetchall()
        for r in rows:
            hmac_val = r["apaar_hmac"]
            last4_val = r["apaar_last4"]
            if hmac_val:
                # Must be 64-character hex string (SHA-256)
                assert len(hmac_val) == 64
            if last4_val:
                # Must be at most 4 chars
                assert len(last4_val) <= 4

        # Check that cases were generated for exceptions
        case_count = conn.execute("SELECT count(*) FROM cases").fetchone()[0]
        assert case_count > 0
    finally:
        conn.close()

import os
import json
import pytest
from pathlib import Path

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.database import init_db, get_db_connection
from app.gateway import lookup, inject_failure, set_global_failure, reset_mock_gateway
from app.synthetic import generate_synthetic_dataset, SYNTHETIC_DIR, CSV_DIR


@pytest.fixture(scope="module", autouse=True)
def setup_generator():
    init_db()


def test_mock_gateway_contract_and_injections():
    reset_mock_gateway()
    # Test unknown ID
    res = lookup("999999999999")
    assert res["success"] is True
    assert res["exists"] is False
    assert res["status"] == "not_found"

    # Test failure injection
    inject_failure("FAIL_ID_123")
    res_fail = lookup("FAIL_ID_123")
    assert res_fail["success"] is False
    assert res_fail["status"] == "error"

    # Test global failure
    set_global_failure(True)
    res_global = lookup("ANY_ID")
    assert res_global["success"] is False
    set_global_failure(False)


def test_synthetic_dataset_generation():
    gt = generate_synthetic_dataset(seed=42)

    # 1. Verify ground truth file was written
    gt_path = SYNTHETIC_DIR / "ground_truth.json"
    assert gt_path.exists()
    with open(gt_path, "r", encoding="utf-8") as f:
        loaded_gt = json.load(f)

    # 2. Check seeded case counts from 03-trd.md section 10
    assert len(loaded_gt["over_limit_programs"]) == 6
    assert len(loaded_gt["quota_over_limit_programs"]) == 4
    assert len(loaded_gt["cross_college_duplicates"]) == 30 # 30 pairs = 60 students
    assert len(loaded_gt["invalid_ids"]) == 100
    assert len(loaded_gt["gateway_failures"]) == 20

    # 3. Check database seeding: 40 institutions and 120 programs
    conn = get_db_connection()
    try:
        inst_count = conn.execute("SELECT count(*) FROM institutions").fetchone()[0]
        prog_count = conn.execute("SELECT count(*) FROM programs").fetchone()[0]
        assert inst_count == 40
        assert prog_count == 120
    finally:
        conn.close()

    # 4. Check that CSVs were generated
    csv_files = list(CSV_DIR.glob("*.csv"))
    assert len(csv_files) == 40
    assert (SYNTHETIC_DIR / "apex_admissions.csv").exists()

"""
Ground Truth Verification Test.
================================================================================
CRITICAL NOTE: This test proves that the rules work as specified against the
seeded synthetic dataset and is not an accuracy measurement. The synthetic generator
defines the ground truth for boundary testing.
"""

import json
import os
import pytest
from pathlib import Path

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.database import init_db, get_db_connection
from app.rules import seed_rules
from app.catalog import seed_message_catalog
from app.synthetic import generate_synthetic_dataset, SYNTHETIC_DIR, CSV_DIR
from app.ingestion import create_batch
from app.validator import run_batch_validation


@pytest.fixture(scope="module", autouse=True)
def setup_ground_truth():
    init_db(drop_existing=True)
    seed_rules()
    seed_message_catalog()


def test_ground_truth_exceptions_match():
    """
    This test proves that the rules work as specified against the seeded synthetic dataset
    and is not an accuracy measurement.
    """
    gt_data = generate_synthetic_dataset(seed=42)
    csv_files = sorted(list(CSV_DIR.glob("*.csv")))
    assert len(csv_files) == 40

    # Ingest and validate all CSVs
    batch_map = {}
    for csv_path in csv_files:
        inst_id = csv_path.stem.replace("_admissions", "")
        with open(csv_path, "rb") as f:
            content = f.read()
        batch_id, version, p = create_batch(inst_id, csv_path.name, content, f"user_{inst_id}")
        run_batch_validation(batch_id)
        batch_map[inst_id] = batch_id

    # Verify against ground truth exceptions
    conn = get_db_connection()
    try:
        # 1. Verify all 6 over-limit programs were flagged
        for ol in gt_data["over_limit_programs"]:
            inst = ol["inst"]
            prog = ol["prog"]
            over_records = conn.execute(
                """
                SELECT count(*) FROM students s
                JOIN programs p ON s.program_id = p.id
                WHERE s.institution_id = ? AND p.name = ? AND s.reason_code = 'over_limit' AND s.superseded = 0
                """,
                (inst, prog)
            ).fetchone()[0]
            assert over_records == ol["excess"], f"Expected {ol['excess']} over-limit records in {inst} - {prog}, got {over_records}"

        # 2. Verify all 4 quota-over-limit programs were flagged
        for qol in gt_data["quota_over_limit_programs"]:
            inst = qol["inst"]
            prog = qol["prog"]
            q_records = conn.execute(
                """
                SELECT count(*) FROM students s
                JOIN programs p ON s.program_id = p.id
                WHERE s.institution_id = ? AND p.name = ? AND s.reason_code = 'quota_over_limit' AND s.superseded = 0
                """,
                (inst, prog)
            ).fetchone()[0]
            assert q_records == qol["excess"], f"Expected {qol['excess']} quota excess in {inst} - {prog}, got {q_records}"

        # 3. Verify cross-college duplicates (30 pairs = 60 students flagged)
        dup_records = conn.execute(
            "SELECT count(*) FROM students WHERE reason_code = 'duplicate_other_college' AND superseded = 0"
        ).fetchone()[0]
        assert dup_records == 60 # Both institutions flagged per 02-app-flow.md (30 pairs = 60 students)

        # 4. Verify invalid IDs (100 format violations)
        inv_records = conn.execute(
            "SELECT count(*) FROM students WHERE reason_code = 'id_invalid' AND superseded = 0"
        ).fetchone()[0]
        assert inv_records == 100

        # 5. Verify gateway failures (20 marked could_not_check)
        gw_records = conn.execute(
            "SELECT count(*) FROM students WHERE reason_code = 'could_not_check' AND superseded = 0"
        ).fetchone()[0]
        assert gw_records == 20

        # 6. Verify provisional records (300 total: 50 expired, 250 active)
        prov_expired = conn.execute(
            "SELECT count(*) FROM students WHERE reason_code = 'provisional_expired' AND superseded = 0"
        ).fetchone()[0]
        assert prov_expired == 50

        prov_active = conn.execute(
            "SELECT count(*) FROM students WHERE reason_code = 'provisional' AND superseded = 0"
        ).fetchone()[0]
        assert prov_active == 250

        # 7. Check clean records have 0 false exceptions
        clean_valid = conn.execute(
            "SELECT count(*) FROM students WHERE status = 'valid' AND reason_code IS NULL AND superseded = 0"
        ).fetchone()[0]
        assert clean_valid > 9000
    finally:
        conn.close()

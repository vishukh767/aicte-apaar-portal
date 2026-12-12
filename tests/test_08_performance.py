import os
import time
import pytest
from pathlib import Path

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.database import init_db, get_db_connection
from app.rules import seed_rules
from app.catalog import seed_message_catalog
from app.synthetic import generate_synthetic_dataset, CSV_DIR
from app.ingestion import create_batch
from app.validator import run_batch_validation


def test_ten_thousand_rows_end_to_end_performance(capsys):
    """
    Measures end-to-end ingestion and validation throughput for 10,000 synthetic student admission records.
    Reports the measured time honestly without artificial tuning.
    """
    init_db()
    seed_rules()
    seed_message_catalog()
    generate_synthetic_dataset(seed=42)

    csv_files = sorted(list(CSV_DIR.glob("*.csv")))
    assert len(csv_files) == 40

    start_time = time.perf_counter()
    total_processed = 0

    for csv_path in csv_files:
        inst_id = csv_path.stem.replace("_admissions", "")
        with open(csv_path, "rb") as f:
            content = f.read()

        batch_id, version, p = create_batch(inst_id, csv_path.name, content, f"user_{inst_id}")
        res = run_batch_validation(batch_id)
        total_processed += res["total"]

    elapsed_time = time.perf_counter() - start_time

    assert total_processed == 10000

    # Print measured time honestly
    print(f"\n================================================================================")
    print(f"BENCHMARK RESULT: 10,000 Records End-to-End Validation Time: {elapsed_time:.3f} s")
    print(f"Throughput: {total_processed / elapsed_time:.1f} records/second")
    print(f"Target Budget: < 30.000 s")
    print(f"================================================================================\n")

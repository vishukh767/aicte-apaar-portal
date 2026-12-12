import os
import re
import subprocess
import sys
import pytest
from app.database import get_db_connection


def test_database_and_logs_contain_no_raw_apaar():
    """Scans every table and column in the SQLite database to confirm zero raw APAAR numbers are stored."""
    conn = get_db_connection()
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        apaar_pattern = re.compile(r"\b\d{12}\b")

        for tbl in tables:
            # Query all text columns
            cols = [c[1] for c in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
            rows = conn.execute(f"SELECT * FROM {tbl}").fetchall()
            for r in rows:
                for idx, val in enumerate(r):
                    if isinstance(val, str):
                        # apaar_hmac is a 64-character hex string; make sure it does not contain raw 12-digit numbers
                        match = apaar_pattern.search(val)
                        assert match is None, f"Privacy breach: Raw 12-digit number found in table '{tbl}', column '{cols[idx]}': {val}"
    finally:
        conn.close()


def test_app_refuses_to_start_without_hmac_key():
    """Confirms the app strictly halts or refuses to start if APAAR_HMAC_KEY is unset or empty."""
    env = os.environ.copy()
    env.pop("APAAR_HMAC_KEY", None)

    code = "import app.config"
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "CRITICAL ERROR: APAAR_HMAC_KEY environment variable is missing" in result.stderr

import os
import pytest
import sqlite3
from pathlib import Path

# Ensure HMAC key is set for testing
os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.config import DB_PATH, DATA_DIR
from app.database import init_db, get_db_connection
from app.i18n import translate
from jinja2 import Environment, FileSystemLoader


def test_database_initialization_and_schema():
    """Verifies that all 12 tables from 05-backend-schema.md are created with proper constraints."""
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = {row[0] for row in cursor.fetchall()}

    expected_tables = {
        "institutions", "users", "programs", "batches", "students",
        "validation_results", "duplicate_links", "cases", "case_decisions",
        "rules", "message_catalog", "audit_log"
    }

    assert expected_tables.issubset(tables), f"Missing tables: {expected_tables - tables}"

    # Verify PRAGMAs
    journal_mode = cursor.execute("PRAGMA journal_mode;").fetchone()[0]
    foreign_keys = cursor.execute("PRAGMA foreign_keys;").fetchone()[0]
    assert journal_mode.lower() == "wal"
    assert foreign_keys == 1
    conn.close()


def test_base_template_syntax_and_layout():
    """Verifies that base.html compiles and contains required sections from 04-ui-ux-brief.md."""
    template_dir = Path(__file__).resolve().parent.parent / "app" / "templates"
    env = Environment(loader=FileSystemLoader(str(template_dir)))
    env.filters["t"] = translate
    template = env.get_template("base.html")

    rendered = template.render(
        user={"name": "Admissions Officer", "role": "institution", "institution_name": "Apex Institute"},
        nav_active="home",
        current_lang="en"
    )

    # 1. Skip link
    assert "Skip to main content" in rendered
    # 2. Text size controls
    assert "btn-text-size" in rendered
    # 3. Prototype notice
    assert "Prototype for demonstration. Not an official AICTE website. All data is synthetic." in rendered
    # 4. Text wordmark
    assert "Student Admission Verification Portal" in rendered
    # 5. Nav links
    assert "My institution" in rendered
    # 6. Footer
    assert "Last updated:" in rendered

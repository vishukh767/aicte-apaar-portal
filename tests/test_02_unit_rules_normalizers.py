import re
from datetime import date, timedelta
from app.rules import DEFAULT_RULES, get_active_rules
from app.validator import normalize_record, parse_date
from app.crypto_apaar import tokenize_apaar, mask_apaar_display


def test_rule_types_integrity():
    rule_types = {r["rule_type"] for r in DEFAULT_RULES}
    assert "total_cap" in rule_types
    assert "quota_cap_pct" in rule_types
    assert "provisional_expiry" in rule_types
    assert "id_format" in rule_types
    assert "duplicate_across" in rule_types


def test_id_format_regex_rule():
    pattern = re.compile(r"^\d{12}$")
    assert pattern.match("123456789012") is not None
    assert pattern.match("12345") is None
    assert pattern.match("1234567890123") is None
    assert pattern.match("ABC123456789") is None


def test_quota_percentage_math():
    intake = 120
    tfw_cap = int(intake * 0.05)
    ews_cap = int(intake * 0.10)
    assert tfw_cap == 6
    assert ews_cap == 12

    intake_60 = 60
    assert int(intake_60 * 0.05) == 3
    assert int(intake_60 * 0.10) == 6


def test_provisional_expiry_date_math():
    adm_date = date(2026, 8, 1)
    expiry = adm_date + timedelta(days=30)
    assert (expiry - adm_date).days == 30

    ref_date_expired = date(2026, 9, 15)
    assert (ref_date_expired - adm_date).days > 30


def test_normalizer_functions():
    raw = {
        "apaar_id": " 987654321012 ",
        "full_name": "  Aditya Sharma  ",
        "birth_year": "2005",
        "program_name": "Computer Science and Engineering",
        "category": " general ",
        "quota_type": " TFW ",
        "admission_date": "2026-08-10"
    }
    norm = normalize_record(raw)
    assert norm["apaar_id"] == "987654321012"
    assert norm["full_name"] == "Aditya Sharma"
    assert norm["birth_year"] == 2005
    assert norm["category"] == "General"
    assert norm["quota_type"] == "tfw"
    assert norm["admission_date"] == "2026-08-10"


def test_parse_date_normalizer():
    assert parse_date("2026-08-15") == date(2026, 8, 15)
    assert parse_date("invalid-date") is None
    assert parse_date("") is None


def test_mask_apaar_display():
    assert mask_apaar_display("4821") == "xxxx xxxx 4821"
    assert mask_apaar_display(None) == "Not available (Provisional)"
    assert mask_apaar_display("") == "Not available (Provisional)"


def test_tokenize_apaar():
    hmac_val, last4 = tokenize_apaar("123456789012")
    assert hmac_val is not None
    assert len(hmac_val) == 64
    assert last4 == "9012"
    assert "12345678" not in hmac_val


def test_supernumerary_quota_compliance():
    """
    Verifies that an institution admitting 60 approved general + 3 TFW (5%) + 6 EWS (10%)
    produces exactly 69 valid admissions and ZERO exceptions.
    Supernumerary seats are ADDITIONAL to approved intake and must not consume regular intake seats.
    """
    import csv
    import io
    from app.database import get_db_connection
    from app.gateway import register_mock_identity
    from app.ingestion import create_batch
    from app.validator import run_batch_validation

    conn = get_db_connection()
    try:
        conn.execute("INSERT OR IGNORE INTO institutions (id, aicte_code, name, state, region) VALUES ('inst_test_quota', 'TEST-Q1', 'Quota Test Inst', 'Delhi', 'North')")
        conn.execute("INSERT OR IGNORE INTO users (id, email, name, role, institution_id, pw_hash) VALUES ('user_test_q', 'test_q@demo.com', 'Test User', 'institution', 'inst_test_quota', 'hash')")
        conn.execute(
            """
            INSERT OR REPLACE INTO programs (id, institution_id, academic_year, name, level, approved_intake, supernumerary_seats)
            VALUES ('prog_test_quota', 'inst_test_quota', '2026-2027', 'Civil Engineering', 'UG', 60, 9)
            """
        )
        conn.commit()
    finally:
        conn.close()

    # Generate 60 General + 3 TFW + 6 EWS = 69 students
    rows = []
    aid_base = 880000000000
    # 60 general students
    for i in range(1, 61):
        aid = str(aid_base + i)
        register_mock_identity(aid, f"General Student {i}", 2005, "active")
        rows.append({"apaar_id": aid, "full_name": f"General Student {i}", "birth_year": "2005", "program_name": "Civil Engineering", "category": "General", "quota_type": "general", "admission_date": "2026-08-01"})
    # 3 TFW students (5% of 60 = 3)
    for i in range(1, 4):
        aid = str(aid_base + 100 + i)
        register_mock_identity(aid, f"TFW Student {i}", 2005, "active")
        rows.append({"apaar_id": aid, "full_name": f"TFW Student {i}", "birth_year": "2005", "program_name": "Civil Engineering", "category": "General", "quota_type": "tfw", "admission_date": "2026-08-02"})
    # 6 EWS students (10% of 60 = 6)
    for i in range(1, 7):
        aid = str(aid_base + 200 + i)
        register_mock_identity(aid, f"EWS Student {i}", 2005, "active")
        rows.append({"apaar_id": aid, "full_name": f"EWS Student {i}", "birth_year": "2005", "program_name": "Civil Engineering", "category": "General", "quota_type": "ews", "admission_date": "2026-08-03"})

    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=["apaar_id", "full_name", "birth_year", "program_name", "category", "quota_type", "admission_date"])
    writer.writeheader()
    writer.writerows(rows)
    csv_bytes = out.getvalue().encode("utf-8")

    batch_id, version, _ = create_batch("inst_test_quota", "quota_test.csv", csv_bytes, "user_test_q")
    res = run_batch_validation(batch_id)
    assert res["total"] == 69

    conn = get_db_connection()
    try:
        students = conn.execute("SELECT status, reason_code FROM students WHERE batch_id = ?", (batch_id,)).fetchall()
        assert len(students) == 69
        # Crucial assertion: zero exceptions!
        exceptions = [s for s in students if s["status"].startswith("exception_")]
        assert len(exceptions) == 0, f"Expected 0 exceptions for compliant supernumerary admissions, got {len(exceptions)}: {exceptions}"
        valid_students = [s for s in students if s["status"] == "valid"]
        assert len(valid_students) == 69
    finally:
        conn.execute("DELETE FROM students WHERE batch_id = ?", (batch_id,))
        conn.execute("DELETE FROM batches WHERE id = ?", (batch_id,))
        conn.execute("DELETE FROM programs WHERE id = 'prog_test_quota'")
        conn.execute("DELETE FROM users WHERE id = 'user_test_q'")
        conn.execute("DELETE FROM institutions WHERE id = 'inst_test_quota'")
        conn.commit()
        conn.close()


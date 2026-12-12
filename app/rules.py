"""
Rule Engine and Repository for AICTE Quota and Identifier Norms.
All statutory quota numbers and ID formats are PROVISIONAL (verified = 0)
until validated against the official AICTE Approval Process Handbook (APH).
"""

import json
from typing import Dict, Any, List, Optional
from app.database import get_db_connection

DEFAULT_RULES = [
    {
        "code": "RULE_TOTAL_CAP",
        "rule_type": "total_cap",
        "params": json.dumps({"cap_field": "approved_intake"}),
        "source_ref": "AICTE Approval Process Handbook (APH), Chapter II",
        "verified": 0,
        "active": 1
    },
    {
        "code": "RULE_QUOTA_TFW",
        "rule_type": "quota_cap_pct",
        "params": json.dumps({"quota": "tfw", "pct": 0.05}),
        "source_ref": "AICTE Approval Process Handbook (APH), Chapter II (Tuition Fee Waiver Scheme)",
        "verified": 0,
        "active": 1
    },
    {
        "code": "RULE_QUOTA_EWS",
        "rule_type": "quota_cap_pct",
        "params": json.dumps({"quota": "ews", "pct": 0.10}),
        "source_ref": "Ministry of Education & AICTE Guidelines (Economically Weaker Sections)",
        "verified": 0,
        "active": 1
    },
    {
        "code": "RULE_PROVISIONAL_EXPIRY",
        "rule_type": "provisional_expiry",
        "params": json.dumps({"days": 30}),
        "source_ref": "AICTE Provisional Admissions Guidelines for Technical Institutions",
        "verified": 0,
        "active": 1
    },
    {
        "code": "RULE_ID_FORMAT",
        "rule_type": "id_format",
        "params": json.dumps({"pattern": r"^\d{12}$", "length": 12}),
        "source_ref": "National Education Policy (NEP 2020) / APAAR Identifier Specification",
        "verified": 0,
        "active": 1
    },
    {
        "code": "RULE_DUPLICATE_ACROSS",
        "rule_type": "duplicate_across",
        "params": json.dumps({"scope": "all_institutions"}),
        "source_ref": "AICTE Anti-Dual Enrollment Regulations",
        "verified": 0,
        "active": 1
    }
]


def seed_rules():
    """Seeds default rules into the database. All rules strictly initialized as verified = 0."""
    conn = get_db_connection()
    try:
        for r in DEFAULT_RULES:
            conn.execute(
                """
                INSERT INTO rules (code, rule_type, params, source_ref, verified, active)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    rule_type = excluded.rule_type,
                    params = excluded.params,
                    source_ref = excluded.source_ref,
                    active = excluded.active
                """,
                (r["code"], r["rule_type"], r["params"], r["source_ref"], r["verified"], r["active"])
            )
        conn.commit()
    finally:
        conn.close()


def get_active_rules() -> Dict[str, Dict[str, Any]]:
    """Retrieves all active rules indexed by code."""
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT code, rule_type, params, source_ref, verified, active FROM rules WHERE active = 1").fetchall()
        rules = {}
        for row in rows:
            rules[row["code"]] = {
                "code": row["code"],
                "rule_type": row["rule_type"],
                "params": json.loads(row["params"]),
                "source_ref": row["source_ref"],
                "verified": bool(row["verified"]),
                "source_display": row["source_ref"] if row["verified"] == 1 else "as configured"
            }
        return rules
    finally:
        conn.close()


def get_rule_source_display(rule_code: str) -> str:
    """Returns the legal citation if verified == 1, or 'as configured' if provisional."""
    rules = get_active_rules()
    if rule_code in rules:
        return rules[rule_code]["source_display"]
    return "as configured"

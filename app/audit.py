"""
Audit Logging Module for Regulatory Accountability.
Records audit events for batch uploads, case inspections, officer determinations, and rule modifications.
"""

from typing import Optional
from app.database import get_db_connection


def log_audit_event(
    actor_id: Optional[str],
    action: str,
    entity: str,
    entity_id: Optional[str] = None,
    detail: Optional[str] = None
):
    """Inserts an immutable audit event into the audit_log table."""
    conn = get_db_connection()
    try:
        conn.execute(
            """
            INSERT INTO audit_log (actor_id, action, entity, entity_id, detail)
            VALUES (?, ?, ?, ?, ?)
            """,
            (actor_id, action, entity, entity_id, detail)
        )
        conn.commit()
    finally:
        conn.close()

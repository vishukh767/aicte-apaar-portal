"""
Background Task Worker for Asynchronous Validation Processing.
Spawns background validation jobs with state and progress tracking.
"""

import threading
import sys
from app.validator import run_batch_validation
from app.database import get_db_connection


def execute_validation_job(batch_id: str):
    """Worker function executing validation and recording failures if any."""
    try:
        run_batch_validation(batch_id)
    except Exception as e:
        conn = get_db_connection()
        try:
            conn.execute(
                "UPDATE batches SET state = 'file_rejected', progress_pct = 0, finished_at = datetime('now') WHERE id = ?",
                (batch_id,)
            )
            conn.commit()
        finally:
            conn.close()
        sys.stderr.write(f"Validation worker failed on batch {batch_id}: {str(e)}\n")


def enqueue_validation(batch_id: str):
    """Enqueues batch validation on a background daemon thread."""
    thread = threading.Thread(target=execute_validation_job, args=(batch_id,), daemon=True)
    thread.start()
    return thread

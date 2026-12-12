"""
Ingestion Service: Template generation, CSV upload, and strict structure validation.
Enforces that malformed files are rejected immediately with row and column, saving nothing.
"""

import csv
import io
import uuid
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
from datetime import datetime

from app.config import UPLOAD_DIR, MAX_UPLOAD_SIZE_BYTES, MAX_UPLOAD_ROWS, ACADEMIC_YEAR
from app.database import get_db_connection

REQUIRED_COLUMNS = [
    "apaar_id",
    "full_name",
    "birth_year",
    "program_name",
    "category",
    "quota_type",
    "admission_date"
]


def generate_template_csv() -> str:
    """Generates standard blank CSV template for technical institutions."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(REQUIRED_COLUMNS)
    # Add a sample reference row (commented or guide)
    writer.writerow(["981234567890", "Aarav Sharma", "2006", "Computer Science and Engineering", "General", "general", "2026-08-15"])
    return output.getvalue()


def check_file_structure(content_bytes: bytes) -> Dict[str, Any]:
    """
    Performs structural inspection of uploaded CSV.
    Failure rejects the file and saves nothing to the database.
    """
    if len(content_bytes) == 0:
        return {
            "valid": False,
            "row": 0,
            "column": "file",
            "reason": "The uploaded file is completely empty."
        }

    if len(content_bytes) > MAX_UPLOAD_SIZE_BYTES:
        return {
            "valid": False,
            "row": 0,
            "column": "file",
            "reason": f"File size exceeds maximum permitted limit of {MAX_UPLOAD_SIZE_BYTES // (1024*1024)} MB."
        }

    try:
        text = content_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return {
            "valid": False,
            "row": 0,
            "column": "encoding",
            "reason": "File is not standard UTF-8 encoded text."
        }

    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader, None)
    except Exception as e:
        return {
            "valid": False,
            "row": 1,
            "column": "header",
            "reason": "Header row could not be parsed."
        }

    if not header:
        return {
            "valid": False,
            "row": 1,
            "column": "header",
            "reason": "Header row is missing from the file."
        }

    clean_header = [col.strip().lower() for col in header]
    for required in REQUIRED_COLUMNS:
        if required not in clean_header:
            return {
                "valid": False,
                "row": 1,
                "column": required,
                "reason": f"Required column '{required}' is missing from header."
            }

    row_count = 0
    for idx, row in enumerate(reader, start=2):
        if not any(field.strip() for field in row):
            continue  # Skip blank lines
        row_count += 1
        if row_count > MAX_UPLOAD_ROWS:
            return {
                "valid": False,
                "row": idx,
                "column": "rows",
                "reason": f"File exceeds maximum allowed limit of {MAX_UPLOAD_ROWS} records."
            }
        if len(row) != len(header):
            return {
                "valid": False,
                "row": idx,
                "column": f"column_{len(row)}",
                "reason": f"Row has {len(row)} values, but header expects {len(header)}."
            }

    if row_count == 0:
        return {
            "valid": False,
            "row": 2,
            "column": "records",
            "reason": "The file contains headers but no student records."
        }

    return {"valid": True, "row_count": row_count}


def create_batch(
    institution_id: str,
    filename: str,
    content_bytes: bytes,
    uploaded_by: Optional[str]
) -> Tuple[str, int, Path]:
    """
    Creates a new batch record with an incremental version number.
    Saves the file to local upload storage.
    """
    batch_id = f"batch_{uuid.uuid4().hex[:12]}"
    conn = get_db_connection()
    try:
        # Determine next version for this institution and academic year
        row = conn.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 AS next_ver FROM batches WHERE institution_id = ? AND academic_year = ?",
            (institution_id, ACADEMIC_YEAR)
        ).fetchone()
        version = row["next_ver"] if row else 1

        safe_filename = Path(filename).name
        storage_filename = f"{institution_id}_v{version}_{safe_filename}"
        storage_path = UPLOAD_DIR / storage_filename

        with open(storage_path, "wb") as f:
            f.write(content_bytes)

        conn.execute(
            """
            INSERT INTO batches (id, institution_id, academic_year, version, filename, storage_path, row_count, state, progress_pct, uploaded_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (batch_id, institution_id, ACADEMIC_YEAR, version, safe_filename, str(storage_path), 0, "uploaded", 0, uploaded_by)
        )
        conn.commit()
        return (batch_id, version, storage_path)
    finally:
        conn.close()

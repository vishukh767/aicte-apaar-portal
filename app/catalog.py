from typing import Tuple, Dict, Any, Optional
from app.database import get_db_connection

# Seed entries as defined in 04-ui-ux-brief.md Section 3
CATALOG_ENTRIES = [
    {
        "reason_code": "over_limit",
        "lang": "en",
        "message": "This admission is beyond the approved intake for this program.",
        "what_to_do": "Confirm the admission date or remove the record."
    },
    {
        "reason_code": "quota_over_limit",
        "lang": "en",
        "message": "This admission is beyond the approved quota limit for this category.",
        "what_to_do": "Confirm the category eligibility or reallocate the seat."
    },
    {
        "reason_code": "duplicate_other_college",
        "lang": "en",
        "message": "This student appears to be admitted at another institution as well.",
        "what_to_do": "Check the student's details and reply to the officer."
    },
    {
        "reason_code": "duplicate_same_file",
        "lang": "en",
        "message": "This student appears more than once in this admission file.",
        "what_to_do": "Remove the duplicate row and submit again."
    },
    {
        "reason_code": "id_invalid",
        "lang": "en",
        "message": "The APAAR ID is not in the expected format.",
        "what_to_do": "Correct the ID and submit again."
    },
    {
        "reason_code": "id_not_found",
        "lang": "en",
        "message": "We could not find this APAAR ID on record.",
        "what_to_do": "Check the ID with the student."
    },
    {
        "reason_code": "provisional",
        "lang": "en",
        "message": "No APAAR ID yet. This record is kept for 30 days.",
        "what_to_do": "Add the APAAR ID before the date shown."
    },
    {
        "reason_code": "provisional_expired",
        "lang": "en",
        "message": "The waiting period for the APAAR ID has ended.",
        "what_to_do": "Add the ID or withdraw the admission."
    },
    {
        "reason_code": "info_missing",
        "lang": "en",
        "message": "A required detail is missing: {col_name}.",
        "what_to_do": "Fill in the detail."
    },
    {
        "reason_code": "could_not_check",
        "lang": "en",
        "message": "We could not check this record right now.",
        "what_to_do": "Try again in a few minutes."
    },
    {
        "reason_code": "file_problem",
        "lang": "en",
        "message": "The file could not be read. Row {row_num}, column {col_name}: {reason}.",
        "what_to_do": "Fix the file and upload again."
    },
    {
        "reason_code": "name_mismatch",
        "lang": "en",
        "message": "The student name does not match academic records.",
        "what_to_do": "Verify the name spelling with the student."
    },
    {
        "reason_code": "general_exception",
        "lang": "en",
        "message": "This record requires administrative review.",
        "what_to_do": "Check the record details or contact the help desk."
    }
]


def seed_message_catalog():
    """Seeds or updates the message catalog table in the database."""
    conn = get_db_connection()
    try:
        for entry in CATALOG_ENTRIES:
            conn.execute(
                """
                INSERT INTO message_catalog (reason_code, lang, message, what_to_do)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(reason_code) DO UPDATE SET
                    lang = excluded.lang,
                    message = excluded.message,
                    what_to_do = excluded.what_to_do
                """,
                (entry["reason_code"], entry["lang"], entry["message"], entry["what_to_do"])
            )
        conn.commit()
    finally:
        conn.close()


def get_reason_display(
    reason_code: Optional[str],
    lang: str = "en",
    params: Optional[Dict[str, Any]] = None
) -> Tuple[str, str]:
    """
    Transforms an internal reason code into a plain-language (message, what_to_do) tuple.
    Strictly guarantees that no raw codes, hashes, or technical traces leak to the user.
    """
    if not reason_code:
        return ("Record verified successfully.", "No action required.")

    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT message, what_to_do FROM message_catalog WHERE reason_code = ? AND lang = ?",
            (reason_code, lang)
        ).fetchone()

        if not row:
            # Fallback to English if other language requested
            row = conn.execute(
                "SELECT message, what_to_do FROM message_catalog WHERE reason_code = ? AND lang = 'en'",
                (reason_code,)
            ).fetchone()

        if not row:
            return (
                "This record requires administrative review.",
                "Check the student's submission details and reply to the review officer."
            )

        msg = row["message"]
        what_to_do = row["what_to_do"]

        if params:
            try:
                msg = msg.format(**params)
            except Exception:
                pass

        return (msg, what_to_do)
    finally:
        conn.close()

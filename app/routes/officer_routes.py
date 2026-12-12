import secrets
from fastapi import APIRouter, Request, Depends, Form, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.auth import require_role, generate_csrf_token, validate_csrf_token
from app.database import get_db_connection
from app.templating import render_template
from app.crypto_apaar import mask_apaar_display
from app.catalog import get_reason_display
from app.rules import get_rule_source_display
from app.audit import log_audit_event

router = APIRouter(prefix="/officer", dependencies=[Depends(require_role(["officer"]))])


@router.get("/inbox", response_class=HTMLResponse)
async def officer_inbox(request: Request, user: dict = Depends(require_role(["officer"]))):
    current_filter = request.query_params.get("filter", "")
    conn = get_db_connection()
    try:
        # Aggregate counts of open cases
        total_open = conn.execute("SELECT COUNT(*) FROM cases WHERE state = 'open'").fetchone()[0]
        dup_open = conn.execute("SELECT COUNT(*) FROM cases WHERE state = 'open' AND case_type LIKE '%duplicate%'").fetchone()[0]
        over_open = conn.execute("SELECT COUNT(*) FROM cases WHERE state = 'open' AND case_type LIKE '%over_limit%'").fetchone()[0]
        exp_open = conn.execute("SELECT COUNT(*) FROM cases WHERE state = 'open' AND case_type LIKE '%expired%'").fetchone()[0]
        counts = {"total": total_open, "duplicate": dup_open, "excess": over_open, "expired": exp_open}

        query = """
            SELECT c.id, c.reference_no, c.case_type, c.opened_at,
                   s.full_name, s.apaar_last4, s.admission_date,
                   i.name AS inst_name
            FROM cases c
            JOIN students s ON c.student_id = s.id
            JOIN institutions i ON s.institution_id = i.id
            WHERE c.state = 'open'
        """
        params = []
        if current_filter == "duplicate":
            query += " AND c.case_type LIKE '%duplicate%'"
        elif current_filter == "excess":
            query += " AND c.case_type LIKE '%over_limit%'"
        elif current_filter == "expired":
            query += " AND c.case_type LIKE '%expired%'"

        query += " ORDER BY c.opened_at ASC LIMIT 100"
        rows = conn.execute(query, params).fetchall()

        cases = []
        for r in rows:
            msg, what = get_reason_display(r["case_type"])
            cases.append({
                "id": r["id"],
                "reference_no": r["reference_no"],
                "inst_name": r["inst_name"],
                "full_name": r["full_name"],
                "reason_text": msg,
                "opened_at": r["opened_at"]
            })

        return render_template(
            request,
            "officer/inbox.html",
            {"user": user, "cases": cases, "counts": counts, "current_filter": current_filter, "nav_active": "inbox"}
        )
    finally:
        conn.close()


@router.get("/case/{case_id}", response_class=HTMLResponse)
async def case_detail(case_id: str, request: Request, user: dict = Depends(require_role(["officer"]))):
    conn = get_db_connection()
    try:
        row = conn.execute(
            """
            SELECT c.*, s.full_name, s.apaar_last4, s.admission_date, s.quota_type, s.apaar_hmac,
                   i.name AS inst_name, i.aicte_code AS inst_code,
                   p.name AS prog_name
            FROM cases c
            JOIN students s ON c.student_id = s.id
            JOIN institutions i ON s.institution_id = i.id
            LEFT JOIN programs p ON s.program_id = p.id
            WHERE c.id = ?
            """,
            (case_id,)
        ).fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Case not found.")

        msg, what = get_reason_display(row["case_type"])
        rule_source = get_rule_source_display(
            "RULE_TOTAL_CAP" if "over_limit" in row["case_type"]
            else "RULE_DUPLICATE_ACROSS" if "duplicate" in row["case_type"]
            else "RULE_PROVISIONAL_EXPIRY"
        )

        case_data = dict(row)
        case_data["apaar_display"] = mask_apaar_display(row["apaar_last4"])
        case_data["reason_text"] = msg
        case_data["what_to_do"] = what
        case_data["rule_source"] = rule_source

        # Query duplicate info for side-by-side presentation
        dup_inst = None
        if "duplicate" in row["case_type"]:
            dup_row = conn.execute(
                """
                SELECT dl.other_student_id, os.admission_date, os.quota_type, oi.name, op.name as prog_name
                FROM duplicate_links dl
                JOIN students os ON dl.other_student_id = os.id
                JOIN institutions oi ON os.institution_id = oi.id
                LEFT JOIN programs op ON os.program_id = op.id
                WHERE dl.student_id = ? AND dl.kind = 'other_institution'
                LIMIT 1
                """,
                (row["student_id"],)
            ).fetchone()
            if dup_row:
                dup_inst = dict(dup_row)

        case_data["duplicate_inst"] = dup_inst

        # Record audit event for viewing case
        log_audit_event(user["id"], "view_case", "case", case_id)

        session_id = secrets.token_hex(16)
        csrf_token = generate_csrf_token(session_id)
        resp = render_template(
            request,
            "officer/case_detail.html",
            {"user": user, "case": case_data, "csrf_token": csrf_token, "nav_active": "inbox"}
        )
        resp.set_cookie("csrf_sid", session_id, httponly=True, samesite="lax")
        return resp
    finally:
        conn.close()


@router.post("/case/{case_id}/decide")
async def record_case_decision(
    case_id: str,
    request: Request,
    decision: str = Form(...),
    note: str = Form(""),
    csrf_token: str = Form(...),
    user: dict = Depends(require_role(["officer"]))
):
    session_id = request.cookies.get("csrf_sid", "")
    if not validate_csrf_token(csrf_token, session_id):
        raise HTTPException(status_code=400, detail="Security verification failed.")

    # Rule enforcement: accepting an exception STRICTLY requires a note
    clean_note = note.strip()
    if decision == "accept" and len(clean_note) == 0:
        # Re-render with error message
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT c.*, s.full_name, s.apaar_last4, s.admission_date, s.quota_type,
                       i.name AS inst_name, i.aicte_code AS inst_code, p.name AS prog_name
                FROM cases c
                JOIN students s ON c.student_id = s.id
                JOIN institutions i ON s.institution_id = i.id
                LEFT JOIN programs p ON s.program_id = p.id
                WHERE c.id = ?
                """,
                (case_id,)
            ).fetchone()
            case_data = dict(row)
            case_data["apaar_display"] = mask_apaar_display(row["apaar_last4"])
            case_data["reason_text"], case_data["what_to_do"] = get_reason_display(row["case_type"])
            case_data["rule_source"] = "as configured"
            case_data["duplicate_inst"] = None

            new_sid = secrets.token_hex(16)
            resp = render_template(
                request,
                "officer/case_detail.html",
                {
                    "user": user,
                    "case": case_data,
                    "csrf_token": generate_csrf_token(new_sid),
                    "error_message": "Add a note to explain why this is accepted.",
                    "nav_active": "inbox"
                },
                status_code=400
            )
            resp.set_cookie("csrf_sid", new_sid, httponly=True, samesite="lax")
            return resp
        finally:
            conn.close()

    conn = get_db_connection()
    try:
        case_row = conn.execute("SELECT student_id FROM cases WHERE id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404)

        # Insert decision record (DB CHECK will enforce note on accept as well)
        conn.execute(
            """
            INSERT INTO case_decisions (case_id, officer_id, decision, note)
            VALUES (?, ?, ?, ?)
            """,
            (case_id, user["id"], decision, clean_note if clean_note else None)
        )

        # Update case state and student status
        if decision == "accept":
            conn.execute("UPDATE cases SET state = 'accepted', closed_at = datetime('now') WHERE id = ?", (case_id,))
            conn.execute("UPDATE students SET status = 'cleared_by_officer' WHERE id = ?", (case_row["student_id"],))
        elif decision == "ask_institution":
            conn.execute("UPDATE cases SET state = 'institution_action_requested' WHERE id = ?", (case_id,))
        elif decision == "escalate":
            conn.execute("UPDATE cases SET state = 'escalated' WHERE id = ?", (case_id,))

        conn.commit()
        log_audit_event(user["id"], "record_decision", "case", case_id, f"Decision: {decision}")
        return RedirectResponse("/officer/inbox", status_code=303)
    finally:
        conn.close()


@router.get("/decisions", response_class=HTMLResponse)
async def decisions_history(request: Request, user: dict = Depends(require_role(["officer"]))):
    conn = get_db_connection()
    try:
        decisions = conn.execute(
            """
            SELECT cd.*, c.reference_no, s.full_name AS student_name, i.name AS inst_name, u.name AS officer_name
            FROM case_decisions cd
            JOIN cases c ON cd.case_id = c.id
            JOIN students s ON c.student_id = s.id
            JOIN institutions i ON s.institution_id = i.id
            JOIN users u ON cd.officer_id = u.id
            ORDER BY cd.decided_at DESC LIMIT 100
            """
        ).fetchall()
        return render_template(
            request,
            "officer/decisions.html",
            {"user": user, "decisions": decisions, "nav_active": "decisions"}
        )
    finally:
        conn.close()

import csv
import io
import secrets
from fastapi import APIRouter, Request, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response, JSONResponse

from app.auth import require_role, get_institution_scope, generate_csrf_token, validate_csrf_token
from app.config import ACADEMIC_YEAR, BASE_DIR
from app.database import get_db_connection
from app.templating import render_template
from app.ingestion import generate_template_csv, check_file_structure, create_batch
from app.worker import enqueue_validation
from app.crypto_apaar import mask_apaar_display, tokenize_apaar
from app.catalog import get_reason_display
from app.audit import log_audit_event

router = APIRouter(prefix="/institution", dependencies=[Depends(require_role(["institution"]))])


@router.get("/my-institution", response_class=HTMLResponse)
async def institution_home(request: Request, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    conn = get_db_connection()
    try:
        inst = conn.execute("SELECT * FROM institutions WHERE id = ?", (inst_id,)).fetchone()
        programs = conn.execute(
            """SELECT p.*, (SELECT COUNT(*) FROM students s WHERE s.program_id = p.id AND s.superseded = 0) AS admitted_count
               FROM programs p WHERE p.institution_id = ? AND p.academic_year = ? ORDER BY p.name ASC""",
            (inst_id, ACADEMIC_YEAR)
        ).fetchall()
        latest = conn.execute(
            "SELECT * FROM batches WHERE institution_id = ? AND academic_year = ? ORDER BY version DESC LIMIT 1",
            (inst_id, ACADEMIC_YEAR)
        ).fetchone()
        exc_count, total = 0, 0
        if latest:
            total = conn.execute("SELECT COUNT(*) FROM students WHERE institution_id = ? AND superseded = 0", (inst_id,)).fetchone()[0]
            exc_count = conn.execute("SELECT COUNT(*) FROM students WHERE institution_id = ? AND superseded = 0 AND status LIKE 'exception_%'", (inst_id,)).fetchone()[0]
        status = "needs_action" if exc_count > 0 else ("complete" if latest else "not_started")
        return render_template(request, "institution/home.html", {
            "user": user, "inst": inst, "programs": programs, "academic_year": ACADEMIC_YEAR,
            "overall_status": status, "exception_count": exc_count, "total_admitted": total,
            "latest_batch_id": latest["id"] if latest else None, "nav_active": "my-institution"
        })
    finally:
        conn.close()


@router.get("/programs", response_class=HTMLResponse)
async def view_programs(request: Request, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    conn = get_db_connection()
    try:
        inst = conn.execute("SELECT * FROM institutions WHERE id = ?", (inst_id,)).fetchone()
        programs = conn.execute("SELECT * FROM programs WHERE institution_id = ? AND academic_year = ? ORDER BY name ASC", (inst_id, ACADEMIC_YEAR)).fetchall()
        return render_template(request, "institution/programs.html", {
            "user": user, "inst": inst, "programs": programs, "academic_year": ACADEMIC_YEAR, "nav_active": "programs"
        })
    finally:
        conn.close()


@router.get("/template")
async def download_template():
    return Response(
        content=generate_template_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="aicte_admissions_template.csv"'}
    )


@router.get("/demo-file")
async def download_demo_file():
    demo_path = BASE_DIR / "data" / "synthetic" / "apex_admissions.csv"
    if not demo_path.exists():
        raise HTTPException(status_code=404, detail="Demo file not found.")
    return Response(
        content=demo_path.read_text(encoding="utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="apex_admissions_demo.csv"'}
    )


@router.post("/quick-demo-upload")
async def quick_demo_upload(request: Request, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    demo_path = BASE_DIR / "data" / "synthetic" / "apex_admissions.csv"
    if not demo_path.exists():
        raise HTTPException(status_code=404, detail="Demo file not found.")
    content = demo_path.read_bytes()
    batch_id, version, _ = create_batch(inst_id, "apex_admissions.csv", content, user["id"])
    log_audit_event(user["id"], "upload_batch", "batch", batch_id, f"Quick Demo Upload (v{version})")
    enqueue_validation(batch_id)
    return RedirectResponse(f"/institution/checking/{batch_id}", status_code=303)


@router.get("/upload", response_class=HTMLResponse)
async def upload_form(request: Request, user: dict = Depends(require_role(["institution"]))):
    session_id = secrets.token_hex(16)
    resp = render_template(request, "institution/upload.html", {
        "user": user, "academic_year": ACADEMIC_YEAR, "csrf_token": generate_csrf_token(session_id), "nav_active": "upload"
    })
    resp.set_cookie("csrf_sid", session_id, httponly=True, samesite="lax")
    return resp


@router.post("/upload", response_class=HTMLResponse)
async def handle_upload(
    request: Request,
    file: UploadFile = File(...),
    csrf_token: str = Form(...),
    user: dict = Depends(require_role(["institution"]))
):
    inst_id = get_institution_scope(user)
    session_id = request.cookies.get("csrf_sid", "")
    if not validate_csrf_token(csrf_token, session_id):
        raise HTTPException(status_code=400, detail="Security validation failed.")

    content = await file.read()
    structure = check_file_structure(content)
    if not structure["valid"]:
        new_sid = secrets.token_hex(16)
        resp = render_template(request, "institution/upload.html", {
            "user": user, "academic_year": ACADEMIC_YEAR, "csrf_token": generate_csrf_token(new_sid),
            "error_message": f"Row {structure['row']}, Column '{structure['column']}': {structure['reason']}",
            "nav_active": "upload"
        }, status_code=400)
        resp.set_cookie("csrf_sid", new_sid, httponly=True, samesite="lax")
        return resp

    batch_id, version, path = create_batch(inst_id, file.filename, content, user["id"])
    log_audit_event(user["id"], "upload_batch", "batch", batch_id, f"Uploaded {file.filename} (v{version})")
    enqueue_validation(batch_id)
    return RedirectResponse(f"/institution/checking/{batch_id}", status_code=303)


@router.get("/checking/{batch_id}", response_class=HTMLResponse)
async def checking_page(batch_id: str, request: Request, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    conn = get_db_connection()
    try:
        batch = conn.execute("SELECT * FROM batches WHERE id = ? AND institution_id = ?", (batch_id, inst_id)).fetchone()
        if not batch:
            raise HTTPException(status_code=404, detail="Batch not found.")
        if batch["state"] in ("validated", "complete", "file_rejected"):
            return RedirectResponse(f"/institution/results/{batch_id}", status_code=303)
        return render_template(request, "institution/checking.html", {"user": user, "batch": batch, "nav_active": "upload"})
    finally:
        conn.close()


@router.get("/batch-status/{batch_id}")
async def get_batch_progress(batch_id: str, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    conn = get_db_connection()
    try:
        batch = conn.execute("SELECT state, progress_pct FROM batches WHERE id = ? AND institution_id = ?", (batch_id, inst_id)).fetchone()
        if not batch:
            raise HTTPException(status_code=404)
        return JSONResponse({"state": batch["state"], "progress_pct": batch["progress_pct"]})
    finally:
        conn.close()


@router.get("/results/{batch_id}", response_class=HTMLResponse)
async def results_page(batch_id: str, request: Request, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    conn = get_db_connection()
    try:
        batch = conn.execute("SELECT * FROM batches WHERE id = ? AND institution_id = ?", (batch_id, inst_id)).fetchone()
        if not batch:
            raise HTTPException(status_code=404, detail="Batch record not found.")

        students = conn.execute(
            """SELECT s.*, p.name AS prog_name FROM students s LEFT JOIN programs p ON s.program_id = p.id
               WHERE s.batch_id = ? ORDER BY s.admission_date ASC, s.full_name ASC""",
            (batch_id,)
        ).fetchall()

        total = len(students)
        accepted = sum(1 for s in students if s["status"] in ("valid", "cleared_by_officer"))
        needs_action = sum(1 for s in students if s["status"].startswith("exception_"))
        provisional = sum(1 for s in students if s["status"] == "provisional")

        exceptions = []
        for s in students:
            if s["status"].startswith("exception_") or s["status"] == "provisional":
                msg, what = get_reason_display(s["reason_code"])
                exceptions.append({
                    "id": s["id"], "full_name": s["full_name"], "apaar_display": mask_apaar_display(s["apaar_last4"]),
                    "program_name": s["prog_name"] or "Unassigned", "admission_date": s["admission_date"],
                    "reason_text": msg, "what_to_do": what
                })

        counts = {"total": total, "accepted": accepted, "needs_action": needs_action, "provisional": provisional}
        return render_template(request, "institution/results.html", {
            "user": user, "batch": batch, "counts": counts, "exceptions": exceptions, "nav_active": "upload"
        })
    finally:
        conn.close()


@router.get("/download-exceptions/{batch_id}")
async def download_exceptions(batch_id: str, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """SELECT s.full_name, s.apaar_last4, p.name AS program_name, s.quota_type, s.admission_date, s.reason_code
               FROM students s LEFT JOIN programs p ON s.program_id = p.id
               WHERE s.batch_id = ? AND s.institution_id = ? AND (s.status LIKE 'exception_%' OR s.status = 'provisional')""",
            (batch_id, inst_id)
        ).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Student Name", "Masked APAAR", "Program", "Quota", "Admission Date", "Reason", "Action Required"])
        for r in rows:
            msg, what = get_reason_display(r["reason_code"])
            writer.writerow([r["full_name"], mask_apaar_display(r["apaar_last4"]), r["program_name"], r["quota_type"], r["admission_date"], msg, what])

        return Response(content=output.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="exceptions_batch_{batch_id}.csv"'})
    finally:
        conn.close()


@router.get("/student/{student_id}/edit", response_class=HTMLResponse)
async def edit_student_form(student_id: str, request: Request, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    conn = get_db_connection()
    try:
        student = conn.execute("SELECT * FROM students WHERE id = ? AND institution_id = ?", (student_id, inst_id)).fetchone()
        if not student:
            raise HTTPException(status_code=404, detail="Student record not found.")

        programs = conn.execute("SELECT * FROM programs WHERE institution_id = ?", (inst_id,)).fetchall()
        msg, what = get_reason_display(student["reason_code"])
        student_dict = dict(student)
        student_dict.update({"apaar_display": mask_apaar_display(student["apaar_last4"]), "reason_text": msg, "what_to_do": what})

        session_id = secrets.token_hex(16)
        resp = render_template(request, "institution/edit_record.html", {
            "user": user, "student": student_dict, "programs": programs, "csrf_token": generate_csrf_token(session_id), "nav_active": "upload"
        })
        resp.set_cookie("csrf_sid", session_id, httponly=True, samesite="lax")
        return resp
    finally:
        conn.close()


@router.post("/student/{student_id}/edit")
async def save_edited_student(
    student_id: str,
    request: Request,
    full_name: str = Form(...),
    apaar_id: str = Form(""),
    program_id: str = Form(...),
    quota_type: str = Form(...),
    admission_date: str = Form(...),
    csrf_token: str = Form(...),
    user: dict = Depends(require_role(["institution"]))
):
    inst_id = get_institution_scope(user)
    if not validate_csrf_token(csrf_token, request.cookies.get("csrf_sid", "")):
        raise HTTPException(status_code=400, detail="Security validation failed.")

    conn = get_db_connection()
    try:
        student = conn.execute("SELECT * FROM students WHERE id = ? AND institution_id = ?", (student_id, inst_id)).fetchone()
        if not student:
            raise HTTPException(status_code=404)

        apaar_hmac, apaar_last4 = tokenize_apaar(apaar_id) if apaar_id.strip() else (student["apaar_hmac"], student["apaar_last4"])
        conn.execute(
            """UPDATE students SET full_name = ?, apaar_hmac = ?, apaar_last4 = ?, program_id = ?, quota_type = ?, admission_date = ?
               WHERE id = ? AND institution_id = ?""",
            (full_name.strip(), apaar_hmac, apaar_last4, program_id, quota_type, admission_date.strip(), student_id, inst_id)
        )
        conn.commit()
        return RedirectResponse(f"/institution/results/{student['batch_id']}", status_code=303)
    finally:
        conn.close()


@router.get("/history", response_class=HTMLResponse)
async def submission_history(request: Request, user: dict = Depends(require_role(["institution"]))):
    inst_id = get_institution_scope(user)
    conn = get_db_connection()
    try:
        batches = conn.execute("SELECT * FROM batches WHERE institution_id = ? ORDER BY version DESC", (inst_id,)).fetchall()
        return render_template(request, "institution/history.html", {
            "user": user, "batches": batches, "academic_year": ACADEMIC_YEAR, "nav_active": "history"
        })
    finally:
        conn.close()

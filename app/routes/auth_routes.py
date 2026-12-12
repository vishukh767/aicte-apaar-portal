import secrets
from fastapi import APIRouter, Request, Form, Response, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from app.auth import (
    get_current_user,
    verify_password,
    create_session_cookie,
    generate_csrf_token,
    validate_csrf_token,
    seed_demo_accounts
)
from app.config import SESSION_COOKIE_NAME
from app.database import get_db_connection
from app.templating import render_template

router = APIRouter()


@router.get("/auth/sign-in", response_class=HTMLResponse)
async def sign_in_page(request: Request):
    user = get_current_user(request)
    if user:
        if user["role"] == "institution":
            return RedirectResponse("/institution/my-institution", status_code=303)
        elif user["role"] == "officer":
            return RedirectResponse("/officer/inbox", status_code=303)
        elif user["role"] == "director":
            return RedirectResponse("/director/overview", status_code=303)

    session_id = secrets.token_hex(16)
    csrf_token = generate_csrf_token(session_id)
    response = render_template(
        request,
        "sign_in.html",
        {
            "user": None,
            "csrf_token": csrf_token,
            "current_lang": request.query_params.get("lang", "en"),
            "nav_active": "sign-in"
        }
    )
    response.set_cookie("csrf_sid", session_id, httponly=True, samesite="lax")
    return response


@router.post("/auth/sign-in", response_class=HTMLResponse)
async def process_sign_in(
    request: Request,
    response: Response,
    email: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...)
):
    session_id = request.cookies.get("csrf_sid", "")
    if not validate_csrf_token(csrf_token, session_id):
        new_sid = secrets.token_hex(16)
        resp = render_template(
            request,
            "sign_in.html",
            {
                "user": None,
                "csrf_token": generate_csrf_token(new_sid),
                "error_message": "Security verification failed. Please try again.",
                "submitted_email": email,
                "current_lang": "en"
            },
            status_code=400
        )
        resp.set_cookie("csrf_sid", new_sid, httponly=True, samesite="lax")
        return resp

    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT id, email, name, role, institution_id, pw_hash FROM users WHERE email = ?",
            (email.strip().lower(),)
        ).fetchone()

        if not row or not verify_password(password, row["pw_hash"]):
            new_sid = secrets.token_hex(16)
            resp = render_template(
                request,
                "sign_in.html",
                {
                    "user": None,
                    "csrf_token": generate_csrf_token(new_sid),
                    "error_message": "Invalid official email address or password.",
                    "submitted_email": email,
                    "current_lang": "en"
                },
                status_code=401
            )
            resp.set_cookie("csrf_sid", new_sid, httponly=True, samesite="lax")
            return resp

        # Session authenticated
        session_data = {
            "user_id": row["id"],
            "role": row["role"],
            "email": row["email"],
            "name": row["name"],
            "institution_id": row["institution_id"]
        }
        signed_cookie = create_session_cookie(session_data)

        target_url = "/institution/my-institution"
        if row["role"] == "officer":
            target_url = "/officer/inbox"
        elif row["role"] == "director":
            target_url = "/director/overview"

        redirect_resp = RedirectResponse(target_url, status_code=303)
        redirect_resp.set_cookie(SESSION_COOKIE_NAME, signed_cookie, httponly=True, samesite="lax")
        redirect_resp.delete_cookie("csrf_sid")
        return redirect_resp
    finally:
        conn.close()


@router.get("/auth/sign-out")
async def sign_out():
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie(SESSION_COOKIE_NAME)
    resp.delete_cookie("csrf_sid")
    return resp


@router.get("/demo", response_class=HTMLResponse)
async def demo_accounts_page(request: Request):
    seed_demo_accounts()
    from app.gateway import seed_mock_gateway
    seed_mock_gateway()
    user = get_current_user(request)
    session_id = secrets.token_hex(16)
    csrf_token = generate_csrf_token(session_id)

    response = render_template(
        request,
        "demo.html",
        {
            "user": user,
            "csrf_token": csrf_token,
            "reset_success": request.query_params.get("reset") == "1",
            "current_lang": request.query_params.get("lang", "en"),
            "nav_active": "demo"
        }
    )
    response.set_cookie("csrf_sid", session_id, httponly=True, samesite="lax")
    return response


@router.get("/demo/sample-csv")
async def demo_download_sample_csv():
    from app.config import BASE_DIR
    demo_path = BASE_DIR / "data" / "synthetic" / "apex_admissions.csv"
    if not demo_path.exists():
        raise HTTPException(status_code=404, detail="Sample CSV not found.")
    return Response(
        content=demo_path.read_text(encoding="utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="apex_admissions_demo.csv"'}
    )


@router.post("/demo/reset-for-recording")
async def demo_reset_for_recording(request: Request, csrf_token: str = Form(...)):
    session_id = request.cookies.get("csrf_sid", "")
    if not validate_csrf_token(csrf_token, session_id):
        return RedirectResponse("/demo", status_code=303)

    from app.gateway import seed_mock_gateway
    conn = get_db_connection()
    try:
        apex_batches = conn.execute("SELECT id FROM batches WHERE institution_id = 'inst_apex'").fetchall()
        for b in apex_batches:
            b_id = b["id"]
            conn.execute("DELETE FROM validation_results WHERE student_id IN (SELECT id FROM students WHERE batch_id = ?)", (b_id,))
            conn.execute("DELETE FROM duplicate_links WHERE student_id IN (SELECT id FROM students WHERE batch_id = ?) OR other_student_id IN (SELECT id FROM students WHERE batch_id = ?)", (b_id, b_id))
            conn.execute("DELETE FROM case_decisions WHERE case_id IN (SELECT id FROM cases WHERE student_id IN (SELECT id FROM students WHERE batch_id = ?))", (b_id,))
            conn.execute("DELETE FROM cases WHERE student_id IN (SELECT id FROM students WHERE batch_id = ?)", (b_id,))
            conn.execute("DELETE FROM students WHERE batch_id = ?", (b_id,))
        conn.execute("DELETE FROM batches WHERE institution_id = 'inst_apex'")
        conn.commit()
    finally:
        conn.close()

    seed_demo_accounts()
    seed_mock_gateway()
    return RedirectResponse("/demo?reset=1", status_code=303)


@router.post("/demo/switch-role")
async def demo_switch_role(request: Request, role: str = Form(...), csrf_token: str = Form(...)):
    session_id = request.cookies.get("csrf_sid", "")
    if not validate_csrf_token(csrf_token, session_id):
        return RedirectResponse("/demo", status_code=303)

    seed_demo_accounts()
    email_map = {
        "institution": ("institution@demo.aicte.gov.in", "/institution/my-institution"),
        "officer": ("officer@demo.aicte.gov.in", "/officer/inbox"),
        "director": ("director@demo.aicte.gov.in", "/director/overview")
    }

    if role not in email_map:
        return RedirectResponse("/demo", status_code=303)

    email, target_url = email_map[role]
    conn = get_db_connection()
    try:
        row = conn.execute("SELECT id, email, name, role, institution_id FROM users WHERE email = ?", (email,)).fetchone()
        if not row:
            return RedirectResponse("/demo", status_code=303)

        session_data = {
            "user_id": row["id"],
            "role": row["role"],
            "email": row["email"],
            "name": row["name"],
            "institution_id": row["institution_id"]
        }
        signed_cookie = create_session_cookie(session_data)
        redirect_resp = RedirectResponse(target_url, status_code=303)
        redirect_resp.set_cookie(SESSION_COOKIE_NAME, signed_cookie, httponly=True, samesite="lax")
        return redirect_resp
    finally:
        conn.close()

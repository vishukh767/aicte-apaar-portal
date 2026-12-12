import csv
import io
from fastapi import APIRouter, Request, Depends, HTTPException, Response
from fastapi.responses import HTMLResponse

from app.auth import require_role
from app.config import ACADEMIC_YEAR
from app.database import get_db_connection
from app.templating import render_template

router = APIRouter(prefix="/director", dependencies=[Depends(require_role(["director"]))])


@router.get("/overview", response_class=HTMLResponse)
async def director_overview(request: Request, user: dict = Depends(require_role(["director"]))):
    conn = get_db_connection()
    try:
        total_institutions = conn.execute("SELECT COUNT(*) FROM institutions").fetchone()[0]
        submitted_institutions = conn.execute(
            "SELECT COUNT(DISTINCT institution_id) FROM batches WHERE academic_year = ? AND state IN ('validated', 'complete')",
            (ACADEMIC_YEAR,)
        ).fetchone()[0]

        # Sourced exclusively from structural aggregate view v_director_overview
        ov = conn.execute("SELECT * FROM v_director_overview").fetchone()
        total_records = ov["total_admitted"] or 0
        total_exceptions = ov["exception_count"] or 0
        cleared_records = ov["valid_count"] or 0
        share_cleared = round((cleared_records / total_records * 100), 1) if total_records > 0 else 100.0

        aggregates = {
            "total_institutions": total_institutions,
            "institutions_submitted": submitted_institutions,
            "total_records": total_records,
            "total_exceptions": total_exceptions,
            "share_cleared": share_cleared
        }

        # Sourced exclusively from structural aggregate view v_director_by_state
        state_data = conn.execute("SELECT * FROM v_director_by_state ORDER BY state ASC").fetchall()
        state_rows = []
        for r in state_data:
            rec_cnt = r["total_admitted"] or 0
            exc_cnt = r["exception_count"] or 0
            share = round(((rec_cnt - exc_cnt) / rec_cnt * 100), 1) if rec_cnt > 0 else 100.0
            state_rows.append({
                "state": r["state"],
                "total_insts": r["institution_count"],
                "submitted_insts": r["institution_count"],
                "records_checked": rec_cnt,
                "exceptions": exc_cnt,
                "share_cleared": share
            })

        return render_template(
            request,
            "director/overview.html",
            {
                "user": user,
                "aggregates": aggregates,
                "state_rows": state_rows,
                "academic_year": ACADEMIC_YEAR,
                "nav_active": "overview"
            }
        )
    finally:
        conn.close()


@router.get("/by-state", response_class=HTMLResponse)
async def director_by_state(request: Request, user: dict = Depends(require_role(["director"]))):
    selected_state = request.query_params.get("state", "").strip()
    conn = get_db_connection()
    try:
        available_states = [row[0] for row in conn.execute("SELECT DISTINCT state FROM institutions ORDER BY state ASC").fetchall()]

        # Aggregate query: zero student rows or PII columns selected
        query = """
            SELECT
                i.id,
                i.name,
                i.aicte_code,
                i.state,
                COUNT(s.id) AS records_checked,
                SUM(CASE WHEN s.status LIKE 'exception_%' THEN 1 ELSE 0 END) AS exceptions
            FROM institutions i
            LEFT JOIN students s ON i.id = s.institution_id AND s.superseded = 0
        """
        params = []
        if selected_state:
            query += " WHERE i.state = ?"
            params.append(selected_state)

        query += " GROUP BY i.id, i.name, i.aicte_code, i.state ORDER BY i.name ASC"
        rows = conn.execute(query, params).fetchall()

        inst_rows = []
        for r in rows:
            rec_cnt = r["records_checked"] or 0
            exc_cnt = r["exceptions"] or 0
            share = round(((rec_cnt - exc_cnt) / rec_cnt * 100), 1) if rec_cnt > 0 else 100.0
            inst_rows.append({
                "name": r["name"],
                "aicte_code": r["aicte_code"],
                "state": r["state"],
                "records_checked": rec_cnt,
                "exceptions": exc_cnt,
                "share_cleared": share
            })

        return render_template(
            request,
            "director/by_state.html",
            {
                "user": user,
                "available_states": available_states,
                "selected_state": selected_state,
                "inst_rows": inst_rows,
                "nav_active": "by-state"
            }
        )
    finally:
        conn.close()


@router.get("/export-state-summary")
async def export_state_summary(user: dict = Depends(require_role(["director"]))):
    """Exports state-level aggregate compliance summary CSV for policy reporting (Req 9)."""
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT * FROM v_director_by_state ORDER BY state ASC").fetchall()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["State", "Institutions Count", "Total Admissions Checked", "Valid Admissions", "Exceptions Count", "Compliance Rate (%)"])
        for r in rows:
            tot = r["total_admitted"] or 0
            exc = r["exception_count"] or 0
            rate = round(((tot - exc) / tot * 100), 1) if tot > 0 else 100.0
            writer.writerow([r["state"], r["institution_count"], tot, r["valid_count"], exc, rate])
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="aicte_state_compliance_summary.csv"'}
        )
    finally:
        conn.close()

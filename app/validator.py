import csv
import re
import uuid
from datetime import datetime, date, timedelta
from typing import Dict, Any, List, Optional, Tuple

from app.database import get_db_connection
from app.crypto_apaar import tokenize_apaar
from app.gateway import lookup
from app.rules import get_active_rules

CUTOFF_REFERENCE_DATE = date(2026, 9, 30)


def parse_date(date_str: Optional[str]) -> Optional[date]:
    if not date_str:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(date_str.strip(), fmt).date()
        except ValueError:
            continue
    return None


def normalize_record(raw: Dict[str, str]) -> Dict[str, Any]:
    norm_name = re.sub(r"\s+", " ", raw.get("full_name", "").strip())
    raw_apaar = raw.get("apaar_id", "").strip().replace(" ", "").replace("-", "")
    p_name = raw.get("program_name", "").strip()
    quota = raw.get("quota_type", "general").strip().lower()
    if quota not in ("general", "tfw", "ews", "nri", "management"):
        quota = "general"
    cat = raw.get("category", "General").strip()
    norm_cat = cat.capitalize() if cat else "General"
    byear_str = raw.get("birth_year", "").strip()
    byear = int(byear_str) if byear_str.isdigit() else None
    adm_date_str = raw.get("admission_date", "").strip()
    d = parse_date(adm_date_str)
    iso_date = d.strftime("%Y-%m-%d") if d else adm_date_str

    return {
        "full_name": norm_name, "apaar_id": raw_apaar, "birth_year": byear,
        "program_name": p_name, "category": norm_cat,
        "quota_type": quota, "admission_date": iso_date
    }


def run_batch_validation(batch_id: str):
    conn = get_db_connection()
    try:
        batch = conn.execute("SELECT * FROM batches WHERE id = ?", (batch_id,)).fetchone()
        if not batch:
            raise ValueError(f"Batch {batch_id} not found.")

        inst_id = batch["institution_id"]
        csv_path = batch["storage_path"]
        programs_db = conn.execute(
            "SELECT id, name, approved_intake, supernumerary_seats FROM programs WHERE institution_id = ? AND academic_year = ?",
            (inst_id, batch["academic_year"])
        ).fetchall()
        prog_map = {p["name"].lower(): {"id": p["id"], "intake": p["approved_intake"], "supernumerary": p["supernumerary_seats"]} for p in programs_db}

        rules = get_active_rules()
        id_pattern = re.compile(rules.get("RULE_ID_FORMAT", {}).get("params", {}).get("pattern", r"^\d{12}$"))
        tfw_pct = rules.get("RULE_QUOTA_TFW", {}).get("params", {}).get("pct", 0.05)
        ews_pct = rules.get("RULE_QUOTA_EWS", {}).get("params", {}).get("pct", 0.10)
        provisional_days = rules.get("RULE_PROVISIONAL_EXPIRY", {}).get("params", {}).get("days", 30)

        conn.execute("UPDATE batches SET state = 'validating', progress_pct = 5 WHERE id = ?", (batch_id,))
        conn.commit()

        with open(csv_path, "r", encoding="utf-8-sig") as f:
            raw_rows = list(csv.DictReader(f))

        conn.execute("UPDATE batches SET row_count = ?, progress_pct = 15 WHERE id = ?", (len(raw_rows), batch_id))
        conn.commit()

        batch_upload_date = parse_date(batch["uploaded_at"][:10]) if batch["uploaded_at"] else CUTOFF_REFERENCE_DATE
        parsed_students = []
        hmac_seen_in_batch = {}
        provisional_indices = []

        # Step 2: Per-record validation & Gateway lookup
        for idx, raw in enumerate(raw_rows):
            s_id = f"stud_{uuid.uuid4().hex[:12]}"
            row_num = idx + 1
            norm = normalize_record(raw)
            p_info = prog_map.get(norm["program_name"].lower())
            p_id = p_info["id"] if p_info else None

            raw_apaar = norm["apaar_id"]
            apaar_hmac, apaar_last4 = tokenize_apaar(raw_apaar)
            status, reason_code, prov_expiry = "valid", None, None
            val_results = []

            if not norm["full_name"] or not p_info or not norm["admission_date"] or not parse_date(norm["admission_date"]):
                status, reason_code = "exception_invalid", "info_missing"
                val_results.append(("RULE_REQUIRED_FIELDS", "fail", "Required admission detail missing"))
            else:
                val_results.append(("RULE_REQUIRED_FIELDS", "pass", "Required fields present"))

            adm_d = parse_date(norm["admission_date"]) or CUTOFF_REFERENCE_DATE
            if not raw_apaar:
                provisional_indices.append(idx)
                # Expiry window anchored to batch upload reference
                prov_expiry = (batch_upload_date + timedelta(days=provisional_days)).strftime("%Y-%m-%d")
                if (CUTOFF_REFERENCE_DATE - adm_d).days > provisional_days:
                    status, reason_code = "exception_expired", "provisional_expired"
                    val_results.append(("RULE_PROVISIONAL_EXPIRY", "fail", "30-day provisional window expired"))
                else:
                    status, reason_code = "provisional", "provisional"
                    val_results.append(("RULE_PROVISIONAL_EXPIRY", "pass", "Active provisional record"))
            elif not id_pattern.match(raw_apaar):
                status, reason_code = "exception_invalid", "id_invalid"
                val_results.append(("RULE_ID_FORMAT", "fail", "APAAR format check failed"))
            else:
                val_results.append(("RULE_ID_FORMAT", "pass", "Valid APAAR format"))
                gw_res = lookup(raw_apaar)
                if not gw_res["success"]:
                    reason_code = "could_not_check"
                    val_results.append(("MOCK_GATEWAY", "not_checked", "Gateway check could not be completed"))
                elif not gw_res["exists"]:
                    status, reason_code = "exception_invalid", "id_not_found"
                    val_results.append(("MOCK_GATEWAY", "fail", "ID not registered on registry"))
                else:
                    val_results.append(("MOCK_GATEWAY", "pass", "Record verified active"))

            parsed_students.append({
                "id": s_id, "batch_id": batch_id, "institution_id": inst_id,
                "program_id": p_id, "row_number": row_num,
                "apaar_hmac": apaar_hmac, "apaar_last4": apaar_last4,
                "full_name": norm["full_name"], "birth_year": norm["birth_year"],
                "category": norm["category"], "quota_type": norm["quota_type"],
                "admission_date": norm["admission_date"], "status": status,
                "reason_code": reason_code, "provisional_expires_on": prov_expiry,
                "val_results": val_results
            })
            if apaar_hmac:
                hmac_seen_in_batch.setdefault(apaar_hmac, []).append(idx)

        # Step 3: Duplicate checks (APAAR-based and Provisional name+DOB collision)
        duplicate_links = []
        for hmac_val, indices in hmac_seen_in_batch.items():
            if not hmac_val:
                continue
            if len(indices) > 1:
                first_idx = indices[0]
                for dup_idx in indices[1:]:
                    parsed_students[dup_idx]["status"] = "exception_duplicate"
                    parsed_students[dup_idx]["reason_code"] = "duplicate_same_file"
                    duplicate_links.append((parsed_students[dup_idx]["id"], parsed_students[first_idx]["id"], "same_file"))

            other_rows = conn.execute(
                "SELECT id, institution_id FROM students WHERE apaar_hmac = ? AND institution_id != ? AND superseded = 0 AND apaar_hmac IS NOT NULL",
                (hmac_val, inst_id)
            ).fetchall()
            if other_rows:
                for idx in indices:
                    parsed_students[idx]["status"] = "exception_duplicate"
                    parsed_students[idx]["reason_code"] = "duplicate_other_college"
                    for o in other_rows:
                        duplicate_links.append((parsed_students[idx]["id"], o["id"], "other_institution"))
                        duplicate_links.append((o["id"], parsed_students[idx]["id"], "other_institution"))
                        conn.execute("UPDATE students SET status = 'exception_duplicate', reason_code = 'duplicate_other_college' WHERE id = ?", (o["id"],))

        # Provisional collision check: closes dual-enrollment loophole for students lacking APAAR
        for p_idx in provisional_indices:
            p_stud = parsed_students[p_idx]
            clean_name = p_stud["full_name"].strip().lower()
            byear = p_stud["birth_year"]
            if clean_name and byear:
                other_provs = conn.execute(
                    "SELECT id FROM students WHERE lower(trim(full_name)) = ? AND birth_year = ? AND institution_id != ? AND superseded = 0",
                    (clean_name, byear, inst_id)
                ).fetchall()
                if other_provs:
                    p_stud["status"] = "exception_duplicate"
                    p_stud["reason_code"] = "duplicate_other_college"
                    for op in other_provs:
                        duplicate_links.append((p_stud["id"], op["id"], "other_institution"))
                        duplicate_links.append((op["id"], p_stud["id"], "other_institution"))
                        conn.execute("UPDATE students SET status = 'exception_duplicate', reason_code = 'duplicate_other_college' WHERE id = ?", (op["id"],))

        # Step 4: Corrected Quota Evaluation (Supernumerary seats evaluated separately)
        students_by_prog = {}
        for s in parsed_students:
            if s["program_id"]:
                students_by_prog.setdefault(s["program_id"], []).append(s)

        for p_id, p_studs in students_by_prog.items():
            # Deterministic sorting: admission_date ASC, tie-broken by CSV row_number
            p_studs.sort(key=lambda x: (x["admission_date"], x["row_number"]))
            intake = next((p["intake"] for p in prog_map.values() if p["id"] == p_id), 60)
            tfw_cap = int(intake * tfw_pct)
            ews_cap = int(intake * ews_pct)
            nri_cap = int(intake * 0.15)

            regular_admitted, tfw_count, ews_count, nri_count = 0, 0, 0, 0
            for s in p_studs:
                if s["status"] in ("exception_duplicate", "exception_invalid"):
                    continue

                q_type = s["quota_type"]
                if q_type == "tfw":
                    tfw_count += 1
                    if tfw_count > tfw_cap:
                        s["status"], s["reason_code"] = "exception_over_limit", "quota_over_limit"
                        s["val_results"].append(("RULE_QUOTA_TFW", "fail", f"TFW seats {tfw_count} exceed supernumerary cap {tfw_cap}"))
                elif q_type == "ews":
                    ews_count += 1
                    if ews_count > ews_cap:
                        s["status"], s["reason_code"] = "exception_over_limit", "quota_over_limit"
                        s["val_results"].append(("RULE_QUOTA_EWS", "fail", f"EWS seats {ews_count} exceed supernumerary cap {ews_cap}"))
                elif q_type == "nri":
                    nri_count += 1
                    if nri_count > nri_cap:
                        s["status"], s["reason_code"] = "exception_over_limit", "quota_over_limit"
                        s["val_results"].append(("RULE_QUOTA_NRI", "fail", f"NRI seats {nri_count} exceed cap {nri_cap}"))
                else:
                    regular_admitted += 1
                    if regular_admitted > intake:
                        s["status"], s["reason_code"] = "exception_over_limit", "over_limit"
                        s["val_results"].append(("RULE_TOTAL_CAP", "fail", f"Regular admitted count {regular_admitted} exceeds approved intake {intake}"))

        # Step 5: Supersede old batch students and cases
        conn.execute(
            """
            UPDATE students SET superseded = 1
            WHERE institution_id = ? AND program_id IN (SELECT DISTINCT program_id FROM students WHERE batch_id = ?)
              AND batch_id != ? AND superseded = 0
            """,
            (inst_id, batch_id, batch_id)
        )
        conn.execute(
            """
            UPDATE cases SET state = 'superseded', closed_at = datetime('now')
            WHERE student_id IN (SELECT id FROM students WHERE institution_id = ? AND superseded = 1)
              AND state IN ('open', 'institution_action_requested')
            """,
            (inst_id,)
        )

        # Step 6: Persist students, results, cases, and duplicate links
        student_insert_tuples = [
            (
                s["id"], s["batch_id"], s["institution_id"], s["program_id"], s["row_number"],
                s["apaar_hmac"], s["apaar_last4"], s["full_name"], s["birth_year"],
                s["category"], s["quota_type"], s["admission_date"], s["status"],
                s["reason_code"], s["provisional_expires_on"], 0
            )
            for s in parsed_students
        ]
        conn.executemany(
            """
            INSERT INTO students (
                id, batch_id, institution_id, program_id, row_number, apaar_hmac, apaar_last4,
                full_name, birth_year, category, quota_type, admission_date, status,
                reason_code, provisional_expires_on, superseded
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            student_insert_tuples
        )

        vr_tuples, case_tuples = [], []
        for s in parsed_students:
            for rule_code, outcome, detail in s["val_results"]:
                vr_tuples.append((s["id"], rule_code, outcome, detail))
            if s["status"].startswith("exception_"):
                ref_no = f"CASE-{uuid.uuid4().hex[:8].upper()}"
                case_tuples.append((f"case_{uuid.uuid4().hex[:12]}", s["id"], s["reason_code"], "open", ref_no))

        if vr_tuples:
            conn.executemany("INSERT INTO validation_results (student_id, rule_code, outcome, detail) VALUES (?, ?, ?, ?)", vr_tuples)
        if case_tuples:
            conn.executemany("INSERT INTO cases (id, student_id, case_type, state, reference_no) VALUES (?, ?, ?, ?, ?)", case_tuples)
        if duplicate_links:
            conn.executemany("INSERT INTO duplicate_links (student_id, other_student_id, kind) VALUES (?, ?, ?)", duplicate_links)

        conn.execute("UPDATE batches SET state = 'validated', progress_pct = 100, finished_at = datetime('now') WHERE id = ?", (batch_id,))
        conn.commit()
        return {"total": len(raw_rows), "students": len(parsed_students)}
    finally:
        conn.close()

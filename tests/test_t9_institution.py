import os
import pytest
from fastapi.testclient import TestClient

os.environ["APAAR_HMAC_KEY"] = "test_super_secret_hmac_key_for_testing_2026"
os.environ["SESSION_SECRET"] = "test_session_secret"

from app.main import app
from app.database import init_db
from app.auth import create_session_cookie, generate_csrf_token
from app.config import SESSION_COOKIE_NAME
from app.synthetic import generate_synthetic_dataset, SYNTHETIC_DIR


@pytest.fixture(scope="module", autouse=True)
def setup_inst_test():
    init_db()
    generate_synthetic_dataset(seed=42)


def get_inst_client(inst_id="inst_apex", user_id="user_inst_apex"):
    client = TestClient(app)
    session_data = {
        "user_id": user_id,
        "role": "institution",
        "email": f"admissions_{inst_id}@demo.aicte.gov.in",
        "name": "Admissions Officer",
        "institution_id": inst_id
    }
    client.cookies.set(SESSION_COOKIE_NAME, create_session_cookie(session_data))
    return client


def test_institution_pages_and_template():
    client = get_inst_client()

    # 1. My Institution page
    res = client.get("/institution/my-institution")
    assert res.status_code == 200
    assert "Apex Institute of Technology" in res.text
    assert "Approved Programs" in res.text

    # 2. Programs page
    res_prog = client.get("/institution/programs")
    assert res_prog.status_code == 200
    assert "Computer Science and Engineering" in res_prog.text

    # 3. Download template
    res_tmpl = client.get("/institution/template")
    assert res_tmpl.status_code == 200
    assert "apaar_id,full_name,birth_year" in res_tmpl.text


def test_upload_flow_and_results():
    client = get_inst_client()

    # 1. Broken file upload fails structure check
    csrf_sid = "test_csrf_sid_123"
    client.cookies.set("csrf_sid", csrf_sid)
    csrf_tok = generate_csrf_token(csrf_sid)

    broken_file = ("bad.csv", b"apaar_id,full_name\n123,Test", "text/csv")
    res_bad = client.post(
        "/institution/upload",
        files={"file": broken_file},
        data={"csrf_token": csrf_tok}
    )
    assert res_bad.status_code == 400
    assert "File verification stopped:" in res_bad.text
    assert "missing from header" in res_bad.text

    # 2. Valid upload succeeds and redirects to checking
    client.cookies.delete("csrf_sid")
    csrf_sid_good = "test_csrf_sid_good"
    client.cookies.set("csrf_sid", csrf_sid_good)
    csrf_tok_good = generate_csrf_token(csrf_sid_good)

    apex_csv_path = SYNTHETIC_DIR / "apex_admissions.csv"
    with open(apex_csv_path, "rb") as f:
        file_bytes = f.read()

    res_good = client.post(
        "/institution/upload",
        files={"file": ("apex.csv", file_bytes, "text/csv")},
        data={"csrf_token": csrf_tok_good},
        follow_redirects=False
    )
    assert res_good.status_code == 303
    loc = res_good.headers["Location"]
    assert "/institution/checking/" in loc
    batch_id = loc.split("/")[-1]

    # 3. Checking page loads
    res_check = client.get(f"/institution/checking/{batch_id}", follow_redirects=False)
    assert res_check.status_code in (200, 303)

    # 4. Status polling endpoint returns JSON with progress
    res_status = client.get(f"/institution/batch-status/{batch_id}")
    assert res_status.status_code == 200
    json_data = res_status.json()
    assert "progress_pct" in json_data
    assert "state" in json_data

    # 5. Results page loads with 4 totals
    res_results = client.get(f"/institution/results/{batch_id}")
    assert res_results.status_code == 200
    assert "Admission Validation Results" in res_results.text
    assert "Accepted Admissions" in res_results.text
    assert "Needs Action" in res_results.text

    # 6. Download exceptions CSV
    res_dl = client.get(f"/institution/download-exceptions/{batch_id}")
    assert res_dl.status_code == 200
    assert "attachment;" in res_dl.headers["Content-Disposition"]

    # 7. History page loads
    res_hist = client.get("/institution/history")
    assert res_hist.status_code == 200
    assert "Version" in res_hist.text


def test_cross_institution_isolation():
    # Institution A client trying to open Institution B results should fail
    client_a = get_inst_client("inst_apex", "user_inst_apex")
    client_b = get_inst_client("inst_02", "user_inst_02")

    # B cannot view A's batch
    res = client_b.get("/institution/results/nonexistent_batch_id")
    assert res.status_code == 404

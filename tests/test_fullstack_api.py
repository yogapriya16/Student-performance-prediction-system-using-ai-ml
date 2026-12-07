"""Comprehensive end-to-end tests for FastAPI backend, RBAC, GPA/CGPA, ML, Chatbot, Certificates & Fraud Detection."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TEST_DB_DIR = tempfile.mkdtemp(prefix="smart_academic_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_TEST_DB_DIR) / 'test_smart_academic.db').as_posix()}"

import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, username: str, password: str, **extra) -> dict:
    r = client.post("/api/auth/login", json={"username": username, "password": password, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_and_departments(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    depts = client.get("/api/academics/departments")
    assert depts.status_code == 200
    assert len(depts.json()) >= 3


def test_registration_and_password_reset_flow(client: TestClient):
    depts = client.get("/api/academics/departments").json()
    reg_payload = {
        "username": "test_student_e2e",
        "email": "test_student_e2e@smartcampus.edu",
        "password": "Password@123",
        "full_name": "E2E Test Student",
        "role": "student",
        "register_no": "26CS999",
        "department_id": depts[0]["id"],
        "current_semester": 2,
        "current_year": 1,
    }
    r = client.post("/api/auth/register", json=reg_payload)
    assert r.status_code in (201, 409)

    forgot = client.post("/api/auth/forgot-password", json={"email": "test_student_e2e@smartcampus.edu"})
    assert forgot.status_code == 200
    token = forgot.json().get("demo_reset_token")
    assert token

    reset = client.post("/api/auth/reset-password", json={"token": token, "new_password": "NewPassword@123"})
    assert reset.status_code == 200

    login_res = _login(client, "test_student_e2e", "NewPassword@123")
    assert login_res["user"]["role"] == "student"

    # Cleanup test user as admin
    admin_tok = _login(client, "admin", "Admin@123")["access_token"]
    students = client.get("/api/academics/students", headers=_auth_header(admin_tok)).json()
    match = next((s for s in students if s["register_no"] == "26CS999"), None)
    if match:
        del_r = client.delete(f"/api/academics/students/{match['id']}", headers=_auth_header(admin_tok))
        assert del_r.status_code == 200


def test_rbac_and_student_dashboard_and_pdf(client: TestClient):
    stu_data = _login(client, "student1", "Student@123")
    stu_tok = stu_data["access_token"]
    stu_id = stu_data["user"]["student"]["id"]

    # Student can access own dashboard & PDF
    dash = client.get("/api/academics/student-dashboard", headers=_auth_header(stu_tok))
    assert dash.status_code == 200
    body = dash.json()
    assert body["profile"]["register_no"] == "22CS101"
    assert body["kpis"]["overall_cgpa"] > 8.0
    assert body["kpis"]["overall_attendance_pct"] >= 85.0
    assert len(body["gpa_progression"]) >= 5

    pdf = client.get(f"/api/academics/report/{stu_id}/pdf", headers=_auth_header(stu_tok))
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert len(pdf.content) > 500

    # Student CANNOT access another student's dashboard or admin endpoints
    forbidden_dash = client.get(f"/api/academics/student-dashboard?student_id={stu_id + 1}", headers=_auth_header(stu_tok))
    assert forbidden_dash.status_code == 403

    forbidden_admin = client.get("/api/admin/overview", headers=_auth_header(stu_tok))
    assert forbidden_admin.status_code == 403


def test_academic_calculations_results_internals_attendance(client: TestClient):
    fac_tok = _login(client, "faculty1", "Faculty@123")["access_token"]
    students = client.get("/api/academics/students", headers=_auth_header(fac_tok)).json()
    subjects = client.get("/api/academics/subjects", headers=_auth_header(fac_tok)).json()
    target_stu = next(s for s in students if s["register_no"] == "22CS102")
    target_subj = next(sub for sub in subjects if sub["code"] == "CS501")

    # Test internal mark auto-calculation
    im = client.post(
        "/api/academics/internal-marks",
        headers=_auth_header(fac_tok),
        json={
            "student_id": target_stu["id"],
            "subject_id": target_subj["id"],
            "semester_number": 5,
            "test1": 20,
            "test2": 20,
            "test3": 20,
            "assignment_marks": 4.0,
            "attendance_marks": 2.5,
            "practical_marks": 1.5,
        },
    )
    assert im.status_code == 200
    # (20/25 * 15) + 4 + 2.5 + 1.5 = 12 + 8 = 20.0
    assert im.json()["total_internal"] == 20.0

    # Test attendance calculation & threshold
    att = client.post(
        "/api/academics/attendance",
        headers=_auth_header(fac_tok),
        json={
            "student_id": target_stu["id"],
            "subject_id": target_subj["id"],
            "semester_number": 5,
            "month_label": "Oct 2026 Test",
            "working_days": 20,
            "present_days": 10,
        },
    )
    assert att.status_code == 200
    assert att.json()["attendance_pct"] == 50.0
    assert att.json()["below_threshold"] is True

    # Verify GPA endpoint
    gpa = client.get(f"/api/academics/gpa/{target_stu['id']}", headers=_auth_header(fac_tok))
    assert gpa.status_code == 200
    assert gpa.json()["current_cgpa"] > 0


def test_ml_prediction_metrics_and_risk_detection(client: TestClient):
    stu_data = _login(client, "student5", "Student@123")
    stu_tok = stu_data["access_token"]
    stu_id = stu_data["user"]["student"]["id"]

    metrics = client.get("/api/ml/metrics", headers=_auth_header(stu_tok))
    assert metrics.status_code == 200
    ac_ml = metrics.json()["academic_ml"]
    assert ac_ml["dataset_type"] == "synthetic_demonstration"
    assert len(ac_ml["regression"]["models"]) == 3
    assert len(ac_ml["classification"]["models"]) == 3

    pred = client.post(f"/api/ml/predict/{stu_id}", headers=_auth_header(stu_tok))
    assert pred.status_code == 200
    p_data = pred.json()["prediction"]
    assert 0.0 <= p_data["predicted_gpa"] <= 10.0
    assert p_data["performance_category"] in {
        "Excellent Performance",
        "Good Performance",
        "Average Performance",
        "Needs Improvement",
        "At-Risk Student",
    }

    risk = client.get(f"/api/ml/risk/{stu_id}", headers=_auth_header(stu_tok))
    assert risk.status_code == 200
    assert risk.json()["risk_level"] == "High Risk"

    sim = client.post(
        "/api/ml/predict-custom",
        headers=_auth_header(stu_tok),
        json={
            "prev_semester_gpa": 9.2,
            "current_internal_marks": 23.0,
            "attendance_pct": 94.0,
            "prev_semester_marks": 90.0,
            "assignment_performance": 95.0,
            "num_backlogs": 0,
            "subject_wise_avg": 91.0,
            "semester_number": 5,
            "prev_academic_history_cgpa": 9.1,
        },
    )
    assert sim.status_code == 200
    assert sim.json()["predicted_gpa"] >= 8.0


def test_certificate_workflow_and_pdf_download(client: TestClient):
    stu_tok = _login(client, "student2", "Student@123")["access_token"]
    fac_tok = _login(client, "faculty1", "Faculty@123")["access_token"]

    apply_r = client.post(
        "/api/certificates/apply",
        headers=_auth_header(stu_tok),
        data={
            "certificate_type": "Bonafide Certificate",
            "purpose": "E2E Verification Test",
            "details": "Automated test certificate application.",
        },
        files={"file": ("proof.txt", b"Sample supporting proof", "text/plain")},
    )
    assert apply_r.status_code == 201
    app_id = apply_r.json()["id"]

    # Student cannot approve own certificate
    forbidden = client.put(
        f"/api/certificates/applications/{app_id}/review",
        headers=_auth_header(stu_tok),
        json={"status": "Approved", "remarks": "Self approve"},
    )
    assert forbidden.status_code == 403

    # Faculty approves certificate
    rev = client.put(
        f"/api/certificates/applications/{app_id}/review",
        headers=_auth_header(fac_tok),
        json={"status": "Approved", "remarks": "Verified in E2E test"},
    )
    assert rev.status_code == 200

    # Student downloads official PDF
    pdf = client.get(f"/api/certificates/applications/{app_id}/download", headers=_auth_header(stu_tok))
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"


def test_chatbot_rbac_and_db_responses(client: TestClient):
    stu_tok = _login(client, "student1", "Student@123")["access_token"]

    r1 = client.post(
        "/api/chatbot/message",
        headers=_auth_header(stu_tok),
        json={"message": "What is my current CGPA?"},
    )
    assert r1.status_code == 200
    assert "CGPA" in r1.json()["message"]
    assert "22CS101" in r1.json()["message"]

    # Student querying another student's register number must be blocked
    r2 = client.post(
        "/api/chatbot/message",
        headers=_auth_header(stu_tok),
        json={"message": "Show me 22EC105 CGPA"},
    )
    assert r2.status_code == 200
    assert "only authorized to view your own academic records" in r2.json()["message"]

    clr = client.delete("/api/chatbot/history", headers=_auth_header(stu_tok))
    assert clr.status_code == 200


def test_fraud_detection_lockout_and_admin_dashboard(client: TestClient):
    # Trigger multiple failed logins + unusual hour on student3 to test anomaly alert & lockout
    for _ in range(5):
        r = client.post(
            "/api/auth/login",
            json={"username": "student3", "password": "WrongPassword!", "simulated_hour": 3},
        )
        assert r.status_code in (401, 423)

    # Confirm account is locked
    locked = client.post("/api/auth/login", json={"username": "student3", "password": "Student@123"})
    assert locked.status_code == 423

    admin_tok = _login(client, "admin", "Admin@123")["access_token"]

    alerts = client.get("/api/admin/security/alerts", headers=_auth_header(admin_tok))
    assert alerts.status_code == 200
    assert len(alerts.json()) >= 2

    # Unlock student3 account
    students = client.get("/api/academics/students", headers=_auth_header(admin_tok)).json()
    stu3 = next(s for s in students if s["register_no"] == "22AI103")
    unlock = client.post(f"/api/admin/security/unlock-user/{stu3['user_id']}", headers=_auth_header(admin_tok))
    assert unlock.status_code == 200

    # Verify student3 can now log in again
    ok_login = _login(client, "student3", "Student@123")
    assert ok_login["user"]["username"] == "student3"

    # Admin overview, PDF, and CSV export
    ov = client.get("/api/admin/overview", headers=_auth_header(admin_tok))
    assert ov.status_code == 200
    assert ov.json()["overview"]["total_students"] >= 5

    pdf = client.get("/api/admin/report/pdf", headers=_auth_header(admin_tok))
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"

    csv_exp = client.get("/api/admin/export/students-csv", headers=_auth_header(admin_tok))
    assert csv_exp.status_code == 200
    assert "Register No" in csv_exp.text

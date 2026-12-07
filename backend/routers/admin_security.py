"""Administrator Dashboard, Faculty Management, Fraud/Security Anomaly Monitoring & Exports."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from backend.academic_calc import analyze_academic_risk
from backend.database import get_db
from backend.models import (
    Attendance,
    CertificateApplication,
    Department,
    Faculty,
    GPARecord,
    LoginHistory,
    SecurityAlert,
    Student,
    User,
)
from backend.pdf_reports import generate_admin_report_pdf
from backend.security import require_roles
from backend.seed import hash_password
from src.academic_ml import ensure_academic_models_ready

router = APIRouter(prefix="/api/admin", tags=["Admin & Security"])


class FacultyCreatePayload(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(default="Faculty@123", min_length=6)
    full_name: str = Field(..., min_length=2, max_length=120)
    employee_id: str = Field(..., min_length=3, max_length=32)
    department_id: int
    designation: str = Field(default="Assistant Professor")
    specialization: str | None = None
    phone: str | None = None


class FacultyUpdatePayload(BaseModel):
    full_name: str | None = None
    department_id: int | None = None
    designation: str | None = None
    specialization: str | None = None
    phone: str | None = None


class AlertReviewPayload(BaseModel):
    status: str = Field(...)
    review_notes: str | None = None


def _compute_admin_analytics(db: Session) -> dict:
    students = db.query(Student).all()
    faculty_count = db.query(Faculty).count()
    depts = db.query(Department).order_by(Department.code).all()
    total_certs = db.query(CertificateApplication).count()
    pending_certs = (
        db.query(CertificateApplication)
        .filter(CertificateApplication.status.in_(["Pending", "Under Review"]))
        .count()
    )
    suspicious_logins = db.query(LoginHistory).filter(LoginHistory.is_suspicious.is_(True)).count()
    open_alerts = db.query(SecurityAlert).filter(SecurityAlert.status.in_(["Open", "Under Review"])).count()

    cgpa_values: list[float] = []
    att_values: list[float] = []
    risk_dist = {"Low Risk": 0, "Medium Risk": 0, "High Risk": 0}
    dept_buckets: dict[int, dict] = {
        d.id: {"code": d.code, "name": d.name, "student_count": 0, "cgpas": [], "atts": []}
        for d in depts
    }

    for st in students:
        gpa_rec = (
            db.query(GPARecord)
            .filter(GPARecord.student_id == st.id)
            .order_by(GPARecord.semester_number.desc())
            .first()
        )
        cgpa = gpa_rec.cgpa if gpa_rec else 0.0
        if gpa_rec:
            cgpa_values.append(cgpa)

        att_rows = db.query(Attendance).filter(Attendance.student_id == st.id).all()
        tw = sum(a.working_days for a in att_rows)
        tp = sum(a.present_days for a in att_rows)
        att_pct = round((tp / tw) * 100.0, 2) if tw > 0 else 0.0
        if tw > 0:
            att_values.append(att_pct)

        risk = analyze_academic_risk(db, st.id)
        risk_dist[risk["risk_level"]] = risk_dist.get(risk["risk_level"], 0) + 1

        if st.department_id in dept_buckets:
            dept_buckets[st.department_id]["student_count"] += 1
            if gpa_rec:
                dept_buckets[st.department_id]["cgpas"].append(cgpa)
            if tw > 0:
                dept_buckets[st.department_id]["atts"].append(att_pct)

    dept_stats = []
    for bucket in dept_buckets.values():
        c_list = bucket["cgpas"]
        a_list = bucket["atts"]
        dept_stats.append({
            "code": bucket["code"],
            "name": bucket["name"],
            "student_count": bucket["student_count"],
            "avg_cgpa": round(sum(c_list) / len(c_list), 2) if c_list else 0.0,
            "avg_attendance": round(sum(a_list) / len(a_list), 2) if a_list else 0.0,
        })

    # Semester-wise average GPA across institution
    sem_rows = db.query(GPARecord).order_by(GPARecord.semester_number).all()
    sem_map: dict[int, list[float]] = {}
    for g in sem_rows:
        sem_map.setdefault(g.semester_number, []).append(g.gpa)
    semester_trend = [
        {"semester": f"Sem {s}", "avg_gpa": round(sum(vals) / len(vals), 2)}
        for s, vals in sorted(sem_map.items())
    ]

    ml_metrics = ensure_academic_models_ready()
    best_reg = ml_metrics["regression"]["models"][0]
    best_cls = ml_metrics["classification"]["models"][0]

    overview = {
        "total_students": len(students),
        "total_faculty": faculty_count,
        "total_departments": len(depts),
        "total_certificates": total_certs,
        "pending_certificates": pending_certs,
        "average_cgpa": round(sum(cgpa_values) / len(cgpa_values), 2) if cgpa_values else 0.0,
        "average_attendance": round(sum(att_values) / len(att_values), 2) if att_values else 0.0,
        "high_risk_students": risk_dist.get("High Risk", 0),
        "suspicious_logins": suspicious_logins,
        "open_security_alerts": open_alerts,
        "ml_best_regressor": ml_metrics["regression"]["best_model"],
        "ml_best_r2": best_reg["r2_score"],
        "ml_best_classifier": ml_metrics["classification"]["best_model"],
        "ml_best_accuracy": best_cls["accuracy"],
    }
    return {
        "overview": overview,
        "department_stats": dept_stats,
        "risk_distribution": risk_dist,
        "semester_trend": semester_trend,
    }


@router.get("/overview")
def admin_overview(
    current_user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    return _compute_admin_analytics(db)


@router.get("/faculty")
def list_faculty(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Faculty, User, Department)
        .join(User, Faculty.user_id == User.id)
        .join(Department, Faculty.department_id == Department.id)
        .order_by(Faculty.employee_id)
        .all()
    )
    return [
        {
            "id": f.id,
            "user_id": u.id,
            "employee_id": f.employee_id,
            "username": u.username,
            "email": u.email,
            "full_name": u.full_name,
            "department_id": d.id,
            "department_code": d.code,
            "department_name": d.name,
            "designation": f.designation,
            "specialization": f.specialization,
            "phone": f.phone,
        }
        for f, u, d in rows
    ]


@router.post("/faculty", status_code=status.HTTP_201_CREATED)
def create_faculty(
    req: FacultyCreatePayload,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(User).filter((User.username == req.username) | (User.email == req.email.lower())).first():
        raise HTTPException(status_code=409, detail="Username or email already exists.")
    if db.query(Faculty).filter(Faculty.employee_id == req.employee_id.upper()).first():
        raise HTTPException(status_code=409, detail="Employee ID already exists.")

    user = User(
        username=req.username.strip(),
        email=req.email.lower().strip(),
        password_hash=hash_password(req.password),
        role="faculty",
        full_name=req.full_name.strip(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    fac = Faculty(
        user_id=user.id,
        employee_id=req.employee_id.strip().upper(),
        department_id=req.department_id,
        designation=req.designation,
        specialization=req.specialization,
        phone=req.phone,
    )
    db.add(fac)
    db.commit()
    db.refresh(fac)
    return {"message": "Faculty created.", "id": fac.id, "employee_id": fac.employee_id}


@router.put("/faculty/{faculty_id}")
def update_faculty(
    faculty_id: int,
    req: FacultyUpdatePayload,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    fac = db.query(Faculty).filter(Faculty.id == faculty_id).first()
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty not found.")
    user = db.query(User).filter(User.id == fac.user_id).first()
    if req.full_name and user:
        user.full_name = req.full_name.strip()
    if req.department_id is not None:
        fac.department_id = req.department_id
    if req.designation is not None:
        fac.designation = req.designation
    if req.specialization is not None:
        fac.specialization = req.specialization
    if req.phone is not None:
        fac.phone = req.phone
    db.commit()
    return {"message": "Faculty updated."}


@router.delete("/faculty/{faculty_id}")
def delete_faculty(
    faculty_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    fac = db.query(Faculty).filter(Faculty.id == faculty_id).first()
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty not found.")
    user = db.query(User).filter(User.id == fac.user_id).first()
    if user:
        db.delete(user)
    else:
        db.delete(fac)
    db.commit()
    return {"message": "Faculty deleted."}


@router.get("/security/logins")
def list_all_logins(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(LoginHistory).order_by(LoginHistory.created_at.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "username_attempted": r.username_attempted,
            "success": r.success,
            "failure_reason": r.failure_reason,
            "ip_address": r.ip_address,
            "device_type": r.device_type,
            "browser": r.browser,
            "os_name": r.os_name,
            "location_label": r.location_label,
            "login_hour": r.login_hour,
            "risk_score": r.risk_score,
            "is_suspicious": r.is_suspicious,
            "is_active_session": r.is_active_session,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/security/alerts")
def list_security_alerts(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(SecurityAlert).order_by(SecurityAlert.created_at.desc()).all()
    out = []
    for a in rows:
        user = db.query(User).filter(User.id == a.user_id).first() if a.user_id else None
        lh = db.query(LoginHistory).filter(LoginHistory.id == a.login_history_id).first() if a.login_history_id else None
        reasons = []
        if a.anomaly_reasons_json:
            try:
                reasons = json.loads(a.anomaly_reasons_json)
            except Exception:
                reasons = []
        out.append({
            "id": a.id,
            "user_id": a.user_id,
            "username": user.username if user else (lh.username_attempted if lh else "Unknown"),
            "user_locked": user.is_locked if user else False,
            "alert_type": a.alert_type,
            "severity": a.severity,
            "description": a.description,
            "anomaly_reasons": reasons,
            "status": a.status,
            "review_notes": a.review_notes,
            "ip_address": lh.ip_address if lh else None,
            "risk_score": lh.risk_score if lh else None,
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
        })
    return out


@router.put("/security/alerts/{alert_id}")
def review_security_alert(
    alert_id: int,
    req: AlertReviewPayload,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if req.status not in {"Open", "Under Review", "Resolved", "Dismissed"}:
        raise HTTPException(status_code=400, detail="Invalid alert status.")
    alert = db.query(SecurityAlert).filter(SecurityAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Security alert not found.")
    alert.status = req.status
    alert.review_notes = req.review_notes
    alert.reviewed_by = current_user.id
    if req.status in {"Resolved", "Dismissed"}:
        alert.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": f"Security alert updated to {alert.status}."}


@router.post("/security/unlock-user/{user_id}")
def unlock_user_account(
    user_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.is_locked = False
    user.locked_until = None
    user.failed_login_attempts = 0
    db.commit()
    return {"message": f"Account '{user.username}' unlocked."}


@router.get("/report/pdf")
def download_admin_pdf_report(
    current_user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    analytics = _compute_admin_analytics(db)
    pdf_bytes = generate_admin_report_pdf(
        analytics["overview"],
        analytics["department_stats"],
        analytics["risk_distribution"],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="institutional_analytics_report.pdf"'},
    )


@router.get("/export/students-csv")
def export_students_csv(
    current_user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    students = db.query(Student).order_by(Student.register_no).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Register No", "Full Name", "Department", "Year", "Semester", "CGPA", "Attendance %", "Backlogs", "Risk Level"])

    for st in students:
        u = db.query(User).filter(User.id == st.user_id).first()
        d = db.query(Department).filter(Department.id == st.department_id).first()
        g = db.query(GPARecord).filter(GPARecord.student_id == st.id).order_by(GPARecord.semester_number.desc()).first()
        risk = analyze_academic_risk(db, st.id)
        writer.writerow([
            st.register_no,
            u.full_name if u else "",
            d.code if d else "",
            st.current_year,
            st.current_semester,
            g.cgpa if g else 0.0,
            risk["overall_attendance_pct"],
            risk["backlogs"],
            risk["risk_level"],
        ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="students_academic_export.csv"'},
    )

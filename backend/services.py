"""Shared academic summary & ML feature extraction helpers for dashboards, chatbot, and reports."""

from __future__ import annotations

import json
from sqlalchemy.orm import Session

from backend.academic_calc import analyze_academic_risk, get_attendance_rule
from backend.models import (
    Attendance,
    CertificateApplication,
    Department,
    GPARecord,
    InternalMark,
    MLPrediction,
    SemesterResult,
    Student,
    Subject,
    User,
)
from src.academic_ml import predict_academic_student


def serialize_student_profile(db: Session, student: Student) -> dict:
    user = db.query(User).filter(User.id == student.user_id).first()
    dept = db.query(Department).filter(Department.id == student.department_id).first()
    return {
        "id": student.id,
        "user_id": student.user_id,
        "register_no": student.register_no,
        "full_name": user.full_name if user else "",
        "username": user.username if user else "",
        "email": user.email if user else "",
        "avatar_url": user.avatar_url if user else None,
        "department_id": student.department_id,
        "department_code": dept.code if dept else "",
        "department_name": dept.name if dept else "",
        "admission_year": student.admission_year,
        "current_year": student.current_year,
        "current_semester": student.current_semester,
        "section": student.section,
        "phone": student.phone,
        "guardian_name": student.guardian_name,
        "study_hours_weekly": student.study_hours_weekly,
        "backlogs_count": student.backlogs_count,
    }


def build_student_ml_features(db: Session, student: Student) -> dict:
    """Extract the 9 ML model features strictly from the student's database records."""
    gpa_rows = (
        db.query(GPARecord)
        .filter(GPARecord.student_id == student.id)
        .order_by(GPARecord.semester_number)
        .all()
    )
    int_rows = db.query(InternalMark).filter(InternalMark.student_id == student.id).all()
    att_rows = db.query(Attendance).filter(Attendance.student_id == student.id).all()
    res_rows = db.query(SemesterResult).filter(SemesterResult.student_id == student.id).all()

    if len(gpa_rows) >= 2:
        prev_gpa = float(gpa_rows[-2].gpa)
        prev_sem_marks = float(gpa_rows[-2].percentage)
        prev_cgpa = float(gpa_rows[-2].cgpa)
    elif len(gpa_rows) == 1:
        prev_gpa = float(gpa_rows[0].gpa)
        prev_sem_marks = float(gpa_rows[0].percentage)
        prev_cgpa = float(gpa_rows[0].cgpa)
    else:
        prev_gpa = 6.5
        prev_sem_marks = 65.0
        prev_cgpa = 6.5

    curr_ints = [i for i in int_rows if i.semester_number == student.current_semester] or int_rows
    avg_internal = (sum(i.total_internal for i in curr_ints) / len(curr_ints)) if curr_ints else 15.0
    assign_perf = (
        (sum(i.assignment_marks for i in curr_ints) / len(curr_ints)) / 5.0 * 100.0
        if curr_ints
        else 70.0
    )

    total_w = sum(a.working_days for a in att_rows)
    total_p = sum(a.present_days for a in att_rows)
    att_pct = (total_p / total_w) * 100.0 if total_w > 0 else 80.0

    subj_avg = (sum(r.total_marks for r in res_rows) / len(res_rows)) if res_rows else (avg_internal / 25.0 * 100.0)
    backlogs = sum(1 for r in res_rows if r.pass_status == "Fail")

    return {
        "prev_semester_gpa": round(prev_gpa, 2),
        "current_internal_marks": round(avg_internal, 2),
        "attendance_pct": round(att_pct, 2),
        "prev_semester_marks": round(prev_sem_marks, 2),
        "assignment_performance": round(min(max(assign_perf, 0.0), 100.0), 2),
        "num_backlogs": int(backlogs),
        "subject_wise_avg": round(subj_avg, 2),
        "semester_number": int(student.current_semester),
        "prev_academic_history_cgpa": round(prev_cgpa, 2),
    }


def run_and_store_student_prediction(db: Session, student: Student, custom_features: dict | None = None) -> dict:
    """Compute ML prediction using trained pipelines and persist snapshot in ml_predictions."""
    features = custom_features if custom_features else build_student_ml_features(db, student)
    pred = predict_academic_student(features)

    # Persist latest prediction only when running from student's actual DB record
    if custom_features is None:
        record = MLPrediction(
            student_id=student.id,
            semester_number=int(features["semester_number"]),
            model_name=pred["model_used"],
            predicted_gpa=pred["predicted_gpa"],
            expected_gpa_min=pred["expected_gpa_range"][0],
            expected_gpa_max=pred["expected_gpa_range"][1],
            predicted_percentage=pred["predicted_percentage"],
            performance_category=pred["performance_category"],
            risk_level=pred["academic_risk_level"],
            confidence_score=pred["confidence_score"],
            feature_snapshot_json=json.dumps(pred["features"]),
            recommendations_json=json.dumps(pred["improvement_recommendations"]),
        )
        db.add(record)
        db.commit()

    return pred


def get_full_student_dashboard_data(db: Session, student: Student) -> dict:
    """Assemble complete DB-backed student dashboard payload."""
    profile = serialize_student_profile(db, student)
    att_rule = get_attendance_rule(db)
    min_att = float(att_rule.get("minimum_percentage", 75.0))

    gpa_rows = (
        db.query(GPARecord)
        .filter(GPARecord.student_id == student.id)
        .order_by(GPARecord.semester_number)
        .all()
    )
    gpa_list = [
        {
            "semester_number": g.semester_number,
            "total_credits": g.total_credits,
            "earned_credits": g.earned_credits,
            "gpa": g.gpa,
            "cgpa": g.cgpa,
            "percentage": g.percentage,
            "backlogs_in_sem": g.backlogs_in_sem,
        }
        for g in gpa_rows
    ]

    results_q = (
        db.query(SemesterResult, Subject)
        .join(Subject, SemesterResult.subject_id == Subject.id)
        .filter(SemesterResult.student_id == student.id)
        .order_by(SemesterResult.semester_number, Subject.code)
        .all()
    )
    results_list = [
        {
            "id": r.id,
            "semester_number": r.semester_number,
            "subject_id": s.id,
            "subject_code": s.code,
            "subject_name": s.name,
            "internal_marks": r.internal_marks,
            "external_marks": r.external_marks,
            "total_marks": r.total_marks,
            "grade": r.grade,
            "grade_point": r.grade_point,
            "credits": r.credits,
            "pass_status": r.pass_status,
            "academic_year": r.academic_year,
        }
        for r, s in results_q
    ]

    internals_q = (
        db.query(InternalMark, Subject)
        .join(Subject, InternalMark.subject_id == Subject.id)
        .filter(InternalMark.student_id == student.id)
        .order_by(InternalMark.semester_number, Subject.code)
        .all()
    )
    internals_list = [
        {
            "id": im.id,
            "semester_number": im.semester_number,
            "subject_id": s.id,
            "subject_code": s.code,
            "subject_name": s.name,
            "test1": im.test1,
            "test2": im.test2,
            "test3": im.test3,
            "assignment_marks": im.assignment_marks,
            "attendance_marks": im.attendance_marks,
            "practical_marks": im.practical_marks,
            "total_internal": im.total_internal,
        }
        for im, s in internals_q
    ]

    att_q = (
        db.query(Attendance, Subject)
        .join(Subject, Attendance.subject_id == Subject.id)
        .filter(Attendance.student_id == student.id)
        .order_by(Attendance.semester_number, Subject.code)
        .all()
    )
    att_list = [
        {
            "id": a.id,
            "semester_number": a.semester_number,
            "subject_id": s.id,
            "subject_code": s.code,
            "subject_name": s.name,
            "month_label": a.month_label,
            "working_days": a.working_days,
            "present_days": a.present_days,
            "absent_days": a.absent_days,
            "attendance_pct": a.attendance_pct,
            "below_threshold": a.attendance_pct < min_att,
        }
        for a, s in att_q
    ]

    certs_count = db.query(CertificateApplication).filter(CertificateApplication.student_id == student.id).count()
    approved_certs = (
        db.query(CertificateApplication)
        .filter(CertificateApplication.student_id == student.id, CertificateApplication.status == "Approved")
        .count()
    )

    risk_info = analyze_academic_risk(db, student.id)
    ml_pred = run_and_store_student_prediction(db, student)

    current_gpa = gpa_list[-1]["gpa"] if gpa_list else 0.0
    current_cgpa = gpa_list[-1]["cgpa"] if gpa_list else 0.0
    total_w = sum(a["working_days"] for a in att_list)
    total_p = sum(a["present_days"] for a in att_list)
    overall_att = round((total_p / total_w) * 100.0, 2) if total_w > 0 else 0.0
    curr_ints = [i for i in internals_list if i["semester_number"] == student.current_semester] or internals_list
    avg_internal = round(sum(i["total_internal"] for i in curr_ints) / len(curr_ints), 2) if curr_ints else 0.0

    return {
        "profile": profile,
        "kpis": {
            "overall_attendance_pct": overall_att,
            "attendance_threshold": min_att,
            "current_semester_gpa": current_gpa,
            "overall_cgpa": current_cgpa,
            "avg_internal_marks": avg_internal,
            "predicted_gpa": ml_pred["predicted_gpa"],
            "performance_category": ml_pred["performance_category"],
            "academic_risk_status": risk_info["risk_level"],
            "certificates_count": certs_count,
            "approved_certificates_count": approved_certs,
            "total_backlogs": risk_info["backlogs"],
        },
        "gpa_progression": gpa_list,
        "semester_results": results_list,
        "internal_marks": internals_list,
        "attendance": att_list,
        "risk_analysis": risk_info,
        "ml_prediction": ml_pred,
    }

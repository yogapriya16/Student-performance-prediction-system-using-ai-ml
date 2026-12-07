"""Validated GPA/CGPA, internal marks, attendance, and academic risk calculation engine."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from backend.config import (
    DEFAULT_ATTENDANCE_RULE,
    DEFAULT_GRADE_BOUNDARIES,
    DEFAULT_INTERNAL_RULE,
    DEFAULT_SECURITY_RULE,
)
from backend.models import (
    AcademicRule,
    Attendance,
    GPARecord,
    InternalMark,
    SemesterResult,
    Student,
)


def get_rule_value(db: Session, rule_key: str, default: Any) -> Any:
    row = db.query(AcademicRule).filter(AcademicRule.rule_key == rule_key).first()
    if not row:
        return default
    try:
        return json.loads(row.rule_value_json)
    except Exception:
        return default


def get_grade_boundaries(db: Session) -> list[dict]:
    return get_rule_value(db, "grade_boundaries", DEFAULT_GRADE_BOUNDARIES)


def get_internal_rule(db: Session) -> dict:
    return get_rule_value(db, "internal_rule", DEFAULT_INTERNAL_RULE)


def get_attendance_rule(db: Session) -> dict:
    return get_rule_value(db, "attendance_rule", DEFAULT_ATTENDANCE_RULE)


def get_security_rule(db: Session) -> dict:
    return get_rule_value(db, "security_rule", DEFAULT_SECURITY_RULE)


def calculate_internal_total(
    test1: float,
    test2: float,
    test3: float,
    assignment_marks: float,
    attendance_marks: float,
    practical_marks: float,
    rule: dict,
) -> float:
    """Compute validated internal assessment total out of configured total_internal_max (default 25)."""
    test_avg_max = float(rule.get("test_avg_max", 15.0))
    assign_max = float(rule.get("assignment_max", 5.0))
    att_max = float(rule.get("attendance_max", 3.0))
    prac_max = float(rule.get("practical_max", 2.0))
    total_max = float(rule.get("total_internal_max", 25.0))

    avg_test_25 = (max(0.0, min(test1, 25.0)) + max(0.0, min(test2, 25.0)) + max(0.0, min(test3, 25.0))) / 3.0
    test_component = (avg_test_25 / 25.0) * test_avg_max
    a_comp = max(0.0, min(assignment_marks, assign_max))
    att_comp = max(0.0, min(attendance_marks, att_max))
    p_comp = max(0.0, min(practical_marks, prac_max))

    raw_total = test_component + a_comp + att_comp + p_comp
    return round(min(max(raw_total, 0.0), total_max), 2)


def evaluate_subject_grade(
    internal_marks: float,
    external_marks: float,
    boundaries: list[dict],
    pass_total_min: float = 40.0,
    pass_external_min: float = 26.0,
) -> tuple[float, str, float, str]:
    """Return (total_marks, grade, grade_point, pass_status) using configurable grade boundaries."""
    total = round(max(0.0, internal_marks) + max(0.0, external_marks), 2)
    is_pass = total >= pass_total_min and external_marks >= pass_external_min

    if not is_pass:
        fail_rule = next((b for b in boundaries if b["grade"] == "F"), {"grade": "F", "grade_point": 0.0})
        return total, fail_rule["grade"], float(fail_rule["grade_point"]), "Fail"

    sorted_bounds = sorted(boundaries, key=lambda b: float(b["min_marks"]), reverse=True)
    for b in sorted_bounds:
        if total >= float(b["min_marks"]):
            return total, str(b["grade"]), float(b["grade_point"]), "Pass"

    return total, "F", 0.0, "Fail"


def recalculate_student_gpa(db: Session, student_id: int) -> list[GPARecord]:
    """Recompute semester-wise GPA and cumulative CGPA strictly from semester_results."""
    results = (
        db.query(SemesterResult)
        .filter(SemesterResult.student_id == student_id)
        .order_by(SemesterResult.semester_number, SemesterResult.id)
        .all()
    )

    # Clear existing GPA records for clean recomputation
    db.query(GPARecord).filter(GPARecord.student_id == student_id).delete()

    by_sem: dict[int, list[SemesterResult]] = {}
    for r in results:
        by_sem.setdefault(r.semester_number, []).append(r)

    cum_weighted = 0.0
    cum_credits = 0
    total_backlogs = 0
    created_records: list[GPARecord] = []

    for sem_num in sorted(by_sem.keys()):
        sem_rows = by_sem[sem_num]
        sem_credits = sum(int(r.credits) for r in sem_rows)
        earned_credits = sum(int(r.credits) for r in sem_rows if r.pass_status == "Pass")
        sem_weighted = sum(float(r.grade_point) * int(r.credits) for r in sem_rows)
        sem_gpa = round(sem_weighted / sem_credits, 2) if sem_credits > 0 else 0.0

        cum_weighted += sem_weighted
        cum_credits += sem_credits
        cgpa = round(cum_weighted / cum_credits, 2) if cum_credits > 0 else 0.0

        sem_obtained = sum(float(r.total_marks) for r in sem_rows)
        sem_max = len(sem_rows) * 100.0
        sem_pct = round((sem_obtained / sem_max) * 100.0, 2) if sem_max > 0 else 0.0
        sem_backlogs = sum(1 for r in sem_rows if r.pass_status == "Fail")
        total_backlogs += sem_backlogs

        gpa_rec = GPARecord(
            student_id=student_id,
            semester_number=sem_num,
            total_credits=sem_credits,
            earned_credits=earned_credits,
            gpa=sem_gpa,
            cgpa=cgpa,
            percentage=sem_pct,
            backlogs_in_sem=sem_backlogs,
        )
        db.add(gpa_rec)
        created_records.append(gpa_rec)

    student = db.query(Student).filter(Student.id == student_id).first()
    if student:
        student.backlogs_count = total_backlogs

    db.commit()
    for rec in created_records:
        db.refresh(rec)
    return created_records


def analyze_academic_risk(db: Session, student_id: int) -> dict:
    """Analyze attendance, internal trends, semester results, GPA trajectory, and backlogs."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise ValueError("Student not found")

    att_rule = get_attendance_rule(db)
    min_att = float(att_rule.get("minimum_percentage", 75.0))

    gpa_rows = (
        db.query(GPARecord)
        .filter(GPARecord.student_id == student_id)
        .order_by(GPARecord.semester_number)
        .all()
    )
    att_rows = db.query(Attendance).filter(Attendance.student_id == student_id).all()
    int_rows = db.query(InternalMark).filter(InternalMark.student_id == student_id).all()
    res_rows = db.query(SemesterResult).filter(SemesterResult.student_id == student_id).all()

    total_working = sum(a.working_days for a in att_rows)
    total_present = sum(a.present_days for a in att_rows)
    overall_att = round((total_present / total_working) * 100.0, 2) if total_working > 0 else 100.0
    low_att_count = sum(1 for a in att_rows if a.attendance_pct < min_att)

    current_cgpa = gpa_rows[-1].cgpa if gpa_rows else 0.0
    latest_gpa = gpa_rows[-1].gpa if gpa_rows else 0.0
    prev_gpa = gpa_rows[-2].gpa if len(gpa_rows) >= 2 else latest_gpa
    gpa_delta = round(latest_gpa - prev_gpa, 2)

    avg_internal = round(sum(i.total_internal for i in int_rows) / len(int_rows), 2) if int_rows else 0.0
    # Check decreasing internal test trend (test3 < test1 across current semester internals)
    curr_ints = [i for i in int_rows if i.semester_number == student.current_semester] or int_rows
    declining_internals = sum(1 for i in curr_ints if i.test3 < i.test1 - 2.0)

    backlogs = sum(1 for r in res_rows if r.pass_status == "Fail")

    risk_points = 0
    factors: list[str] = []
    recommendations: list[str] = []

    if overall_att < min_att:
        risk_points += 3
        factors.append(f"Overall attendance ({overall_att}%) is below the {min_att}% minimum requirement.")
        recommendations.append(f"Attend upcoming lectures consistently to raise attendance above {min_att}%.")
    elif overall_att < min_att + 5:
        risk_points += 1
        factors.append(f"Overall attendance ({overall_att}%) is close to the {min_att}% cutoff.")
        recommendations.append("Maintain an attendance buffer above 80% to avoid exam eligibility risk.")

    if low_att_count > 0:
        factors.append(f"{low_att_count} subject attendance record(s) fell below {min_att}%.")

    if backlogs >= 2:
        risk_points += 3
        factors.append(f"{backlogs} active backlog(s) recorded across semesters.")
        recommendations.append("Prioritize clearing pending backlog subjects through targeted tutoring and revision.")
    elif backlogs == 1:
        risk_points += 2
        factors.append("1 subject backlog detected.")
        recommendations.append("Schedule dedicated revision hours to clear your pending backlog in the next attempt.")

    if len(gpa_rows) >= 2 and gpa_delta <= -0.7:
        risk_points += 2
        factors.append(f"GPA declined by {abs(gpa_delta):.2f} points (from {prev_gpa:.2f} to {latest_gpa:.2f}).")
        recommendations.append("Review subjects where semester GPA dropped and seek faculty office-hour guidance.")
    elif len(gpa_rows) >= 3 and gpa_rows[-1].gpa < gpa_rows[-2].gpa < gpa_rows[-3].gpa:
        risk_points += 2
        factors.append("Continuous multi-semester GPA decline detected.")
        recommendations.append("Adopt a structured weekly study schedule and complete assignments before deadlines.")

    if curr_ints and (sum(i.total_internal for i in curr_ints) / len(curr_ints)) < 14.0:
        risk_points += 2
        factors.append("Current semester internal marks average is below 56% (14/25).")
        recommendations.append("Focus on internal tests, practicals, and assignment submissions to boost internal scores.")

    if declining_internals > 0:
        risk_points += 1
        factors.append(f"Decreasing internal test trend observed in {declining_internals} subject(s).")
        recommendations.append("Address conceptual gaps early before end-semester exams.")

    if current_cgpa > 0 and current_cgpa < 5.5:
        risk_points += 2
        factors.append(f"Cumulative CGPA ({current_cgpa:.2f}) is in a critical support zone.")

    if risk_points >= 5:
        risk_level = "High Risk"
    elif risk_points >= 2:
        risk_level = "Medium Risk"
    else:
        risk_level = "Low Risk"

    if not factors:
        factors.append("No major academic risk indicators detected across attendance, internals, or GPA.")
    if not recommendations:
        recommendations.append(
            "Maintain consistent attendance and steady internal test preparation to sustain strong academic progress."
        )

    summary_message = (
        "Your attendance is decreasing and your internal marks are below target expectations. "
        "Improving attendance and assignment completion may help improve your academic performance."
        if (overall_att < min_att or declining_internals > 0) and risk_level != "Low Risk"
        else f"Risk assessment ({risk_level}): " + recommendations[0]
    )

    return {
        "risk_level": risk_level,
        "risk_score": risk_points,
        "overall_attendance_pct": overall_att,
        "current_cgpa": current_cgpa,
        "latest_gpa": latest_gpa,
        "gpa_delta": gpa_delta,
        "avg_internal": avg_internal,
        "backlogs": backlogs,
        "factors": factors,
        "recommendations": recommendations,
        "summary_message": summary_message,
        "disclaimer": "Risk indicators are advisory analytics based on historical records, not guaranteed outcomes.",
    }

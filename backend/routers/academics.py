"""Academic management routes: dashboards, students, departments, subjects, internals, results, attendance, GPA/CGPA, rules, PDF reports."""

from __future__ import annotations

import csv
import io
import json

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from backend.academic_calc import (
    analyze_academic_risk,
    calculate_internal_total,
    evaluate_subject_grade,
    get_attendance_rule,
    get_grade_boundaries,
    get_internal_rule,
    recalculate_student_gpa,
)
from backend.database import get_db
from backend.models import (
    AcademicRule,
    Attendance,
    Department,
    GPARecord,
    InternalMark,
    SemesterResult,
    Student,
    Subject,
    User,
)
from backend.pdf_reports import generate_student_report_pdf
from backend.security import get_current_user, require_roles
from backend.seed import hash_password
from backend.services import (
    get_full_student_dashboard_data,
    run_and_store_student_prediction,
    serialize_student_profile,
)

router = APIRouter(prefix="/api/academics", tags=["Academics"])


def _authorize_student_access(current_user: User, db: Session, student_id: int | None) -> Student:
    if current_user.role == "student":
        own = db.query(Student).filter(Student.user_id == current_user.id).first()
        if not own:
            raise HTTPException(status_code=404, detail="Student profile not found.")
        if student_id is not None and student_id != own.id:
            raise HTTPException(status_code=403, detail="Students may only access their own academic records.")
        return own

    if student_id is None:
        first_st = db.query(Student).order_by(Student.id).first()
        if not first_st:
            raise HTTPException(status_code=404, detail="No students found in the system.")
        return first_st

    st = db.query(Student).filter(Student.id == student_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")
    return st


class DepartmentPayload(BaseModel):
    code: str = Field(..., min_length=2, max_length=16)
    name: str = Field(..., min_length=3, max_length=120)
    hod_name: str | None = None
    description: str | None = None


class SubjectPayload(BaseModel):
    code: str = Field(..., min_length=2, max_length=24)
    name: str = Field(..., min_length=2, max_length=140)
    department_id: int
    semester_number: int = Field(..., ge=1, le=8)
    credits: int = Field(default=4, ge=1, le=8)


class StudentCreatePayload(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(default="Student@123", min_length=6)
    full_name: str = Field(..., min_length=2, max_length=120)
    register_no: str = Field(..., min_length=3, max_length=32)
    department_id: int
    admission_year: int = Field(default=2023, ge=2015, le=2030)
    current_year: int = Field(default=3, ge=1, le=4)
    current_semester: int = Field(default=5, ge=1, le=8)
    section: str = Field(default="A", max_length=12)
    phone: str | None = None
    study_hours_weekly: float = Field(default=10.0, ge=0, le=80)


class StudentUpdatePayload(BaseModel):
    full_name: str | None = None
    department_id: int | None = None
    current_year: int | None = Field(default=None, ge=1, le=4)
    current_semester: int | None = Field(default=None, ge=1, le=8)
    section: str | None = None
    phone: str | None = None
    study_hours_weekly: float | None = Field(default=None, ge=0, le=80)


class InternalMarkPayload(BaseModel):
    student_id: int
    subject_id: int
    semester_number: int = Field(..., ge=1, le=8)
    test1: float = Field(..., ge=0, le=25)
    test2: float = Field(..., ge=0, le=25)
    test3: float = Field(..., ge=0, le=25)
    assignment_marks: float = Field(default=0.0, ge=0, le=5)
    attendance_marks: float = Field(default=0.0, ge=0, le=3)
    practical_marks: float = Field(default=0.0, ge=0, le=2)


class SemesterResultPayload(BaseModel):
    student_id: int
    subject_id: int
    semester_number: int = Field(..., ge=1, le=8)
    internal_marks: float = Field(..., ge=0, le=25)
    external_marks: float = Field(..., ge=0, le=75)
    academic_year: str = Field(default="2025-2026")


class AttendancePayload(BaseModel):
    student_id: int
    subject_id: int
    semester_number: int = Field(..., ge=1, le=8)
    month_label: str = Field(default="Semester Cumulative", min_length=2, max_length=24)
    working_days: int = Field(..., ge=1, le=200)
    present_days: int = Field(..., ge=0, le=200)


class RuleUpdatePayload(BaseModel):
    rule_value: object


@router.get("/student-dashboard")
def student_dashboard(
    student_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = _authorize_student_access(current_user, db, student_id)
    return get_full_student_dashboard_data(db, student)


@router.get("/students")
def list_students(
    current_user: User = Depends(require_roles("faculty", "admin")),
    db: Session = Depends(get_db),
):
    students = db.query(Student).order_by(Student.register_no).all()
    att_rule = get_attendance_rule(db)
    min_att = float(att_rule.get("minimum_percentage", 75.0))

    items = []
    for st in students:
        profile = serialize_student_profile(db, st)
        gpa_rows = (
            db.query(GPARecord)
            .filter(GPARecord.student_id == st.id)
            .order_by(GPARecord.semester_number)
            .all()
        )
        att_rows = db.query(Attendance).filter(Attendance.student_id == st.id).all()
        total_w = sum(a.working_days for a in att_rows)
        total_p = sum(a.present_days for a in att_rows)
        att_pct = round((total_p / total_w) * 100.0, 2) if total_w > 0 else 0.0
        risk = analyze_academic_risk(db, st.id)
        profile["current_cgpa"] = gpa_rows[-1].cgpa if gpa_rows else 0.0
        profile["latest_gpa"] = gpa_rows[-1].gpa if gpa_rows else 0.0
        profile["attendance_pct"] = att_pct
        profile["below_attendance_threshold"] = att_pct < min_att and total_w > 0
        profile["risk_level"] = risk["risk_level"]
        items.append(profile)
    return items


@router.post("/students", status_code=status.HTTP_201_CREATED)
def create_student(
    req: StudentCreatePayload,
    current_user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    if db.query(User).filter((User.username == req.username) | (User.email == req.email.lower())).first():
        raise HTTPException(status_code=409, detail="Username or email already exists.")
    if db.query(Student).filter(Student.register_no == req.register_no.upper()).first():
        raise HTTPException(status_code=409, detail="Register number already exists.")
    if not db.query(Department).filter(Department.id == req.department_id).first():
        raise HTTPException(status_code=404, detail="Department not found.")

    user = User(
        username=req.username.strip(),
        email=req.email.lower().strip(),
        password_hash=hash_password(req.password),
        role="student",
        full_name=req.full_name.strip(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    student = Student(
        user_id=user.id,
        register_no=req.register_no.strip().upper(),
        department_id=req.department_id,
        admission_year=req.admission_year,
        current_year=req.current_year,
        current_semester=req.current_semester,
        section=req.section,
        phone=req.phone,
        study_hours_weekly=req.study_hours_weekly,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return serialize_student_profile(db, student)


@router.put("/students/{student_id}")
def update_student(
    student_id: int,
    req: StudentUpdatePayload,
    current_user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    user = db.query(User).filter(User.id == student.user_id).first()
    if req.full_name and user:
        user.full_name = req.full_name.strip()
    if req.department_id is not None:
        student.department_id = req.department_id
    if req.current_year is not None:
        student.current_year = req.current_year
    if req.current_semester is not None:
        student.current_semester = req.current_semester
    if req.section is not None:
        student.section = req.section
    if req.phone is not None:
        student.phone = req.phone
    if req.study_hours_weekly is not None:
        student.study_hours_weekly = req.study_hours_weekly
    db.commit()
    return serialize_student_profile(db, student)


@router.delete("/students/{student_id}")
def delete_student(
    student_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    user = db.query(User).filter(User.id == student.user_id).first()
    if user:
        db.delete(user)
    else:
        db.delete(student)
    db.commit()
    return {"message": "Student deleted successfully."}


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)):
    depts = db.query(Department).order_by(Department.code).all()
    return [
        {
            "id": d.id,
            "code": d.code,
            "name": d.name,
            "hod_name": d.hod_name,
            "description": d.description,
            "student_count": db.query(Student).filter(Student.department_id == d.id).count(),
        }
        for d in depts
    ]


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    req: DepartmentPayload,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(Department).filter((Department.code == req.code.upper()) | (Department.name == req.name)).first():
        raise HTTPException(status_code=409, detail="Department code or name already exists.")
    d = Department(code=req.code.upper().strip(), name=req.name.strip(), hod_name=req.hod_name, description=req.description)
    db.add(d)
    db.commit()
    db.refresh(d)
    return {"id": d.id, "code": d.code, "name": d.name, "hod_name": d.hod_name, "description": d.description}


@router.put("/departments/{dept_id}")
def update_department(
    dept_id: int,
    req: DepartmentPayload,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    d = db.query(Department).filter(Department.id == dept_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Department not found.")
    d.code = req.code.upper().strip()
    d.name = req.name.strip()
    d.hod_name = req.hod_name
    d.description = req.description
    db.commit()
    return {"id": d.id, "code": d.code, "name": d.name, "hod_name": d.hod_name, "description": d.description}


@router.delete("/departments/{dept_id}")
def delete_department(
    dept_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    d = db.query(Department).filter(Department.id == dept_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Department not found.")
    if db.query(Student).filter(Student.department_id == dept_id).count() > 0:
        raise HTTPException(status_code=409, detail="Cannot delete department with enrolled students.")
    if db.query(Subject).filter(Subject.department_id == dept_id).count() > 0:
        raise HTTPException(status_code=409, detail="Cannot delete department with assigned subjects.")
    db.delete(d)
    db.commit()
    return {"message": "Department deleted."}


@router.get("/subjects")
def list_subjects(
    department_id: int | None = None,
    semester_number: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Subject, Department).join(Department, Subject.department_id == Department.id)
    if department_id:
        q = q.filter(Subject.department_id == department_id)
    if semester_number:
        q = q.filter(Subject.semester_number == semester_number)
    rows = q.order_by(Subject.semester_number, Subject.code).all()
    return [
        {
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "department_id": s.department_id,
            "department_code": d.code,
            "semester_number": s.semester_number,
            "credits": s.credits,
            "max_internal": s.max_internal,
            "max_external": s.max_external,
        }
        for s, d in rows
    ]


@router.post("/subjects", status_code=status.HTTP_201_CREATED)
def create_subject(
    req: SubjectPayload,
    current_user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    if db.query(Subject).filter(Subject.code == req.code.upper()).first():
        raise HTTPException(status_code=409, detail="Subject code already exists.")
    subj = Subject(
        code=req.code.upper().strip(),
        name=req.name.strip(),
        department_id=req.department_id,
        semester_number=req.semester_number,
        credits=req.credits,
    )
    db.add(subj)
    db.commit()
    db.refresh(subj)
    return {"id": subj.id, "code": subj.code, "name": subj.name, "semester_number": subj.semester_number, "credits": subj.credits}


@router.get("/internal-marks")
def get_internal_marks(
    student_id: int | None = None,
    semester_number: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = _authorize_student_access(current_user, db, student_id)
    q = (
        db.query(InternalMark, Subject)
        .join(Subject, InternalMark.subject_id == Subject.id)
        .filter(InternalMark.student_id == student.id)
    )
    if semester_number:
        q = q.filter(InternalMark.semester_number == semester_number)
    rows = q.order_by(InternalMark.semester_number, Subject.code).all()
    return [
        {
            "id": im.id,
            "student_id": im.student_id,
            "subject_id": s.id,
            "subject_code": s.code,
            "subject_name": s.name,
            "semester_number": im.semester_number,
            "test1": im.test1,
            "test2": im.test2,
            "test3": im.test3,
            "assignment_marks": im.assignment_marks,
            "attendance_marks": im.attendance_marks,
            "practical_marks": im.practical_marks,
            "total_internal": im.total_internal,
        }
        for im, s in rows
    ]


@router.post("/internal-marks")
def upsert_internal_mark(
    req: InternalMarkPayload,
    current_user: User = Depends(require_roles("faculty", "admin")),
    db: Session = Depends(get_db),
):
    rule = get_internal_rule(db)
    total_int = calculate_internal_total(
        req.test1,
        req.test2,
        req.test3,
        req.assignment_marks,
        req.attendance_marks,
        req.practical_marks,
        rule,
    )
    existing = (
        db.query(InternalMark)
        .filter(
            InternalMark.student_id == req.student_id,
            InternalMark.subject_id == req.subject_id,
            InternalMark.semester_number == req.semester_number,
        )
        .first()
    )
    if existing:
        existing.test1 = req.test1
        existing.test2 = req.test2
        existing.test3 = req.test3
        existing.assignment_marks = req.assignment_marks
        existing.attendance_marks = req.attendance_marks
        existing.practical_marks = req.practical_marks
        existing.total_internal = total_int
        existing.updated_by = current_user.id
        rec = existing
    else:
        rec = InternalMark(
            student_id=req.student_id,
            subject_id=req.subject_id,
            semester_number=req.semester_number,
            test1=req.test1,
            test2=req.test2,
            test3=req.test3,
            assignment_marks=req.assignment_marks,
            attendance_marks=req.attendance_marks,
            practical_marks=req.practical_marks,
            total_internal=total_int,
            updated_by=current_user.id,
        )
        db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"message": "Internal marks saved.", "id": rec.id, "total_internal": rec.total_internal}


@router.get("/results")
def get_semester_results(
    student_id: int | None = None,
    semester_number: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = _authorize_student_access(current_user, db, student_id)
    q = (
        db.query(SemesterResult, Subject)
        .join(Subject, SemesterResult.subject_id == Subject.id)
        .filter(SemesterResult.student_id == student.id)
    )
    if semester_number:
        q = q.filter(SemesterResult.semester_number == semester_number)
    rows = q.order_by(SemesterResult.semester_number, Subject.code).all()
    return [
        {
            "id": r.id,
            "student_id": r.student_id,
            "subject_id": s.id,
            "subject_code": s.code,
            "subject_name": s.name,
            "semester_number": r.semester_number,
            "internal_marks": r.internal_marks,
            "external_marks": r.external_marks,
            "total_marks": r.total_marks,
            "grade": r.grade,
            "grade_point": r.grade_point,
            "credits": r.credits,
            "pass_status": r.pass_status,
            "academic_year": r.academic_year,
        }
        for r, s in rows
    ]


@router.post("/results")
def upsert_semester_result(
    req: SemesterResultPayload,
    current_user: User = Depends(require_roles("faculty", "admin")),
    db: Session = Depends(get_db),
):
    subj = db.query(Subject).filter(Subject.id == req.subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found.")
    if not db.query(Student).filter(Student.id == req.student_id).first():
        raise HTTPException(status_code=404, detail="Student not found.")

    boundaries = get_grade_boundaries(db)
    total_m, grade, gp, pass_st = evaluate_subject_grade(
        req.internal_marks,
        req.external_marks,
        boundaries,
        subj.pass_total_min,
        subj.pass_external_min,
    )

    existing = (
        db.query(SemesterResult)
        .filter(
            SemesterResult.student_id == req.student_id,
            SemesterResult.subject_id == req.subject_id,
            SemesterResult.semester_number == req.semester_number,
        )
        .first()
    )
    if existing:
        existing.internal_marks = req.internal_marks
        existing.external_marks = req.external_marks
        existing.total_marks = total_m
        existing.grade = grade
        existing.grade_point = gp
        existing.credits = subj.credits
        existing.pass_status = pass_st
        existing.academic_year = req.academic_year
        existing.updated_by = current_user.id
        rec = existing
    else:
        rec = SemesterResult(
            student_id=req.student_id,
            subject_id=req.subject_id,
            semester_number=req.semester_number,
            internal_marks=req.internal_marks,
            external_marks=req.external_marks,
            total_marks=total_m,
            grade=grade,
            grade_point=gp,
            credits=subj.credits,
            pass_status=pass_st,
            academic_year=req.academic_year,
            updated_by=current_user.id,
        )
        db.add(rec)
    db.commit()
    db.refresh(rec)

    recalculate_student_gpa(db, req.student_id)
    return {
        "message": "Semester result saved and GPA/CGPA recalculated.",
        "id": rec.id,
        "total_marks": rec.total_marks,
        "grade": rec.grade,
        "grade_point": rec.grade_point,
        "pass_status": rec.pass_status,
    }


@router.delete("/results/{result_id}")
def delete_semester_result(
    result_id: int,
    current_user: User = Depends(require_roles("faculty", "admin")),
    db: Session = Depends(get_db),
):
    rec = db.query(SemesterResult).filter(SemesterResult.id == result_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Result record not found.")
    student_id = rec.student_id
    db.delete(rec)
    db.commit()
    recalculate_student_gpa(db, student_id)
    return {"message": "Result record deleted and GPA/CGPA updated."}


@router.post("/results/upload-csv")
async def upload_results_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("faculty", "admin")),
    db: Session = Depends(get_db),
):
    """Bulk upload semester results from CSV (register_no,semester_number,subject_code,internal_marks,external_marks)."""
    raw = (await file.read()).decode("utf-8", errors="ignore")
    reader = csv.DictReader(io.StringIO(raw))
    boundaries = get_grade_boundaries(db)
    touched_students: set[int] = set()
    imported = 0
    errors: list[str] = []

    for idx, row in enumerate(reader, start=2):
        try:
            reg = row["register_no"].strip().upper()
            sem = int(row["semester_number"])
            scode = row["subject_code"].strip().upper()
            internal_m = float(row["internal_marks"])
            external_m = float(row["external_marks"])
        except Exception:
            errors.append(f"Row {idx}: missing or invalid columns.")
            continue

        st = db.query(Student).filter(Student.register_no == reg).first()
        subj = db.query(Subject).filter(Subject.code == scode).first()
        if not st or not subj:
            errors.append(f"Row {idx}: unknown student ({reg}) or subject ({scode}).")
            continue

        total_m, grade, gp, pass_st = evaluate_subject_grade(
            internal_m, external_m, boundaries, subj.pass_total_min, subj.pass_external_min
        )
        existing = (
            db.query(SemesterResult)
            .filter(
                SemesterResult.student_id == st.id,
                SemesterResult.subject_id == subj.id,
                SemesterResult.semester_number == sem,
            )
            .first()
        )
        if existing:
            existing.internal_marks = internal_m
            existing.external_marks = external_m
            existing.total_marks = total_m
            existing.grade = grade
            existing.grade_point = gp
            existing.pass_status = pass_st
            existing.updated_by = current_user.id
        else:
            db.add(SemesterResult(
                student_id=st.id,
                subject_id=subj.id,
                semester_number=sem,
                internal_marks=internal_m,
                external_marks=external_m,
                total_marks=total_m,
                grade=grade,
                grade_point=gp,
                credits=subj.credits,
                pass_status=pass_st,
                updated_by=current_user.id,
            ))
        touched_students.add(st.id)
        imported += 1

    db.commit()
    for sid in touched_students:
        recalculate_student_gpa(db, sid)

    return {"imported": imported, "errors": errors}


@router.get("/attendance")
def get_attendance(
    student_id: int | None = None,
    semester_number: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = _authorize_student_access(current_user, db, student_id)
    att_rule = get_attendance_rule(db)
    min_att = float(att_rule.get("minimum_percentage", 75.0))

    q = (
        db.query(Attendance, Subject)
        .join(Subject, Attendance.subject_id == Subject.id)
        .filter(Attendance.student_id == student.id)
    )
    if semester_number:
        q = q.filter(Attendance.semester_number == semester_number)
    rows = q.order_by(Attendance.semester_number, Subject.code).all()

    total_w = sum(a.working_days for a, _ in rows)
    total_p = sum(a.present_days for a, _ in rows)
    overall_pct = round((total_p / total_w) * 100.0, 2) if total_w > 0 else 0.0

    return {
        "minimum_threshold": min_att,
        "overall_attendance_pct": overall_pct,
        "total_working_days": total_w,
        "total_present_days": total_p,
        "total_absent_days": max(0, total_w - total_p),
        "alert_triggered": overall_pct < min_att and total_w > 0,
        "records": [
            {
                "id": a.id,
                "student_id": a.student_id,
                "subject_id": s.id,
                "subject_code": s.code,
                "subject_name": s.name,
                "semester_number": a.semester_number,
                "month_label": a.month_label,
                "working_days": a.working_days,
                "present_days": a.present_days,
                "absent_days": a.absent_days,
                "attendance_pct": a.attendance_pct,
                "below_threshold": a.attendance_pct < min_att,
            }
            for a, s in rows
        ],
    }


@router.post("/attendance")
def upsert_attendance(
    req: AttendancePayload,
    current_user: User = Depends(require_roles("faculty", "admin")),
    db: Session = Depends(get_db),
):
    if req.present_days > req.working_days:
        raise HTTPException(status_code=400, detail="Present days cannot exceed working days.")
    absent_days = req.working_days - req.present_days
    att_pct = round((req.present_days / req.working_days) * 100.0, 2)

    existing = (
        db.query(Attendance)
        .filter(
            Attendance.student_id == req.student_id,
            Attendance.subject_id == req.subject_id,
            Attendance.semester_number == req.semester_number,
            Attendance.month_label == req.month_label,
        )
        .first()
    )
    if existing:
        existing.working_days = req.working_days
        existing.present_days = req.present_days
        existing.absent_days = absent_days
        existing.attendance_pct = att_pct
        existing.recorded_by = current_user.id
        rec = existing
    else:
        rec = Attendance(
            student_id=req.student_id,
            subject_id=req.subject_id,
            semester_number=req.semester_number,
            month_label=req.month_label,
            working_days=req.working_days,
            present_days=req.present_days,
            absent_days=absent_days,
            attendance_pct=att_pct,
            recorded_by=current_user.id,
        )
        db.add(rec)
    db.commit()
    db.refresh(rec)

    min_att = float(get_attendance_rule(db).get("minimum_percentage", 75.0))
    return {
        "message": "Attendance recorded.",
        "id": rec.id,
        "attendance_pct": rec.attendance_pct,
        "below_threshold": rec.attendance_pct < min_att,
    }


@router.get("/gpa/{student_id}")
def get_student_gpa(
    student_id: int,
    recalculate: bool = True,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = _authorize_student_access(current_user, db, student_id)
    if recalculate:
        rows = recalculate_student_gpa(db, student.id)
    else:
        rows = (
            db.query(GPARecord)
            .filter(GPARecord.student_id == student.id)
            .order_by(GPARecord.semester_number)
            .all()
        )
    return {
        "student_id": student.id,
        "register_no": student.register_no,
        "current_cgpa": rows[-1].cgpa if rows else 0.0,
        "semesters": [
            {
                "semester_number": r.semester_number,
                "total_credits": r.total_credits,
                "earned_credits": r.earned_credits,
                "gpa": r.gpa,
                "cgpa": r.cgpa,
                "percentage": r.percentage,
                "backlogs_in_sem": r.backlogs_in_sem,
            }
            for r in rows
        ],
    }


@router.get("/rules")
def list_academic_rules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rules = db.query(AcademicRule).all()
    return [
        {
            "rule_key": r.rule_key,
            "rule_name": r.rule_name,
            "rule_value": json.loads(r.rule_value_json),
            "description": r.description,
        }
        for r in rules
    ]


@router.put("/rules/{rule_key}")
def update_academic_rule(
    rule_key: str,
    req: RuleUpdatePayload,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rule = db.query(AcademicRule).filter(AcademicRule.rule_key == rule_key).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Academic rule not found.")
    rule.rule_value_json = json.dumps(req.rule_value)
    db.commit()

    # If grade boundaries changed, recalculate all students' grades & GPAs
    if rule_key == "grade_boundaries":
        boundaries = get_grade_boundaries(db)
        all_results = db.query(SemesterResult).all()
        touched = set()
        for res in all_results:
            subj = db.query(Subject).filter(Subject.id == res.subject_id).first()
            total_m, grade, gp, pass_st = evaluate_subject_grade(
                res.internal_marks,
                res.external_marks,
                boundaries,
                subj.pass_total_min if subj else 40.0,
                subj.pass_external_min if subj else 26.0,
            )
            res.total_marks = total_m
            res.grade = grade
            res.grade_point = gp
            res.pass_status = pass_st
            touched.add(res.student_id)
        db.commit()
        for sid in touched:
            recalculate_student_gpa(db, sid)

    return {"message": f"Rule '{rule_key}' updated successfully."}


@router.get("/report/{student_id}/pdf")
def download_student_pdf_report(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = _authorize_student_access(current_user, db, student_id)
    dash = get_full_student_dashboard_data(db, student)
    pdf_bytes = generate_student_report_pdf(
        student=dash["profile"],
        gpa_rows=dash["gpa_progression"],
        results_rows=dash["semester_results"],
        attendance_rows=dash["attendance"],
        risk_info=dash["risk_analysis"],
        ml_info=dash["ml_prediction"],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{student.register_no}_academic_report.pdf"'},
    )

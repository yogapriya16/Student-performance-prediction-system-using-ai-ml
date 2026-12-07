"""Database initialization and realistic multi-semester academic seed data."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import bcrypt
from sqlalchemy.orm import Session

from backend.academic_calc import (
    calculate_internal_total,
    evaluate_subject_grade,
    recalculate_student_gpa,
)
from backend.config import (
    DEFAULT_ATTENDANCE_RULE,
    DEFAULT_GRADE_BOUNDARIES,
    DEFAULT_INTERNAL_RULE,
    DEFAULT_SECURITY_RULE,
)
from backend.database import Base, engine
from backend.models import (
    AcademicRule,
    Attendance,
    Certificate,
    CertificateApplication,
    Department,
    Faculty,
    InternalMark,
    LoginHistory,
    SecurityAlert,
    Semester,
    SemesterResult,
    Student,
    Subject,
    User,
)


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def init_and_seed_db(db: Session) -> None:
    """Create all database tables and seed baseline institutional data if empty."""
    Base.metadata.create_all(bind=engine)

    # Ensure configurable academic rules exist
    default_rules = [
        ("grade_boundaries", "Institutional Grade Boundaries", DEFAULT_GRADE_BOUNDARIES, "10-point grading scale mapping marks to grades and grade points"),
        ("internal_rule", "Internal Assessment Formula", DEFAULT_INTERNAL_RULE, "Weights for tests, assignments, attendance, and practical marks"),
        ("attendance_rule", "Attendance Threshold Policy", DEFAULT_ATTENDANCE_RULE, "Minimum required attendance percentage and warning band"),
        ("security_rule", "Login Security & Lockout Policy", DEFAULT_SECURITY_RULE, "Failed login thresholds, lockout duration, and anomaly parameters"),
    ]
    for key, name, val, desc in default_rules:
        if not db.query(AcademicRule).filter(AcademicRule.rule_key == key).first():
            db.add(AcademicRule(rule_key=key, rule_name=name, rule_value_json=json.dumps(val), description=desc))
    db.commit()

    # If users already exist, do not re-seed
    if db.query(User).count() > 0:
        return

    # 1. Departments
    depts = [
        Department(code="CSE", name="Computer Science & Engineering", hod_name="Dr. Kavita Rao", description="Core CS, Systems, Algorithms & Software Engineering"),
        Department(code="AIML", name="Artificial Intelligence & Machine Learning", hod_name="Prof. Arjun Mehta", description="AI, Deep Learning, Data Science & Statistical Modeling"),
        Department(code="ECE", name="Electronics & Communication Engineering", hod_name="Dr. Suresh Iyer", description="VLSI, Embedded Systems, Signal Processing & IoT"),
    ]
    db.add_all(depts)
    db.commit()
    dept_map = {d.code: d for d in depts}

    # 2. Semesters
    for s in range(1, 9):
        db.add(Semester(semester_number=s, label=f"Semester {s}", academic_year="2025-2026", is_active=(s <= 5)))
    db.commit()

    # 3. Users (Admin, Faculty, Students)
    admin_user = User(
        username="admin",
        email="admin@smartcampus.edu",
        password_hash=hash_password("Admin@123"),
        role="admin",
        full_name="Dr. Meenakshi Sundaram",
    )
    fac1_user = User(
        username="faculty1",
        email="kavita.rao@smartcampus.edu",
        password_hash=hash_password("Faculty@123"),
        role="faculty",
        full_name="Dr. Kavita Rao",
    )
    fac2_user = User(
        username="faculty2",
        email="arjun.mehta@smartcampus.edu",
        password_hash=hash_password("Faculty@123"),
        role="faculty",
        full_name="Prof. Arjun Mehta",
    )
    db.add_all([admin_user, fac1_user, fac2_user])
    db.commit()

    db.add_all([
        Faculty(user_id=fac1_user.id, employee_id="FAC101", department_id=dept_map["CSE"].id, designation="Professor & HOD", specialization="Machine Learning & Distributed Systems", phone="+91-9840011223"),
        Faculty(user_id=fac2_user.id, employee_id="FAC102", department_id=dept_map["AIML"].id, designation="Associate Professor", specialization="Deep Learning & NLP", phone="+91-9840011224"),
    ])
    db.commit()

    student_defs = [
        ("student1", "aarav.sharma@smartcampus.edu", "Aarav Sharma", "22CS101", "CSE", 2023, 3, 5, "A", 18.0),
        ("student2", "priya.nair@smartcampus.edu", "Priya Nair", "22CS102", "CSE", 2023, 3, 5, "A", 14.0),
        ("student3", "rohan.verma@smartcampus.edu", "Rohan Verma", "22AI103", "AIML", 2023, 3, 4, "B", 11.0),
        ("student4", "sneha.patel@smartcampus.edu", "Sneha Patel", "22CS104", "CSE", 2023, 3, 5, "B", 7.5),
        ("student5", "vikram.das@smartcampus.edu", "Vikram Das", "22EC105", "ECE", 2023, 3, 4, "A", 4.5),
    ]
    student_objs: dict[str, Student] = {}
    for uname, email, fname, reg_no, dcode, adm_yr, yr, sem, sec, hrs in student_defs:
        u = User(
            username=uname,
            email=email,
            password_hash=hash_password("Student@123"),
            role="student",
            full_name=fname,
        )
        db.add(u)
        db.commit()
        st = Student(
            user_id=u.id,
            register_no=reg_no,
            department_id=dept_map[dcode].id,
            admission_year=adm_yr,
            current_year=yr,
            current_semester=sem,
            section=sec,
            phone=f"+91-98100{u.id:05d}",
            guardian_name=f"Parent of {fname.split()[0]}",
            study_hours_weekly=hrs,
        )
        db.add(st)
        db.commit()
        student_objs[reg_no] = st

    # 4. Subjects
    subject_defs = [
        # CSE Sem 1..5
        ("CS101", "Programming in C", "CSE", 1, 4),
        ("MA101", "Engineering Mathematics I", "CSE", 1, 4),
        ("PH101", "Applied Physics", "CSE", 1, 3),
        ("CS201", "Data Structures & Algorithms", "CSE", 2, 4),
        ("MA201", "Discrete Mathematics", "CSE", 2, 4),
        ("EC201", "Digital Logic Design", "CSE", 2, 3),
        ("CS301", "Design & Analysis of Algorithms", "CSE", 3, 4),
        ("CS302", "Database Management Systems", "CSE", 3, 4),
        ("CS303", "Computer Organization", "CSE", 3, 3),
        ("CS401", "Operating Systems", "CSE", 4, 4),
        ("CS402", "Computer Networks", "CSE", 4, 4),
        ("CS403", "Software Engineering", "CSE", 4, 3),
        ("CS501", "Machine Learning", "CSE", 5, 4),
        ("CS502", "Artificial Intelligence", "CSE", 5, 4),
        ("CS503", "Cloud Computing", "CSE", 5, 3),
        ("CS504", "Compiler Design", "CSE", 5, 4),
        ("MA501", "Probability & Statistics", "CSE", 5, 3),
        # AIML Sem 1..4
        ("AI101", "Python Programming", "AIML", 1, 4),
        ("AI102", "Linear Algebra", "AIML", 1, 4),
        ("AI201", "Data Structures", "AIML", 2, 4),
        ("AI202", "Calculus & Optimization", "AIML", 2, 4),
        ("AI301", "Statistical Learning", "AIML", 3, 4),
        ("AI302", "Database Systems", "AIML", 3, 4),
        ("AI401", "Machine Learning Foundations", "AIML", 4, 4),
        ("AI402", "Deep Learning Intro", "AIML", 4, 4),
        ("AI403", "Data Visualization", "AIML", 4, 3),
        # ECE Sem 1..4
        ("EC101", "Circuit Theory", "ECE", 1, 4),
        ("EC102", "Engineering Math", "ECE", 1, 4),
        ("EC202", "Electronic Devices", "ECE", 2, 4),
        ("EC203", "Signals & Systems", "ECE", 2, 4),
        ("EC301", "Microprocessors & Microcontrollers", "ECE", 3, 4),
        ("EC302", "Analog Communication", "ECE", 3, 4),
        ("EC401", "Digital Signal Processing", "ECE", 4, 4),
        ("EC402", "Embedded Systems & IoT", "ECE", 4, 4),
        ("EC403", "VLSI Design", "ECE", 4, 3),
    ]
    subj_map: dict[str, Subject] = {}
    for code, name, dcode, sem, creds in subject_defs:
        s_obj = Subject(
            code=code,
            name=name,
            department_id=dept_map[dcode].id,
            semester_number=sem,
            credits=creds,
        )
        db.add(s_obj)
        db.commit()
        subj_map[code] = s_obj

    # 5. Internal Marks, Semester Results, Attendance
    # (reg_no, sem, code, t1, t2, t3, assign, att_m, prac_m, ext, working_days, present_days)
    academic_entries = [
        # 22CS101 Aarav Sharma (Excellent, Sem 1-5)
        ("22CS101", 1, "CS101", 22, 23, 24, 4.8, 3.0, 2.0, 65, 45, 43),
        ("22CS101", 1, "MA101", 21, 22, 23, 4.5, 2.9, 1.9, 62, 45, 42),
        ("22CS101", 1, "PH101", 20, 21, 22, 4.5, 2.8, 1.8, 60, 40, 38),
        ("22CS101", 2, "CS201", 23, 24, 24, 4.9, 3.0, 2.0, 67, 48, 45),
        ("22CS101", 2, "MA201", 22, 22, 23, 4.7, 2.9, 1.9, 63, 46, 43),
        ("22CS101", 2, "EC201", 21, 22, 22, 4.6, 2.8, 1.9, 61, 42, 40),
        ("22CS101", 3, "CS301", 23, 24, 24, 4.9, 3.0, 2.0, 68, 50, 47),
        ("22CS101", 3, "CS302", 22, 23, 24, 4.8, 2.9, 2.0, 66, 48, 45),
        ("22CS101", 3, "CS303", 21, 22, 23, 4.7, 2.8, 1.8, 62, 44, 41),
        ("22CS101", 4, "CS401", 23, 23, 24, 4.9, 3.0, 2.0, 67, 50, 48),
        ("22CS101", 4, "CS402", 22, 23, 24, 4.8, 2.9, 1.9, 65, 48, 45),
        ("22CS101", 4, "CS403", 22, 22, 23, 4.7, 2.9, 1.9, 64, 42, 40),
        ("22CS101", 5, "CS501", 24, 24, 25, 5.0, 3.0, 2.0, 70, 52, 50),
        ("22CS101", 5, "CS502", 23, 24, 24, 4.9, 3.0, 2.0, 68, 50, 47),
        ("22CS101", 5, "CS503", 22, 23, 23, 4.8, 2.9, 1.9, 64, 46, 43),
        ("22CS101", 5, "CS504", 21, 22, 23, 4.7, 2.8, 1.8, 62, 48, 44),
        ("22CS101", 5, "MA501", 23, 23, 24, 4.8, 2.9, 1.9, 66, 44, 42),

        # 22CS102 Priya Nair (Good, Sem 1-5)
        ("22CS102", 1, "CS101", 19, 20, 21, 4.2, 2.6, 1.7, 56, 45, 40),
        ("22CS102", 1, "MA101", 18, 19, 20, 4.0, 2.5, 1.6, 54, 45, 39),
        ("22CS102", 1, "PH101", 18, 19, 19, 4.0, 2.5, 1.5, 52, 40, 35),
        ("22CS102", 2, "CS201", 20, 21, 21, 4.4, 2.7, 1.8, 58, 48, 43),
        ("22CS102", 2, "MA201", 19, 20, 20, 4.1, 2.6, 1.7, 55, 46, 40),
        ("22CS102", 2, "EC201", 19, 20, 21, 4.2, 2.6, 1.7, 56, 42, 37),
        ("22CS102", 3, "CS301", 20, 21, 22, 4.4, 2.7, 1.8, 59, 50, 44),
        ("22CS102", 3, "CS302", 21, 21, 22, 4.5, 2.8, 1.8, 60, 48, 43),
        ("22CS102", 3, "CS303", 18, 19, 20, 4.1, 2.6, 1.6, 54, 44, 38),
        ("22CS102", 4, "CS401", 20, 21, 21, 4.4, 2.7, 1.8, 58, 50, 44),
        ("22CS102", 4, "CS402", 20, 21, 22, 4.4, 2.7, 1.8, 59, 48, 42),
        ("22CS102", 4, "CS403", 21, 22, 22, 4.6, 2.8, 1.9, 61, 42, 38),
        ("22CS102", 5, "CS501", 21, 22, 23, 4.6, 2.8, 1.9, 62, 52, 47),
        ("22CS102", 5, "CS502", 20, 21, 22, 4.5, 2.7, 1.8, 60, 50, 44),
        ("22CS102", 5, "CS503", 19, 20, 21, 4.3, 2.6, 1.7, 57, 46, 40),
        ("22CS102", 5, "CS504", 18, 19, 20, 4.1, 2.5, 1.7, 55, 48, 41),
        ("22CS102", 5, "MA501", 20, 20, 21, 4.4, 2.7, 1.8, 58, 44, 39),

        # 22AI103 Rohan Verma (Average, Sem 1-4)
        ("22AI103", 1, "AI101", 17, 18, 18, 3.8, 2.4, 1.5, 48, 45, 37),
        ("22AI103", 1, "AI102", 16, 17, 17, 3.6, 2.3, 1.4, 46, 45, 36),
        ("22AI103", 2, "AI201", 17, 17, 18, 3.8, 2.4, 1.5, 49, 48, 39),
        ("22AI103", 2, "AI202", 15, 16, 16, 3.4, 2.2, 1.4, 43, 46, 36),
        ("22AI103", 3, "AI301", 16, 17, 16, 3.6, 2.3, 1.5, 47, 50, 40),
        ("22AI103", 3, "AI302", 18, 18, 17, 3.9, 2.5, 1.6, 51, 48, 40),
        ("22AI103", 4, "AI401", 17, 16, 16, 3.7, 2.4, 1.5, 48, 50, 39),
        ("22AI103", 4, "AI402", 16, 15, 15, 3.5, 2.2, 1.4, 44, 48, 36),
        ("22AI103", 4, "AI403", 18, 17, 17, 3.8, 2.4, 1.6, 50, 44, 35),

        # 22CS104 Sneha Patel (Needs Improvement / Medium Risk, Sem 1-5, declining trend + 1 backlog)
        ("22CS104", 1, "CS101", 17, 17, 16, 3.5, 2.2, 1.5, 45, 45, 36),
        ("22CS104", 1, "MA101", 16, 15, 15, 3.4, 2.1, 1.4, 41, 45, 35),
        ("22CS104", 2, "CS201", 16, 15, 14, 3.3, 2.0, 1.3, 40, 48, 37),
        ("22CS104", 2, "MA201", 14, 14, 13, 3.0, 1.9, 1.2, 36, 46, 34),
        ("22CS104", 3, "CS301", 15, 14, 13, 3.2, 1.9, 1.3, 38, 50, 38),
        ("22CS104", 3, "CS302", 16, 15, 14, 3.4, 2.0, 1.4, 41, 48, 37),
        ("22CS104", 4, "CS401", 14, 13, 12, 3.0, 1.8, 1.2, 35, 50, 36),
        ("22CS104", 4, "CS402", 15, 14, 13, 3.1, 1.8, 1.3, 37, 48, 35),
        ("22CS104", 5, "CS501", 14, 12, 11, 2.8, 1.6, 1.1, 34, 52, 37),
        ("22CS104", 5, "CS502", 13, 12, 10, 2.5, 1.5, 1.0, 24, 50, 35),  # Fail: ext < 26 & att 70%
        ("22CS104", 5, "CS503", 15, 14, 13, 3.2, 1.8, 1.2, 38, 46, 34),

        # 22EC105 Vikram Das (At-Risk / High Risk, Sem 1-4, multiple backlogs & low attendance)
        ("22EC105", 1, "EC101", 14, 13, 12, 2.8, 1.5, 1.0, 34, 45, 31),
        ("22EC105", 1, "EC102", 13, 12, 11, 2.5, 1.4, 1.0, 29, 45, 30),
        ("22EC105", 2, "EC202", 12, 11, 10, 2.4, 1.2, 0.9, 25, 48, 30),  # Fail
        ("22EC105", 2, "EC203", 13, 12, 11, 2.5, 1.3, 1.0, 30, 46, 30),
        ("22EC105", 3, "EC301", 11, 10, 9, 2.2, 1.1, 0.8, 22, 50, 31),   # Fail
        ("22EC105", 3, "EC302", 12, 11, 10, 2.3, 1.2, 0.9, 27, 48, 30),
        ("22EC105", 4, "EC401", 11, 9, 8, 2.0, 1.0, 0.7, 20, 50, 29),    # Fail & 58% att
        ("22EC105", 4, "EC402", 12, 10, 9, 2.1, 1.1, 0.8, 24, 48, 28),    # Fail & 58.3% att
        ("22EC105", 4, "EC403", 13, 11, 10, 2.4, 1.2, 0.9, 28, 44, 28),  # 63.6% att
    ]

    for reg_no, sem, code, t1, t2, t3, assign, att_m, prac_m, ext, w_days, p_days in academic_entries:
        st = student_objs[reg_no]
        subj = subj_map[code]
        total_int = calculate_internal_total(t1, t2, t3, assign, att_m, prac_m, DEFAULT_INTERNAL_RULE)
        db.add(InternalMark(
            student_id=st.id,
            subject_id=subj.id,
            semester_number=sem,
            test1=t1,
            test2=t2,
            test3=t3,
            assignment_marks=assign,
            attendance_marks=att_m,
            practical_marks=prac_m,
            total_internal=total_int,
            updated_by=fac1_user.id,
        ))
        total_m, grade, gp, pass_st = evaluate_subject_grade(
            total_int, ext, DEFAULT_GRADE_BOUNDARIES, subj.pass_total_min, subj.pass_external_min
        )
        db.add(SemesterResult(
            student_id=st.id,
            subject_id=subj.id,
            semester_number=sem,
            internal_marks=total_int,
            external_marks=ext,
            total_marks=total_m,
            grade=grade,
            grade_point=gp,
            credits=subj.credits,
            pass_status=pass_st,
            academic_year="2025-2026",
            updated_by=fac1_user.id,
        ))
        absent_d = max(0, w_days - p_days)
        att_pct = round((p_days / w_days) * 100.0, 2) if w_days > 0 else 0.0
        db.add(Attendance(
            student_id=st.id,
            subject_id=subj.id,
            semester_number=sem,
            month_label="Semester Cumulative",
            working_days=w_days,
            present_days=p_days,
            absent_days=absent_d,
            attendance_pct=att_pct,
            recorded_by=fac1_user.id,
        ))

    db.commit()

    # Recompute GPA & CGPA for all seeded students
    for st in student_objs.values():
        recalculate_student_gpa(db, st.id)

    # 6. Certificates catalog & sample applications
    cert_types = [
        ("BONAFIDE", "Bonafide Certificate", "Official proof of active enrollment at the institution.", False),
        ("COURSE_COMP", "Course Completion Certificate", "Certifies successful completion of enrolled coursework.", False),
        ("INTERNSHIP", "Internship Certificate", "No-objection / verification letter for external industry internship.", True),
        ("PARTICIPATION", "Participation Certificate", "Certifies participation in technical symposiums or hackathons.", True),
        ("ACADEMIC_PERF", "Academic Performance Certificate", "Official academic standing and CGPA transcript verification.", False),
        ("NO_DUE", "No Due Certificate", "Clearance certificate across library, lab, and accounts.", False),
        ("OTHER", "Other Certificates", "Custom institutional or scholarship verification certificate.", True),
    ]
    cert_map: dict[str, Certificate] = {}
    for code, name, desc, req_doc in cert_types:
        c = Certificate(code=code, name=name, description=desc, requires_document=req_doc)
        db.add(c)
        db.commit()
        cert_map[code] = c

    now = datetime.now(timezone.utc)
    db.add_all([
        CertificateApplication(
            application_no="CERT-2026-1001",
            student_id=student_objs["22CS101"].id,
            certificate_id=cert_map["BONAFIDE"].id,
            certificate_type="Bonafide Certificate",
            purpose="Passport Renewal Verification",
            details="Require bonafide certificate for passport address verification.",
            status="Approved",
            remarks="Verified enrollment records and approved by Dean Office.",
            verified_by=admin_user.id,
            applied_at=now - timedelta(days=10),
            reviewed_at=now - timedelta(days=8),
        ),
        CertificateApplication(
            application_no="CERT-2026-1002",
            student_id=student_objs["22CS101"].id,
            certificate_id=cert_map["INTERNSHIP"].id,
            certificate_type="Internship Certificate",
            purpose="Summer AI Engineering Internship at TechCorp",
            details="6-week summer research internship approval.",
            supporting_doc_name="offer_letter_demo.pdf",
            status="Under Review",
            remarks="Faculty advisor reviewing internship offer details.",
            applied_at=now - timedelta(days=2),
        ),
        CertificateApplication(
            application_no="CERT-2026-1003",
            student_id=student_objs["22CS102"].id,
            certificate_id=cert_map["ACADEMIC_PERF"].id,
            certificate_type="Academic Performance Certificate",
            purpose="Merit Scholarship Renewal",
            details="Need CGPA & academic standing certificate for state scholarship.",
            status="Pending",
            applied_at=now - timedelta(days=1),
        ),
        CertificateApplication(
            application_no="CERT-2026-1004",
            student_id=student_objs["22CS104"].id,
            certificate_id=cert_map["NO_DUE"].id,
            certificate_type="No Due Certificate",
            purpose="Hostel & Library Clearance",
            details="Clearance check for semester transfer.",
            status="Rejected",
            remarks="Pending library book return before clearance can be issued.",
            verified_by=fac1_user.id,
            applied_at=now - timedelta(days=6),
            reviewed_at=now - timedelta(days=5),
        ),
    ])
    db.commit()

    # 7. Baseline Login History & Sample Suspicious Activity Alerts
    normal_ips = ["192.168.1.24", "192.168.1.35", "10.0.4.12"]
    for idx in range(18):
        u_obj = admin_user if idx % 5 == 0 else (fac1_user if idx % 3 == 0 else student_objs["22CS101"].user)
        lh = LoginHistory(
            user_id=u_obj.id,
            username_attempted=u_obj.username,
            success=True,
            ip_address=normal_ips[idx % len(normal_ips)],
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/128.0",
            device_type="Desktop",
            browser="Chrome",
            os_name="Windows",
            location_label="Campus Network (Chennai, IN)",
            login_hour=9 + (idx % 9),
            is_active_session=False,
            risk_score=0.08,
            is_suspicious=False,
            created_at=now - timedelta(days=14 - (idx % 10), hours=idx % 6),
        )
        db.add(lh)
    db.commit()

    suspicious_lh1 = LoginHistory(
        user_id=student_objs["22CS104"].user_id,
        username_attempted="student4",
        success=False,
        failure_reason="Invalid password (attempt 4)",
        ip_address="185.220.101.45",
        user_agent="Python-urllib/3.11",
        device_type="Unknown / Scripted Client",
        browser="Automated Client",
        os_name="Linux",
        location_label="External Unrecognized IP",
        login_hour=3,
        risk_score=0.89,
        is_suspicious=True,
        created_at=now - timedelta(hours=5),
    )
    suspicious_lh2 = LoginHistory(
        user_id=fac1_user.id,
        username_attempted="faculty1",
        success=True,
        ip_address="45.142.182.99",
        user_agent="Mozilla/5.0 (X11; Linux x86_64) Firefox/126.0",
        device_type="Desktop",
        browser="Firefox",
        os_name="Linux",
        location_label="Unusual Geo / Off-Campus VPN",
        login_hour=2,
        risk_score=0.76,
        is_suspicious=True,
        created_at=now - timedelta(hours=3),
    )
    db.add_all([suspicious_lh1, suspicious_lh2])
    db.commit()

    db.add_all([
        SecurityAlert(
            login_history_id=suspicious_lh1.id,
            user_id=student_objs["22CS104"].user_id,
            alert_type="Repeated Failed Attempts & Unusual Client",
            severity="High",
            description="Multiple failed login attempts at 03:00 UTC from unrecognized IP 185.220.101.45 using scripted client. Marked as suspicious activity requiring review.",
            anomaly_reasons_json=json.dumps([
                "Unusual login hour (03:00)",
                "Unrecognized external IP address",
                "Non-standard / automated user-agent",
                "Repeated failed authentication attempts",
            ]),
            status="Open",
            created_at=now - timedelta(hours=5),
        ),
        SecurityAlert(
            login_history_id=suspicious_lh2.id,
            user_id=fac1_user.id,
            alert_type="Unrecognized Device & Unusual Hour Login",
            severity="Medium",
            description="Faculty account accessed from new Linux/Firefox device at 02:00 from off-campus IP 45.142.182.99. Marked as suspicious activity requiring review.",
            anomaly_reasons_json=json.dumps([
                "Unrecognized OS/Browser fingerprint (Linux / Firefox)",
                "Unusual login time (02:00)",
                "New IP address not seen in prior sessions",
            ]),
            status="Under Review",
            created_at=now - timedelta(hours=3),
        ),
    ])
    db.commit()

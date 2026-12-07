"""Normalized SQLAlchemy ORM models for the Academic Analytics & Prediction System."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="student")
    full_name = Column(String(120), nullable=False)
    avatar_url = Column(String(255), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    is_locked = Column(Boolean, nullable=False, default=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    failed_login_attempts = Column(Integer, nullable=False, default=0)
    reset_token = Column(String(128), nullable=True)
    reset_token_expires = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        CheckConstraint("role IN ('student', 'faculty', 'admin')", name="ck_user_role"),
    )

    student_profile = relationship("Student", back_populates="user", uselist=False, cascade="all, delete-orphan")
    faculty_profile = relationship("Faculty", back_populates="user", uselist=False, cascade="all, delete-orphan")
    chat_messages = relationship("ChatHistory", back_populates="user", cascade="all, delete-orphan")
    login_records = relationship("LoginHistory", back_populates="user", cascade="all, delete-orphan")


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(16), unique=True, nullable=False, index=True)
    name = Column(String(120), unique=True, nullable=False)
    hod_name = Column(String(120), nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    students = relationship("Student", back_populates="department")
    faculty_members = relationship("Faculty", back_populates="department")
    subjects = relationship("Subject", back_populates="department")


class Semester(Base):
    __tablename__ = "semesters"

    id = Column(Integer, primary_key=True, index=True)
    semester_number = Column(Integer, unique=True, nullable=False)
    label = Column(String(40), nullable=False)
    academic_year = Column(String(24), nullable=False, default="2025-2026")
    is_active = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("semester_number >= 1 AND semester_number <= 10", name="ck_semester_num"),
    )


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    register_no = Column(String(32), unique=True, nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    admission_year = Column(Integer, nullable=False, default=2023)
    current_year = Column(Integer, nullable=False, default=3)
    current_semester = Column(Integer, nullable=False, default=5)
    section = Column(String(12), nullable=False, default="A")
    phone = Column(String(24), nullable=True)
    guardian_name = Column(String(120), nullable=True)
    study_hours_weekly = Column(Float, nullable=False, default=12.0)
    backlogs_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    user = relationship("User", back_populates="student_profile")
    department = relationship("Department", back_populates="students")
    internal_marks = relationship("InternalMark", back_populates="student", cascade="all, delete-orphan")
    semester_results = relationship("SemesterResult", back_populates="student", cascade="all, delete-orphan")
    attendance_records = relationship("Attendance", back_populates="student", cascade="all, delete-orphan")
    gpa_records = relationship("GPARecord", back_populates="student", cascade="all, delete-orphan")
    certificate_applications = relationship("CertificateApplication", back_populates="student", cascade="all, delete-orphan")
    ml_predictions = relationship("MLPrediction", back_populates="student", cascade="all, delete-orphan")


class Faculty(Base):
    __tablename__ = "faculty"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    employee_id = Column(String(32), unique=True, nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    designation = Column(String(80), nullable=False, default="Assistant Professor")
    specialization = Column(String(120), nullable=True)
    phone = Column(String(24), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    user = relationship("User", back_populates="faculty_profile")
    department = relationship("Department", back_populates="faculty_members")


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(24), unique=True, nullable=False, index=True)
    name = Column(String(140), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    semester_number = Column(Integer, nullable=False)
    credits = Column(Integer, nullable=False, default=4)
    max_internal = Column(Float, nullable=False, default=25.0)
    max_external = Column(Float, nullable=False, default=75.0)
    pass_total_min = Column(Float, nullable=False, default=40.0)
    pass_external_min = Column(Float, nullable=False, default=26.0)

    department = relationship("Department", back_populates="subjects")


class InternalMark(Base):
    __tablename__ = "internal_marks"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    semester_number = Column(Integer, nullable=False)
    test1 = Column(Float, nullable=False, default=0.0)
    test2 = Column(Float, nullable=False, default=0.0)
    test3 = Column(Float, nullable=False, default=0.0)
    assignment_marks = Column(Float, nullable=False, default=0.0)
    attendance_marks = Column(Float, nullable=False, default=0.0)
    practical_marks = Column(Float, nullable=False, default=0.0)
    total_internal = Column(Float, nullable=False, default=0.0)
    updated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        UniqueConstraint("student_id", "subject_id", "semester_number", name="uq_internal_student_subj_sem"),
    )

    student = relationship("Student", back_populates="internal_marks")
    subject = relationship("Subject")


class SemesterResult(Base):
    __tablename__ = "semester_results"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    semester_number = Column(Integer, nullable=False)
    internal_marks = Column(Float, nullable=False, default=0.0)
    external_marks = Column(Float, nullable=False, default=0.0)
    total_marks = Column(Float, nullable=False, default=0.0)
    grade = Column(String(8), nullable=False)
    grade_point = Column(Float, nullable=False, default=0.0)
    credits = Column(Integer, nullable=False, default=4)
    pass_status = Column(String(12), nullable=False)
    academic_year = Column(String(24), nullable=False, default="2025-2026")
    updated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        UniqueConstraint("student_id", "subject_id", "semester_number", name="uq_result_student_subj_sem"),
        CheckConstraint("pass_status IN ('Pass', 'Fail')", name="ck_result_pass_status"),
    )

    student = relationship("Student", back_populates="semester_results")
    subject = relationship("Subject")


class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    semester_number = Column(Integer, nullable=False)
    month_label = Column(String(24), nullable=False, default="Cumulative")
    working_days = Column(Integer, nullable=False, default=0)
    present_days = Column(Integer, nullable=False, default=0)
    absent_days = Column(Integer, nullable=False, default=0)
    attendance_pct = Column(Float, nullable=False, default=0.0)
    recorded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        UniqueConstraint("student_id", "subject_id", "semester_number", "month_label", name="uq_attendance_entry"),
    )

    student = relationship("Student", back_populates="attendance_records")
    subject = relationship("Subject")


class GPARecord(Base):
    __tablename__ = "gpa_records"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    semester_number = Column(Integer, nullable=False)
    total_credits = Column(Integer, nullable=False, default=0)
    earned_credits = Column(Integer, nullable=False, default=0)
    gpa = Column(Float, nullable=False, default=0.0)
    cgpa = Column(Float, nullable=False, default=0.0)
    percentage = Column(Float, nullable=False, default=0.0)
    backlogs_in_sem = Column(Integer, nullable=False, default=0)
    calculated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        UniqueConstraint("student_id", "semester_number", name="uq_gpa_student_sem"),
    )

    student = relationship("Student", back_populates="gpa_records")


class Certificate(Base):
    __tablename__ = "certificates"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(120), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    template_body = Column(Text, nullable=True)
    requires_document = Column(Boolean, nullable=False, default=False)


class CertificateApplication(Base):
    __tablename__ = "certificate_applications"

    id = Column(Integer, primary_key=True, index=True)
    application_no = Column(String(32), unique=True, nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    certificate_id = Column(Integer, ForeignKey("certificates.id", ondelete="SET NULL"), nullable=True)
    certificate_type = Column(String(120), nullable=False)
    purpose = Column(String(255), nullable=False)
    details = Column(Text, nullable=True)
    supporting_doc_name = Column(String(255), nullable=True)
    supporting_doc_path = Column(String(500), nullable=True)
    generated_cert_path = Column(String(500), nullable=True)
    status = Column(String(24), nullable=False, default="Pending")
    remarks = Column(Text, nullable=True)
    verified_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    applied_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('Pending', 'Under Review', 'Approved', 'Rejected')",
            name="ck_cert_app_status",
        ),
    )

    student = relationship("Student", back_populates="certificate_applications")
    certificate = relationship("Certificate")
    verifier = relationship("User", foreign_keys=[verified_by])


class MLPrediction(Base):
    __tablename__ = "ml_predictions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    semester_number = Column(Integer, nullable=False)
    model_name = Column(String(80), nullable=False)
    predicted_gpa = Column(Float, nullable=False)
    expected_gpa_min = Column(Float, nullable=False)
    expected_gpa_max = Column(Float, nullable=False)
    predicted_percentage = Column(Float, nullable=False)
    performance_category = Column(String(48), nullable=False)
    risk_level = Column(String(24), nullable=False)
    confidence_score = Column(Float, nullable=False, default=0.0)
    feature_snapshot_json = Column(Text, nullable=False)
    recommendations_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    student = relationship("Student", back_populates="ml_predictions")


class ChatHistory(Base):
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    session_id = Column(String(64), nullable=False, index=True)
    sender = Column(String(16), nullable=False)
    message = Column(Text, nullable=False)
    intent = Column(String(64), nullable=True)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint("sender IN ('user', 'assistant')", name="ck_chat_sender"),
    )

    user = relationship("User", back_populates="chat_messages")


class LoginHistory(Base):
    __tablename__ = "login_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    username_attempted = Column(String(64), nullable=False, index=True)
    success = Column(Boolean, nullable=False, default=False)
    failure_reason = Column(String(160), nullable=True)
    ip_address = Column(String(64), nullable=False, default="127.0.0.1")
    user_agent = Column(String(300), nullable=True)
    device_type = Column(String(48), nullable=True)
    browser = Column(String(64), nullable=True)
    os_name = Column(String(64), nullable=True)
    location_label = Column(String(120), nullable=True)
    login_hour = Column(Integer, nullable=False, default=12)
    session_token_id = Column(String(64), nullable=True)
    is_active_session = Column(Boolean, nullable=False, default=False)
    risk_score = Column(Float, nullable=False, default=0.0)
    is_suspicious = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    user = relationship("User", back_populates="login_records")
    alerts = relationship("SecurityAlert", back_populates="login_record", cascade="all, delete-orphan")


class SecurityAlert(Base):
    __tablename__ = "security_alerts"

    id = Column(Integer, primary_key=True, index=True)
    login_history_id = Column(Integer, ForeignKey("login_history.id", ondelete="CASCADE"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    alert_type = Column(String(64), nullable=False)
    severity = Column(String(16), nullable=False, default="Medium")
    description = Column(Text, nullable=False)
    anomaly_reasons_json = Column(Text, nullable=True)
    status = Column(String(24), nullable=False, default="Open")
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("severity IN ('Low', 'Medium', 'High', 'Critical')", name="ck_alert_severity"),
        CheckConstraint("status IN ('Open', 'Under Review', 'Resolved', 'Dismissed')", name="ck_alert_status"),
    )

    login_record = relationship("LoginHistory", back_populates="alerts")


class AcademicRule(Base):
    __tablename__ = "academic_rules"

    id = Column(Integer, primary_key=True, index=True)
    rule_key = Column(String(64), unique=True, nullable=False)
    rule_name = Column(String(120), nullable=False)
    rule_value_json = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

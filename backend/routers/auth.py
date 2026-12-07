"""Authentication, registration, password reset, profile, and login monitoring routes."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from backend.academic_calc import get_security_rule
from backend.database import get_db
from backend.models import Department, Faculty, LoginHistory, Student, User
from backend.security import (
    create_access_token,
    decode_access_token,
    evaluate_login_and_record,
    extract_client_meta,
    get_current_user,
    bearer_scheme,
)
from backend.seed import hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="student")
    register_no: str | None = None
    employee_id: str | None = None
    department_id: int | None = None
    current_semester: int = Field(default=1, ge=1, le=8)
    current_year: int = Field(default=1, ge=1, le=4)
    phone: str | None = None


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)
    simulated_hour: int | None = Field(default=None, ge=0, le=23)
    simulated_location: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = None
    avatar_url: str | None = None
    study_hours_weekly: float | None = Field(default=None, ge=0, le=80)
    guardian_name: str | None = None


def _user_profile_payload(db: Session, user: User) -> dict:
    student_data = None
    faculty_data = None
    if user.role == "student" and user.student_profile:
        st = user.student_profile
        dept = db.query(Department).filter(Department.id == st.department_id).first()
        student_data = {
            "id": st.id,
            "register_no": st.register_no,
            "department_id": st.department_id,
            "department_code": dept.code if dept else "",
            "department_name": dept.name if dept else "",
            "admission_year": st.admission_year,
            "current_year": st.current_year,
            "current_semester": st.current_semester,
            "section": st.section,
            "phone": st.phone,
            "guardian_name": st.guardian_name,
            "study_hours_weekly": st.study_hours_weekly,
            "backlogs_count": st.backlogs_count,
        }
    elif user.role == "faculty" and user.faculty_profile:
        fac = user.faculty_profile
        dept = db.query(Department).filter(Department.id == fac.department_id).first()
        faculty_data = {
            "id": fac.id,
            "employee_id": fac.employee_id,
            "department_id": fac.department_id,
            "department_code": dept.code if dept else "",
            "department_name": dept.name if dept else "",
            "designation": fac.designation,
            "specialization": fac.specialization,
            "phone": fac.phone,
        }
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "avatar_url": user.avatar_url,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "student": student_data,
        "faculty": faculty_data,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    role = req.role.lower().strip()
    if role not in {"student", "faculty"}:
        raise HTTPException(status_code=400, detail="Public registration is allowed for 'student' or 'faculty' roles.")

    if db.query(User).filter((User.username == req.username.strip()) | (User.email == req.email.lower())).first():
        raise HTTPException(status_code=409, detail="Username or email is already registered.")

    dept = (
        db.query(Department).filter(Department.id == req.department_id).first()
        if req.department_id
        else db.query(Department).first()
    )
    if not dept:
        raise HTTPException(status_code=400, detail="No valid department found.")

    user = User(
        username=req.username.strip(),
        email=req.email.lower().strip(),
        password_hash=hash_password(req.password),
        role=role,
        full_name=req.full_name.strip(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    if role == "student":
        reg_no = (req.register_no or f"26{dept.code[:2].upper()}{user.id:03d}").strip().upper()
        if db.query(Student).filter(Student.register_no == reg_no).first():
            db.delete(user)
            db.commit()
            raise HTTPException(status_code=409, detail=f"Register number '{reg_no}' already exists.")
        db.add(Student(
            user_id=user.id,
            register_no=reg_no,
            department_id=dept.id,
            current_semester=req.current_semester,
            current_year=req.current_year,
            phone=req.phone,
        ))
    else:
        emp_id = (req.employee_id or f"FAC{user.id + 100}").strip().upper()
        if db.query(Faculty).filter(Faculty.employee_id == emp_id).first():
            db.delete(user)
            db.commit()
            raise HTTPException(status_code=409, detail=f"Employee ID '{emp_id}' already exists.")
        db.add(Faculty(
            user_id=user.id,
            employee_id=emp_id,
            department_id=dept.id,
            phone=req.phone,
        ))
    db.commit()
    db.refresh(user)
    return {"message": "Registration successful.", "user": _user_profile_payload(db, user)}


@router.post("/login")
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    uname = req.username.strip()
    user = db.query(User).filter((User.username == uname) | (User.email == uname.lower())).first()
    meta = extract_client_meta(request, client_location=req.simulated_location)
    sec_rule = get_security_rule(db)
    max_attempts = int(sec_rule.get("max_failed_attempts", 5))
    lock_minutes = int(sec_rule.get("lockout_minutes", 15))
    now = datetime.now(timezone.utc)

    # Check active lockout
    if user and user.is_locked and user.locked_until:
        locked_until = user.locked_until if user.locked_until.tzinfo else user.locked_until.replace(tzinfo=timezone.utc)
        if now < locked_until:
            evaluate_login_and_record(
                db, user, uname, False, "Account temporarily locked", meta, simulated_hour=req.simulated_hour
            )
            remaining = int((locked_until - now).total_seconds() // 60) + 1
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Account temporarily locked due to repeated failed attempts. Try again in ~{remaining} minute(s) or contact an administrator.",
            )
        # Lock expired -> reset lock
        user.is_locked = False
        user.locked_until = None
        user.failed_login_attempts = 0
        db.commit()

    if not user or not verify_password(req.password, user.password_hash):
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= max_attempts:
                user.is_locked = True
                user.locked_until = now + timedelta(minutes=lock_minutes)
            db.commit()
        evaluate_login_and_record(
            db,
            user,
            uname,
            False,
            "Invalid username or password",
            meta,
            simulated_hour=req.simulated_hour,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated.")

    # Reset failure counter on success
    user.failed_login_attempts = 0
    user.is_locked = False
    user.locked_until = None
    db.commit()

    token, sid = create_access_token(user)
    lh, alert = evaluate_login_and_record(
        db,
        user,
        user.username,
        True,
        None,
        meta,
        session_token_id=sid,
        simulated_hour=req.simulated_hour,
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "session_id": sid,
        "security_notice": (
            "Unusual login pattern detected and logged as suspicious activity requiring review."
            if lh.is_suspicious
            else None
        ),
        "user": _user_profile_payload(db, user),
    }


@router.post("/logout")
def logout(
    credentials=Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials:
        payload = decode_access_token(credentials.credentials)
        sid = payload.get("sid")
        if sid:
            db.query(LoginHistory).filter(
                LoginHistory.user_id == current_user.id,
                LoginHistory.session_token_id == sid,
            ).update({"is_active_session": False})
            db.commit()
    return {"message": "Logged out successfully."}


@router.post("/forgot-password")
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email.lower().strip()).first()
    if not user:
        # Avoid leaking existence while keeping demo usable
        return {"message": "If an account exists for that email, a password reset token has been generated."}

    token = secrets.token_urlsafe(24)
    user.reset_token = token
    user.reset_token_expires = datetime.now(timezone.utc) + timedelta(minutes=30)
    db.commit()
    return {
        "message": "Password reset token generated (valid for 30 minutes).",
        "demo_reset_token": token,
    }


@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == req.token.strip()).first()
    if not user or not user.reset_token_expires:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    exp = user.reset_token_expires if user.reset_token_expires.tzinfo else user.reset_token_expires.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise HTTPException(status_code=400, detail="Reset token has expired.")

    user.password_hash = hash_password(req.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    user.is_locked = False
    user.failed_login_attempts = 0
    db.commit()
    return {"message": "Password reset successful. You may now sign in."}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    active_sessions = (
        db.query(LoginHistory)
        .filter(LoginHistory.user_id == current_user.id, LoginHistory.is_active_session.is_(True))
        .count()
    )
    payload = _user_profile_payload(db, current_user)
    payload["active_sessions_count"] = active_sessions
    return payload


@router.put("/profile")
def update_profile(
    req: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if req.full_name:
        current_user.full_name = req.full_name.strip()
    if req.avatar_url is not None:
        current_user.avatar_url = req.avatar_url.strip() or None

    if current_user.role == "student" and current_user.student_profile:
        st = current_user.student_profile
        if req.phone is not None:
            st.phone = req.phone
        if req.study_hours_weekly is not None:
            st.study_hours_weekly = req.study_hours_weekly
        if req.guardian_name is not None:
            st.guardian_name = req.guardian_name
    elif current_user.role == "faculty" and current_user.faculty_profile:
        if req.phone is not None:
            current_user.faculty_profile.phone = req.phone

    db.commit()
    db.refresh(current_user)
    return {"message": "Profile updated.", "user": _user_profile_payload(db, current_user)}


@router.get("/login-history")
def my_login_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(LoginHistory)
        .filter(LoginHistory.user_id == current_user.id)
        .order_by(LoginHistory.created_at.desc())
        .limit(25)
        .all()
    )
    return [
        {
            "id": r.id,
            "success": r.success,
            "failure_reason": r.failure_reason,
            "ip_address": r.ip_address,
            "device_type": r.device_type,
            "browser": r.browser,
            "os_name": r.os_name,
            "location_label": r.location_label,
            "risk_score": r.risk_score,
            "is_suspicious": r.is_suspicious,
            "is_active_session": r.is_active_session,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]

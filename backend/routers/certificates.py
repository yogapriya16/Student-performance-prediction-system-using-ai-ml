"""Certificate Management routes: student application, document upload, staff verification, PDF download."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.config import CERTIFICATES_UPLOAD_DIR
from backend.database import get_db
from backend.models import (
    Certificate,
    CertificateApplication,
    Department,
    GPARecord,
    Student,
    User,
)
from backend.pdf_reports import generate_certificate_pdf
from backend.security import get_current_user, require_roles

router = APIRouter(prefix="/api/certificates", tags=["Certificates"])

ALLOWED_CERT_STATUSES = {"Pending", "Under Review", "Approved", "Rejected"}


class ReviewCertificateRequest(BaseModel):
    status: str = Field(...)
    remarks: str | None = None


@router.get("/types")
def list_certificate_types(db: Session = Depends(get_db)):
    certs = db.query(Certificate).order_by(Certificate.id).all()
    return [
        {
            "id": c.id,
            "code": c.code,
            "name": c.name,
            "description": c.description,
            "requires_document": c.requires_document,
        }
        for c in certs
    ]


@router.get("/applications")
def list_certificate_applications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(CertificateApplication, Student, User).join(
        Student, CertificateApplication.student_id == Student.id
    ).join(User, Student.user_id == User.id)

    if current_user.role == "student":
        own = db.query(Student).filter(Student.user_id == current_user.id).first()
        if not own:
            return []
        q = q.filter(CertificateApplication.student_id == own.id)

    rows = q.order_by(CertificateApplication.applied_at.desc()).all()
    out = []
    for app, st, stu_user in rows:
        verifier = db.query(User).filter(User.id == app.verified_by).first() if app.verified_by else None
        out.append({
            "id": app.id,
            "application_no": app.application_no,
            "student_id": st.id,
            "register_no": st.register_no,
            "student_name": stu_user.full_name,
            "certificate_type": app.certificate_type,
            "purpose": app.purpose,
            "details": app.details,
            "supporting_doc_name": app.supporting_doc_name,
            "has_supporting_doc": bool(app.supporting_doc_path),
            "status": app.status,
            "remarks": app.remarks,
            "verified_by_name": verifier.full_name if verifier else None,
            "verification_notice": (
                "Approved after authorized staff verification."
                if app.status == "Approved"
                else "Uploaded documents require verification by authorized faculty or administrative staff."
            ),
            "applied_at": app.applied_at.isoformat() if app.applied_at else None,
            "reviewed_at": app.reviewed_at.isoformat() if app.reviewed_at else None,
        })
    return out


@router.post("/apply", status_code=status.HTTP_201_CREATED)
async def apply_for_certificate(
    certificate_type: str = Form(...),
    purpose: str = Form(...),
    details: str = Form(""),
    file: UploadFile | None = File(default=None),
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")

    cert_obj = db.query(Certificate).filter(Certificate.name == certificate_type.strip()).first()
    app_no = f"CERT-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:6].upper()}"

    doc_name = None
    doc_path = None
    if file and file.filename:
        safe_name = f"{app_no}_{Path(file.filename).name}"
        dest = CERTIFICATES_UPLOAD_DIR / safe_name
        content = await file.read()
        if len(content) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Supporting file size must be <= 5 MB.")
        dest.write_bytes(content)
        doc_name = file.filename
        doc_path = str(dest)

    app_rec = CertificateApplication(
        application_no=app_no,
        student_id=student.id,
        certificate_id=cert_obj.id if cert_obj else None,
        certificate_type=certificate_type.strip(),
        purpose=purpose.strip(),
        details=details.strip() or None,
        supporting_doc_name=doc_name,
        supporting_doc_path=doc_path,
        status="Pending",
    )
    db.add(app_rec)
    db.commit()
    db.refresh(app_rec)
    return {
        "message": "Certificate application submitted for staff review.",
        "id": app_rec.id,
        "application_no": app_rec.application_no,
        "status": app_rec.status,
    }


@router.put("/applications/{app_id}/review")
def review_certificate_application(
    app_id: int,
    req: ReviewCertificateRequest,
    current_user: User = Depends(require_roles("faculty", "admin")),
    db: Session = Depends(get_db),
):
    if req.status not in ALLOWED_CERT_STATUSES:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(ALLOWED_CERT_STATUSES)}")

    app_rec = db.query(CertificateApplication).filter(CertificateApplication.id == app_id).first()
    if not app_rec:
        raise HTTPException(status_code=404, detail="Certificate application not found.")

    app_rec.status = req.status
    app_rec.remarks = (req.remarks or "").strip() or app_rec.remarks
    app_rec.verified_by = current_user.id
    app_rec.reviewed_at = datetime.now(timezone.utc)

    if req.status == "Approved":
        st = db.query(Student).filter(Student.id == app_rec.student_id).first()
        stu_user = db.query(User).filter(User.id == st.user_id).first() if st else None
        dept = db.query(Department).filter(Department.id == st.department_id).first() if st else None
        latest_gpa = (
            db.query(GPARecord)
            .filter(GPARecord.student_id == st.id)
            .order_by(GPARecord.semester_number.desc())
            .first()
            if st
            else None
        )
        pdf_path = generate_certificate_pdf(
            application_no=app_rec.application_no,
            student_name=stu_user.full_name if stu_user else st.register_no,
            register_no=st.register_no if st else "N/A",
            department_name=dept.name if dept else "Engineering",
            current_year=st.current_year if st else 1,
            current_semester=st.current_semester if st else 1,
            certificate_type=app_rec.certificate_type,
            purpose=app_rec.purpose,
            verifier_name=current_user.full_name,
            cgpa=latest_gpa.cgpa if latest_gpa else 0.0,
        )
        app_rec.generated_cert_path = str(pdf_path)

    db.commit()
    return {"message": f"Application {app_rec.application_no} updated to {app_rec.status}.", "status": app_rec.status}


@router.get("/applications/{app_id}/download")
def download_approved_certificate(
    app_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_rec = db.query(CertificateApplication).filter(CertificateApplication.id == app_id).first()
    if not app_rec:
        raise HTTPException(status_code=404, detail="Application not found.")

    if current_user.role == "student":
        own = db.query(Student).filter(Student.user_id == current_user.id).first()
        if not own or own.id != app_rec.student_id:
            raise HTTPException(status_code=403, detail="Access denied.")

    if app_rec.status != "Approved":
        raise HTTPException(status_code=400, detail="Only approved certificates can be downloaded.")

    pdf_path = Path(app_rec.generated_cert_path) if app_rec.generated_cert_path else None
    if not pdf_path or not pdf_path.exists():
        # Generate on demand for pre-seeded approved certificates
        st = db.query(Student).filter(Student.id == app_rec.student_id).first()
        stu_user = db.query(User).filter(User.id == st.user_id).first() if st else None
        dept = db.query(Department).filter(Department.id == st.department_id).first() if st else None
        verifier = db.query(User).filter(User.id == app_rec.verified_by).first() if app_rec.verified_by else None
        latest_gpa = (
            db.query(GPARecord)
            .filter(GPARecord.student_id == st.id)
            .order_by(GPARecord.semester_number.desc())
            .first()
            if st
            else None
        )
        pdf_path = generate_certificate_pdf(
            application_no=app_rec.application_no,
            student_name=stu_user.full_name if stu_user else st.register_no,
            register_no=st.register_no if st else "N/A",
            department_name=dept.name if dept else "Engineering",
            current_year=st.current_year if st else 1,
            current_semester=st.current_semester if st else 1,
            certificate_type=app_rec.certificate_type,
            purpose=app_rec.purpose,
            verifier_name=verifier.full_name if verifier else "Academic Office",
            cgpa=latest_gpa.cgpa if latest_gpa else 0.0,
        )
        app_rec.generated_cert_path = str(pdf_path)
        db.commit()

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"{app_rec.application_no}.pdf",
    )


@router.get("/applications/{app_id}/document")
def download_supporting_document(
    app_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app_rec = db.query(CertificateApplication).filter(CertificateApplication.id == app_id).first()
    if not app_rec or not app_rec.supporting_doc_path:
        raise HTTPException(status_code=404, detail="Supporting document not found.")
    if current_user.role == "student":
        own = db.query(Student).filter(Student.user_id == current_user.id).first()
        if not own or own.id != app_rec.student_id:
            raise HTTPException(status_code=403, detail="Access denied.")
    p = Path(app_rec.supporting_doc_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="File not found on disk.")
    return FileResponse(path=str(p), filename=app_rec.supporting_doc_name or p.name)

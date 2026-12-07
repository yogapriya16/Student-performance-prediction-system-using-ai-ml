"""Machine Learning performance prediction & Academic Risk Detection routes."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.academic_calc import analyze_academic_risk
from backend.database import get_db
from backend.models import Student, User
from backend.security import get_current_user, require_roles
from backend.services import run_and_store_student_prediction, serialize_student_profile
from src.academic_ml import (
    ensure_academic_models_ready,
    predict_academic_student,
    train_academic_ml_models,
)
from src.config import METRICS_PATH

router = APIRouter(prefix="/api/ml", tags=["Machine Learning & Risk"])


class CustomPredictionRequest(BaseModel):
    prev_semester_gpa: float = Field(..., ge=0.0, le=10.0)
    current_internal_marks: float = Field(..., ge=0.0, le=25.0)
    attendance_pct: float = Field(..., ge=0.0, le=100.0)
    prev_semester_marks: float = Field(..., ge=0.0, le=100.0)
    assignment_performance: float = Field(..., ge=0.0, le=100.0)
    num_backlogs: int = Field(..., ge=0, le=12)
    subject_wise_avg: float = Field(..., ge=0.0, le=100.0)
    semester_number: int = Field(..., ge=1, le=8)
    prev_academic_history_cgpa: float = Field(..., ge=0.0, le=10.0)


@router.get("/metrics")
def get_ml_metrics(current_user: User = Depends(get_current_user)):
    academic_metrics = ensure_academic_models_ready()
    uci_metrics = None
    if METRICS_PATH.exists():
        try:
            uci_metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
        except Exception:
            uci_metrics = None
    return {
        "academic_ml": academic_metrics,
        "uci_benchmark": uci_metrics,
    }


@router.post("/retrain")
def retrain_academic_ml(current_user: User = Depends(require_roles("admin"))):
    metrics = train_academic_ml_models(force_retrain=True)
    return {"message": "Academic ML pipeline retrained and evaluated successfully.", "metrics": metrics}


@router.post("/predict/{student_id}")
def predict_for_student(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    if current_user.role == "student" and student.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Students may only run predictions on their own profile.")
    pred = run_and_store_student_prediction(db, student)
    return {"student": serialize_student_profile(db, student), "prediction": pred}


@router.post("/predict-custom")
def predict_custom_scenario(
    req: CustomPredictionRequest,
    current_user: User = Depends(get_current_user),
):
    return predict_academic_student(req.model_dump())


@router.get("/risk/{student_id}")
def get_student_risk(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    if current_user.role == "student" and student.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Students may only inspect their own academic risk.")
    return analyze_academic_risk(db, student.id)


@router.get("/risk-overview")
def get_risk_overview(
    current_user: User = Depends(require_roles("faculty", "admin")),
    db: Session = Depends(get_db),
):
    students = db.query(Student).order_by(Student.register_no).all()
    items = []
    distribution = {"Low Risk": 0, "Medium Risk": 0, "High Risk": 0}
    for st in students:
        risk = analyze_academic_risk(db, st.id)
        distribution[risk["risk_level"]] = distribution.get(risk["risk_level"], 0) + 1
        items.append({
            "student": serialize_student_profile(db, st),
            "risk": risk,
        })
    return {"distribution": distribution, "students": items}

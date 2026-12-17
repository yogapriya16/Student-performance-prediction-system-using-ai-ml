"""Application configuration, paths, security settings, and academic defaults."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_PROCESSED_DIR = DATA_DIR / "processed"
UPLOADS_DIR = DATA_DIR / "uploads"
CERTIFICATES_UPLOAD_DIR = UPLOADS_DIR / "certificates"
GENERATED_CERTS_DIR = UPLOADS_DIR / "generated_certificates"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"

# Main normalized SQLAlchemy SQLite database (separate from legacy academic_records.db so existing Streamlit tests stay intact)
APP_DB_PATH = DATA_PROCESSED_DIR / "smart_academic_system.db"
_raw_db_url = os.environ.get("DATABASE_URL", f"sqlite:///{APP_DB_PATH.as_posix()}")
if _raw_db_url.startswith("postgres://"):
    _raw_db_url = _raw_db_url.replace("postgres://", "postgresql://", 1)
DATABASE_URL = _raw_db_url

JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "smart-academic-ai-dev-secret-key-2026-change-in-prod")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", "480"))

ACADEMIC_ML_METRICS_PATH = REPORTS_DIR / "academic_ml_metrics.json"
ACADEMIC_SYNTHETIC_DATASET_PATH = DATA_PROCESSED_DIR / "synthetic_academic_dataset.csv"
ACADEMIC_REGRESSOR_PATH = MODELS_DIR / "academic_best_regressor.joblib"
ACADEMIC_CLASSIFIER_PATH = MODELS_DIR / "academic_best_classifier.joblib"
FRAUD_ISOLATION_FOREST_PATH = MODELS_DIR / "login_isolation_forest.joblib"

# Optional external LLM key (falls back cleanly to DB-integrated rule-based Smart Academic Assistant when unset)
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

DEFAULT_GRADE_BOUNDARIES = [
    {"grade": "O", "min_marks": 90, "max_marks": 100, "grade_point": 10.0, "label": "Outstanding"},
    {"grade": "A+", "min_marks": 80, "max_marks": 89.99, "grade_point": 9.0, "label": "Excellent"},
    {"grade": "A", "min_marks": 70, "max_marks": 79.99, "grade_point": 8.0, "label": "Very Good"},
    {"grade": "B+", "min_marks": 60, "max_marks": 69.99, "grade_point": 7.0, "label": "Good"},
    {"grade": "B", "min_marks": 50, "max_marks": 59.99, "grade_point": 6.0, "label": "Above Average"},
    {"grade": "C", "min_marks": 40, "max_marks": 49.99, "grade_point": 5.0, "label": "Pass"},
    {"grade": "F", "min_marks": 0, "max_marks": 39.99, "grade_point": 0.0, "label": "Fail"},
]

DEFAULT_INTERNAL_RULE = {
    "test1_weight": 0.2,       # max 25 * 0.2 -> 5, or average of 3 tests (max 15) + assignment(5) + attendance(3) + practical(2) = 25
    "test_avg_max": 15.0,      # Average of Test 1, Test 2, Test 3 (each out of 25) scaled to 15
    "assignment_max": 5.0,     # Assignment out of 5
    "attendance_max": 3.0,     # Attendance marks out of 3
    "practical_max": 2.0,      # Practical/Lab marks out of 2
    "total_internal_max": 25.0,
    "external_max": 75.0,
    "pass_total_min": 40.0,
    "pass_external_min": 26.0,
}

DEFAULT_ATTENDANCE_RULE = {
    "minimum_percentage": 75.0,
    "warning_percentage": 80.0,
}

DEFAULT_SECURITY_RULE = {
    "max_failed_attempts": 5,
    "lockout_minutes": 15,
    "unusual_hour_start": 0,
    "unusual_hour_end": 5,
    "isolation_forest_min_samples": 20,
}

for _dir in (DATA_PROCESSED_DIR, CERTIFICATES_UPLOAD_DIR, GENERATED_CERTS_DIR, MODELS_DIR, REPORTS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

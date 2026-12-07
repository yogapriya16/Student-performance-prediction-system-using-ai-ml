# Testing & Validation Documentation

## Automated Test Suites

1. **`tests/test_pipeline.py`** (Preserved ML & Legacy Streamlit Verification)
   - Dataset validation (`students_combined.csv`: 1,044 UCI records).
   - Data cleaning, duplicate removal, missing value imputation, semicolon/comma CSV parsing.
   - Verification of all saved `.joblib` regression & classification pipelines and EDA plots.
   - SQLite academic calculations & Streamlit multi-page `AppTest` rendering.

2. **`tests/test_fullstack_api.py`** (Full-Stack FastAPI + SQLAlchemy + ML + Security E2E Suite)
   - `test_health_and_departments`: Verifies API startup and seeded departments.
   - `test_registration_and_password_reset_flow`: Validates user registration, forgot-password token generation, password reset, login with new password, and cleanup.
   - `test_rbac_and_student_dashboard_and_pdf`: Validates student dashboard KPIs from DB, PDF transcript generation, and 403 Forbidden enforcement on other students' records and admin routes.
   - `test_academic_calculations_results_internals_attendance`: Validates automatic internal total calculation (`(avg_test/25)*15 + assign + att + prac`), attendance percentage & threshold alerts, and credit-weighted GPA/CGPA calculation.
   - `test_ml_prediction_metrics_and_risk_detection`: Validates synthetic dataset metrics, 3-algorithm comparison, real model inference, 5 performance categories, what-if simulator, and High-Risk student detection.
   - `test_certificate_workflow_and_pdf_download`: Validates student certificate application with file upload, RBAC rejection of student self-approval, faculty approval, and official PDF generation/download.
   - `test_chatbot_rbac_and_db_responses`: Validates DB-backed CGPA query and privacy blocking when a student queries another student's register number.
   - `test_fraud_detection_lockout_and_admin_dashboard`: Validates repeated failed login lockout (`423 Locked`), security alert creation, admin account unlock, recovery login, institutional overview KPIs, PDF report, and CSV export.

## Frontend Build Validation
- `npm.cmd run build` (Vite + React 19 + Tailwind CSS v4 + Recharts + Mermaid): Verified clean bundle generation with 0 errors.

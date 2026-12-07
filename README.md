# AI-Powered Student Performance Prediction & Academic Analytics System

A complete full-stack **AI/ML Student Performance Prediction, Academic Analytics, Certificate Management, Smart Academic Assistant Chatbot, and Fraud Login Anomaly Detection** web application built with **React + Tailwind CSS + Recharts + Mermaid**, **FastAPI**, **SQLAlchemy ORM + SQLite**, and **Scikit-Learn**.

*(Note: The original Streamlit + UCI ML pipeline in `app/` and `src/` is also preserved and remains fully functional.)*

## Key Capabilities
1. **Authentication & RBAC**: JWT authentication, bcrypt password hashing, role-based access (`student`, `faculty`, `admin`), registration, password reset, profile management, and session tracking.
2. **Student, Faculty & Admin Dashboards**: Real-time DB-backed KPIs, Recharts visual analytics, department performance, risk distribution, and downloadable PDF/CSV reports.
3. **Academic & GPA/CGPA Engine**: Internal marks auto-calculation (Tests 1–3, Assignments, Attendance, Practicals), Semester Results CRUD + CSV bulk upload, Attendance tracking with configurable threshold alerts, and validated credit-weighted GPA & cumulative CGPA calculations.
4. **Machine Learning Performance Prediction & Risk Detection**:
   - Trained `Random Forest`, `Decision Tree`, and `Linear / Logistic Regression` pipelines (`src/academic_ml.py`) on a clearly labelled synthetic institutional demonstration dataset (1,200 rows, leakage-free 80/20 split, 5-fold CV) alongside the UCI Student Performance benchmark (`src/train.py`).
   - Predicts Next GPA, Expected GPA Range, 5 Performance Categories, and Academic Risk (`Low` / `Medium` / `High`) with personalized improvement recommendations.
5. **Certificate Management**: Student applications with supporting document upload, staff verification workflow (`Pending` / `Under Review` / `Approved` / `Rejected`), and official PDF certificate generation.
6. **Smart Academic Assistant Chatbot**: Role-scoped DB-integrated academic assistant (with optional OpenAI/Gemini API support when env key is set), chat history persistence, typing indicator, and quick prompts.
7. **Fraud Login & Security Anomaly Detection**: Tracks IP, device/browser/OS, login hour, failed attempts, account lockouts, and flags suspicious patterns using rule-based checks + Isolation Forest scoring for admin review.
8. **Project Documentation & 13 Mermaid Diagrams**: Interactive architecture, workflow, ER, and DFD Level 0/1 diagrams on the Documentation page.

## Project Structure
```text
student-performance-prediction/
├── backend/                  # FastAPI REST API, SQLAlchemy ORM (17 tables), Security, Chatbot, PDF Reports
├── frontend/                 # React 19 + Vite + Tailwind CSS v4 + Recharts + Lucide + Mermaid
├── src/                      # Academic ML pipeline (src/academic_ml.py) + preserved UCI ML & DB modules
├── app/                      # Preserved Streamlit prototype
├── docs/                     # Database Schema, API Documentation & Testing Documentation
├── data/                     # Raw UCI CSVs, processed synthetic dataset & SQLite DBs
├── models/                   # Saved .joblib ML & Isolation Forest models
├── reports/                  # Evaluation metrics JSON & EDA figures
├── tests/                    # Automated pytest suite (UCI ML + Full-Stack API & E2E integration tests)
└── requirements.txt
```

## Installation & Running

### 1. Backend Setup (FastAPI + ML)
```powershell
cd C:\Users\balaj\.gemini\antigravity\scratch\student-performance-prediction
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Train Academic ML models (already pre-trained in models/ & reports/)
python -m src.academic_ml

# Start FastAPI backend server on port 8000
uvicorn backend.main:app --reload --port 8000
```

### 2. Frontend Setup (React + Vite + Tailwind)
Open a second terminal:
```powershell
cd C:\Users\balaj\.gemini\antigravity\scratch\student-performance-prediction\frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173` in your browser. (API Swagger Docs: `http://127.0.0.1:8000/docs`)

### Demo Credentials
| Role | Username | Password |
|---|---|---|
| **Student (Top Performer)** | `student1` | `Student@123` |
| **Student (At-Risk)** | `student5` | `Student@123` |
| **Faculty** | `faculty1` | `Faculty@123` |
| **Administrator** | `admin` | `Admin@123` |

### 3. Run Automated Tests
```powershell
cd C:\Users\balaj\.gemini\antigravity\scratch\student-performance-prediction
.\.venv\Scripts\python.exe -m pytest -v
```

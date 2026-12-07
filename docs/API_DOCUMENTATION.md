# REST API Documentation

Interactive Swagger / OpenAPI docs are available automatically at `http://127.0.0.1:8000/docs` when the FastAPI backend is running.

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Register a student or faculty account with bcrypt-hashed password.
- `POST /api/auth/login` — Authenticate, run rule-based + Isolation Forest anomaly checks, enforce lockout, and issue JWT.
- `POST /api/auth/logout` — Deactivate current session token.
- `POST /api/auth/forgot-password` & `POST /api/auth/reset-password` — Token-based password reset flow.
- `GET /api/auth/me` & `PUT /api/auth/profile` — Fetch or update authenticated user profile.
- `GET /api/auth/login-history` — View authenticated user's recent login history.

## Academics (`/api/academics`)
- `GET /api/academics/student-dashboard` — Full student KPIs, GPA progression, marks, attendance, risk & ML prediction.
- `GET/POST/PUT/DELETE /api/academics/students` — Student CRUD (Staff/Admin).
- `GET/POST/PUT/DELETE /api/academics/departments` — Department CRUD.
- `GET/POST /api/academics/subjects` — Subject catalog.
- `GET/POST /api/academics/internal-marks` — Internal test/assignment/practical/attendance marks with auto-total.
- `GET/POST/DELETE /api/academics/results` & `POST /api/academics/results/upload-csv` — Semester results CRUD & bulk CSV import with automatic GPA/CGPA recalculation.
- `GET/POST /api/academics/attendance` — Attendance tracking with configurable threshold alerts.
- `GET /api/academics/gpa/{student_id}` — Credit-weighted GPA & cumulative CGPA calculation.
- `GET/PUT /api/academics/rules` — Configurable grade boundaries, internal weights, attendance & security policies.
- `GET /api/academics/report/{student_id}/pdf` — Downloadable Student Academic Analytics PDF report.

## Machine Learning & Risk (`/api/ml`)
- `GET /api/ml/metrics` — Model evaluation metrics (MAE, RMSE, R², Accuracy, Precision, Recall, F1, Confusion Matrix, Feature Importance).
- `POST /api/ml/retrain` — Admin trigger to retrain and re-evaluate all academic ML pipelines.
- `POST /api/ml/predict/{student_id}` — Predict GPA, expected range, performance category, and risk from DB records.
- `POST /api/ml/predict-custom` — Interactive 9-feature what-if ML prediction simulator.
- `GET /api/ml/risk/{student_id}` & `GET /api/ml/risk-overview` — Academic risk detection breakdown.

## Certificates (`/api/certificates`)
- `GET /api/certificates/types` — Institutional certificate catalog.
- `GET /api/certificates/applications` — Role-scoped certificate applications.
- `POST /api/certificates/apply` — Multipart form submission with optional supporting document upload.
- `PUT /api/certificates/applications/{id}/review` — Staff verification (`Pending` / `Under Review` / `Approved` / `Rejected`) + PDF generation on approval.
- `GET /api/certificates/applications/{id}/download` — Download generated official certificate PDF.

## Smart Academic Assistant (`/api/chatbot`)
- `GET /api/chatbot/history` — Retrieve persisted chat history.
- `POST /api/chatbot/message` — Context-aware DB-backed academic query (strictly RBAC-scoped).
- `DELETE /api/chatbot/history` — Clear conversation history.

## Admin & Security (`/api/admin`)
- `GET /api/admin/overview` — Institutional KPIs, department stats, risk distribution, semester trends.
- `GET/POST/PUT/DELETE /api/admin/faculty` — Faculty management.
- `GET /api/admin/security/logins` & `GET/PUT /api/admin/security/alerts` — Fraud & anomaly review center.
- `POST /api/admin/security/unlock-user/{user_id}` — Unlock locked user accounts.
- `GET /api/admin/report/pdf` & `GET /api/admin/export/students-csv` — Institutional PDF & CSV exports.

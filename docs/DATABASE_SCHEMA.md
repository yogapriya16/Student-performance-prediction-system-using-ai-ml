# Database Schema Documentation

The application uses **SQLAlchemy ORM** backed by **SQLite** (`data/processed/smart_academic_system.db`) with foreign keys enforced (`PRAGMA foreign_keys=ON`).

## Normalized Tables (17 Tables)

1. **`users`**: Authentication credentials (`username`, `email`, `password_hash` via bcrypt), `role` (`student` | `faculty` | `admin`), lockout tracking (`is_locked`, `locked_until`, `failed_login_attempts`), password reset tokens (`reset_token`, `reset_token_expires`).
2. **`departments`**: Academic departments (`code`, `name`, `hod_name`, `description`).
3. **`semesters`**: Institutional semester definitions (`semester_number` 1–10, `label`, `academic_year`, `is_active`).
4. **`students`**: Student profiles linked 1:1 to `users` and N:1 to `departments` (`register_no`, `admission_year`, `current_year`, `current_semester`, `section`, `study_hours_weekly`, `backlogs_count`).
5. **`faculty`**: Faculty profiles linked 1:1 to `users` and N:1 to `departments` (`employee_id`, `designation`, `specialization`).
6. **`subjects`**: Course catalog (`code`, `name`, `department_id`, `semester_number`, `credits`, `max_internal`, `max_external`, `pass_total_min`, `pass_external_min`).
7. **`internal_marks`**: Subject-wise internal assessments (`test1`, `test2`, `test3`, `assignment_marks`, `attendance_marks`, `practical_marks`, auto-calculated `total_internal`), unique per `(student_id, subject_id, semester_number)`.
8. **`semester_results`**: Subject-wise semester marks (`internal_marks`, `external_marks`, `total_marks`, `grade`, `grade_point`, `credits`, `pass_status`), unique per `(student_id, subject_id, semester_number)`.
9. **`attendance`**: Subject-wise and period-wise attendance (`working_days`, `present_days`, `absent_days`, `attendance_pct`), unique per `(student_id, subject_id, semester_number, month_label)`.
10. **`gpa_records`**: Validated semester GPA and cumulative CGPA progression (`total_credits`, `earned_credits`, `gpa`, `cgpa`, `percentage`, `backlogs_in_sem`).
11. **`certificates`**: Institutional certificate catalog (`code`, `name`, `description`, `requires_document`).
12. **`certificate_applications`**: Student certificate requests (`application_no`, `student_id`, `certificate_id`, `purpose`, `supporting_doc_path`, `generated_cert_path`, `status` in `Pending | Under Review | Approved | Rejected`, `remarks`, `verified_by`).
13. **`ml_predictions`**: Persisted ML inference snapshots (`model_name`, `predicted_gpa`, `expected_gpa_min`, `expected_gpa_max`, `performance_category`, `risk_level`, `confidence_score`, `feature_snapshot_json`, `recommendations_json`).
14. **`chat_history`**: Smart Academic Assistant conversation turns (`user_id`, `session_id`, `sender`, `message`, `intent`).
15. **`login_history`**: Authentication audit log (`user_id`, `username_attempted`, `success`, `ip_address`, `device_type`, `browser`, `os_name`, `location_label`, `login_hour`, `is_active_session`, `risk_score`, `is_suspicious`).
16. **`security_alerts`**: Flagged suspicious login alerts (`login_history_id`, `user_id`, `alert_type`, `severity`, `description`, `anomaly_reasons_json`, `status`, `reviewed_by`, `review_notes`).
17. **`academic_rules`**: Configurable institutional policies (`grade_boundaries`, `internal_rule`, `attendance_rule`, `security_rule`).

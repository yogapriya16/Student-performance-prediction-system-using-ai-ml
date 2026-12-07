"""SQLite academic data store, GPA/CGPA/attendance calculators, and ML academic predictor."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from src.config import DATA_PROCESSED_DIR, FEATURE_DEFAULTS
from src.predict import predict_student

ACADEMIC_DB_PATH = DATA_PROCESSED_DIR / "academic_records.db"
ATTENDANCE_THRESHOLD = 75.0
MAX_INTERNAL_TEST = 25.0
MAX_EXTERNAL_EXAM = 75.0
MAX_SUBJECT_TOTAL = 100.0


def _get_connection(db_path: Path = ACADEMIC_DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def score_to_grade_point(total_marks: float, pass_status: str) -> int:
    """Convert 0-100 subject marks to a 10-point university grade point."""
    if pass_status == "Fail":
        return 0
    if total_marks >= 90:
        return 10
    if total_marks >= 80:
        return 9
    if total_marks >= 70:
        return 8
    if total_marks >= 60:
        return 7
    if total_marks >= 50:
        return 6
    if total_marks >= 40:
        return 5
    return 0


def _seed_sample_data(conn: sqlite3.Connection) -> None:
    """Populate realistic multi-semester sample student records if database is empty."""
    students = [
        ("22CS101", "Aarav Sharma", "Computer Science & Engineering", 5, 3, "yes", "no", "yes"),
        ("22CS102", "Priya Nair", "Computer Science & Engineering", 5, 3, "yes", "no", "yes"),
        ("22AI103", "Yogapriya", "Artificial Intelligence & ML", 4, 3, "yes", "no", "yes"),
    ]
    conn.executemany(
        """
        INSERT INTO students (
            register_no, name, department, current_semester,
            studytime, famsup, schoolsup, higher
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        students,
    )

    # (register_no, semester, code, name, credits, t1/25, t2/25, t3/25, ext/75, working_days, attended)
    records = [
        # --- 22CS101 (Aarav Sharma — High Achiever, Sem 1-5, All Pass, >=88% Attendance) ---
        ("22CS101", 1, "CS101", "Programming in C", 4, 21, 22, 23, 62, 45, 42),
        ("22CS101", 1, "MA101", "Engineering Mathematics I", 4, 20, 21, 22, 60, 45, 41),
        ("22CS101", 1, "PH101", "Applied Physics", 3, 19, 20, 21, 58, 40, 37),
        ("22CS101", 2, "CS201", "Data Structures", 4, 22, 23, 24, 65, 48, 45),
        ("22CS101", 2, "MA201", "Discrete Mathematics", 4, 21, 22, 22, 61, 46, 43),
        ("22CS101", 2, "EC201", "Digital Logic", 3, 20, 21, 22, 59, 42, 39),
        ("22CS101", 3, "CS301", "Algorithms", 4, 22, 24, 23, 66, 50, 47),
        ("22CS101", 3, "CS302", "Database Systems", 4, 21, 22, 24, 63, 48, 45),
        ("22CS101", 3, "CS303", "Computer Organization", 3, 20, 21, 22, 60, 44, 41),
        ("22CS101", 4, "CS401", "Operating Systems", 4, 23, 22, 24, 66, 50, 48),
        ("22CS101", 4, "CS402", "Computer Networks", 4, 22, 23, 23, 64, 48, 44),
        ("22CS101", 4, "CS403", "Software Engineering", 3, 21, 22, 23, 62, 42, 40),
        ("22CS101", 5, "CS501", "Machine Learning", 4, 23, 24, 24, 68, 52, 50),
        ("22CS101", 5, "CS502", "Artificial Intelligence", 4, 22, 23, 24, 66, 50, 47),
        ("22CS101", 5, "CS503", "Cloud Computing", 3, 21, 22, 23, 62, 46, 43),
        ("22CS101", 5, "CS504", "Compiler Design", 4, 20, 22, 21, 60, 48, 43),
        ("22CS101", 5, "MA501", "Probability & Statistics", 3, 22, 23, 23, 64, 44, 41),

        # --- 22CS102 (Priya Nair — Good Performer, Sem 1-5, All Pass, >=80% Attendance) ---
        ("22CS102", 1, "CS101", "Programming in C", 4, 19, 20, 21, 56, 45, 40),
        ("22CS102", 1, "MA101", "Engineering Mathematics I", 4, 18, 19, 20, 54, 45, 39),
        ("22CS102", 1, "PH101", "Applied Physics", 3, 18, 19, 19, 52, 40, 35),
        ("22CS102", 2, "CS201", "Data Structures", 4, 20, 21, 21, 58, 48, 43),
        ("22CS102", 2, "MA201", "Discrete Mathematics", 4, 19, 20, 20, 55, 46, 40),
        ("22CS102", 2, "EC201", "Digital Logic", 3, 19, 20, 21, 56, 42, 37),
        ("22CS102", 3, "CS301", "Algorithms", 4, 20, 21, 22, 59, 50, 44),
        ("22CS102", 3, "CS302", "Database Systems", 4, 21, 21, 22, 60, 48, 43),
        ("22CS102", 3, "CS303", "Computer Organization", 3, 18, 19, 20, 54, 44, 38),
        ("22CS102", 4, "CS401", "Operating Systems", 4, 20, 21, 21, 58, 50, 44),
        ("22CS102", 4, "CS402", "Computer Networks", 4, 20, 21, 22, 59, 48, 42),
        ("22CS102", 4, "CS403", "Software Engineering", 3, 21, 22, 22, 61, 42, 38),
        ("22CS102", 5, "CS501", "Machine Learning", 4, 21, 22, 23, 62, 52, 47),
        ("22CS102", 5, "CS502", "Artificial Intelligence", 4, 20, 21, 22, 60, 50, 44),
        ("22CS102", 5, "CS503", "Cloud Computing", 3, 19, 20, 21, 57, 46, 40),
        ("22CS102", 5, "CS504", "Compiler Design", 4, 18, 19, 20, 55, 48, 41),
        ("22CS102", 5, "MA501", "Probability & Statistics", 3, 20, 20, 21, 58, 44, 39),

        # --- 22AI103 (Rohan Verma — Good Standing, Sem 1-4, All Pass, >=82% Attendance) ---
        ("22AI103", 1, "AI101", "Python Programming", 4, 20, 21, 22, 58, 45, 40),
        ("22AI103", 1, "MA101", "Linear Algebra", 4, 19, 20, 20, 55, 45, 39),
        ("22AI103", 1, "CS102", "Computer Fundamentals", 3, 19, 20, 21, 56, 40, 36),
        ("22AI103", 2, "AI201", "Data Structures", 4, 20, 21, 22, 59, 48, 42),
        ("22AI103", 2, "MA201", "Calculus & Optimization", 4, 18, 19, 20, 54, 46, 39),
        ("22AI103", 2, "CS202", "Web Technologies", 3, 21, 22, 22, 60, 42, 38),
        ("22AI103", 3, "AI301", "Statistical Learning", 4, 20, 21, 21, 58, 50, 44),
        ("22AI103", 3, "AI302", "Database Management", 4, 21, 22, 22, 61, 48, 43),
        ("22AI103", 3, "AI303", "Object-Oriented Systems", 3, 19, 20, 21, 57, 44, 39),
        ("22AI103", 4, "AI401", "Machine Learning Foundations", 4, 21, 22, 23, 62, 50, 45),
        ("22AI103", 4, "AI402", "Deep Learning Intro", 4, 20, 21, 22, 59, 48, 42),
        ("22AI103", 4, "AI403", "Data Visualization", 3, 22, 22, 23, 63, 44, 40),
        ("22AI103", 4, "AI404", "Operating Systems", 4, 19, 20, 21, 56, 46, 40),
        ("22AI103", 4, "AI405", "Ethics in AI", 2, 21, 22, 22, 61, 36, 33),
    ]
    conn.executemany(
        """
        INSERT INTO academic_records (
            register_no, semester, subject_code, subject_name, credits,
            test1, test2, test3, external_marks, working_days, days_attended
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        records,
    )
    conn.commit()


def ensure_academic_db(db_path: Path = ACADEMIC_DB_PATH) -> None:
    """Create SQLite tables if missing and seed realistic sample records if empty."""
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                register_no TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                current_semester INTEGER NOT NULL,
                studytime INTEGER NOT NULL DEFAULT 2,
                famsup TEXT NOT NULL DEFAULT 'yes',
                schoolsup TEXT NOT NULL DEFAULT 'no',
                higher TEXT NOT NULL DEFAULT 'yes'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS academic_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                register_no TEXT NOT NULL,
                semester INTEGER NOT NULL,
                subject_code TEXT NOT NULL,
                subject_name TEXT NOT NULL,
                credits INTEGER NOT NULL DEFAULT 3,
                test1 REAL NOT NULL,
                test2 REAL NOT NULL,
                test3 REAL NOT NULL,
                external_marks REAL NOT NULL,
                working_days INTEGER NOT NULL,
                days_attended INTEGER NOT NULL,
                FOREIGN KEY (register_no) REFERENCES students(register_no),
                UNIQUE(register_no, semester, subject_code)
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        if count == 0:
            _seed_sample_data(conn)


def list_students(db_path: Path = ACADEMIC_DB_PATH) -> list[dict]:
    """Return all registered students ordered by register_no."""
    ensure_academic_db(db_path)
    with _get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM students ORDER BY register_no").fetchall()
    return [dict(r) for r in rows]


def get_student(register_no: str, db_path: Path = ACADEMIC_DB_PATH) -> dict | None:
    """Fetch a single student profile by register number."""
    ensure_academic_db(db_path)
    with _get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM students WHERE register_no = ?", (register_no,)).fetchone()
    return dict(row) if row else None


def upsert_student(
    register_no: str,
    name: str,
    department: str,
    current_semester: int,
    studytime: int = 2,
    famsup: str = "yes",
    schoolsup: str = "no",
    higher: str = "yes",
    db_path: Path = ACADEMIC_DB_PATH,
) -> None:
    """Insert or update a student profile."""
    ensure_academic_db(db_path)
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO students (
                register_no, name, department, current_semester,
                studytime, famsup, schoolsup, higher
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(register_no) DO UPDATE SET
                name = excluded.name,
                department = excluded.department,
                current_semester = excluded.current_semester,
                studytime = excluded.studytime,
                famsup = excluded.famsup,
                schoolsup = excluded.schoolsup,
                higher = excluded.higher
            """,
            (register_no.strip(), name.strip(), department.strip(), int(current_semester), int(studytime), famsup, schoolsup, higher),
        )
        conn.commit()


def upsert_subject_record(
    register_no: str,
    semester: int,
    subject_code: str,
    subject_name: str,
    credits: int,
    test1: float,
    test2: float,
    test3: float,
    external_marks: float,
    working_days: int,
    days_attended: int,
    db_path: Path = ACADEMIC_DB_PATH,
) -> None:
    """Insert or update a subject's internal marks, semester marks, and attendance."""
    ensure_academic_db(db_path)
    attended = min(max(int(days_attended), 0), max(int(working_days), 0))
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO academic_records (
                register_no, semester, subject_code, subject_name, credits,
                test1, test2, test3, external_marks, working_days, days_attended
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(register_no, semester, subject_code) DO UPDATE SET
                subject_name = excluded.subject_name,
                credits = excluded.credits,
                test1 = excluded.test1,
                test2 = excluded.test2,
                test3 = excluded.test3,
                external_marks = excluded.external_marks,
                working_days = excluded.working_days,
                days_attended = excluded.days_attended
            """,
            (
                register_no.strip(),
                int(semester),
                subject_code.strip().upper(),
                subject_name.strip(),
                int(credits),
                float(min(max(test1, 0), MAX_INTERNAL_TEST)),
                float(min(max(test2, 0), MAX_INTERNAL_TEST)),
                float(min(max(test3, 0), MAX_INTERNAL_TEST)),
                float(min(max(external_marks, 0), MAX_EXTERNAL_EXAM)),
                int(max(working_days, 1)),
                attended,
            ),
        )
        conn.commit()


def _enrich_records_df(df: pd.DataFrame) -> pd.DataFrame:
    """Compute internal averages, total marks, pass/fail, grade points, and attendance %."""
    if df.empty:
        return df
    out = df.copy()
    out["internal_avg"] = ((out["test1"] + out["test2"] + out["test3"]) / 3.0).round(2)
    out["internal_pct"] = ((out["internal_avg"] / MAX_INTERNAL_TEST) * 100.0).round(2)
    out["total_marks"] = (out["internal_avg"] + out["external_marks"]).round(2)
    out["pass_status"] = out.apply(
        lambda r: "Pass" if (r["total_marks"] >= 40.0 and r["external_marks"] >= 26.0) else "Fail",
        axis=1,
    )
    out["grade_point"] = out.apply(
        lambda r: score_to_grade_point(r["total_marks"], r["pass_status"]),
        axis=1,
    )
    out["attendance_pct"] = ((out["days_attended"] / out["working_days"].replace(0, 1)) * 100.0).round(2)
    out["below_75"] = out["attendance_pct"] < ATTENDANCE_THRESHOLD
    return out


def get_student_records(register_no: str, db_path: Path = ACADEMIC_DB_PATH) -> pd.DataFrame:
    """Return all enriched academic records across semesters for a student."""
    ensure_academic_db(db_path)
    with _get_connection(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT * FROM academic_records WHERE register_no = ? ORDER BY semester, subject_code",
            conn,
            params=(register_no,),
        )
    return _enrich_records_df(df)


def compute_student_academic_summary(
    register_no: str,
    semester: int | None = None,
    db_path: Path = ACADEMIC_DB_PATH,
) -> dict:
    """Compute complete semester & cumulative academic summary from SQLite records."""
    student = get_student(register_no, db_path=db_path)
    if student is None:
        raise ValueError(f"Student '{register_no}' not found.")

    all_df = get_student_records(register_no, db_path=db_path)
    available_sems = sorted(all_df["semester"].unique().tolist()) if not all_df.empty else [student["current_semester"]]
    target_sem = semester if semester in available_sems else (available_sems[-1] if available_sems else student["current_semester"])

    sem_df = all_df[all_df["semester"] == target_sem].copy() if not all_df.empty else pd.DataFrame()

    # Semester-wise GPA and cumulative CGPA progression
    gpa_rows = []
    cum_weighted_points = 0.0
    cum_credits = 0
    for sem in available_sems:
        s_df = all_df[all_df["semester"] == sem]
        sem_credits = int(s_df["credits"].sum())
        sem_weighted = float((s_df["grade_point"] * s_df["credits"]).sum())
        sem_gpa = round(sem_weighted / sem_credits, 2) if sem_credits > 0 else 0.0

        cum_weighted_points += sem_weighted
        cum_credits += sem_credits
        cum_cgpa = round(cum_weighted_points / cum_credits, 2) if cum_credits > 0 else 0.0

        sem_total_obtained = float(s_df["total_marks"].sum())
        sem_total_max = float(len(s_df) * MAX_SUBJECT_TOTAL)
        sem_pct = round((sem_total_obtained / sem_total_max) * 100.0, 2) if sem_total_max > 0 else 0.0

        gpa_rows.append({
            "semester": int(sem),
            "credits": sem_credits,
            "gpa": sem_gpa,
            "cgpa": cum_cgpa,
            "semester_pct": sem_pct,
            "subjects_passed": int((s_df["pass_status"] == "Pass").sum()),
            "subjects_failed": int((s_df["pass_status"] == "Fail").sum()),
        })

    gpa_df = pd.DataFrame(gpa_rows)
    current_cgpa = float(gpa_df.iloc[-1]["cgpa"]) if not gpa_df.empty else 0.0
    selected_gpa = float(gpa_df.loc[gpa_df["semester"] == target_sem, "gpa"].iloc[0]) if not gpa_df.empty else 0.0

    # Selected semester aggregations
    if not sem_df.empty:
        avg_internal = round(float(sem_df["internal_avg"].mean()), 2)
        avg_internal_pct = round((avg_internal / MAX_INTERNAL_TEST) * 100.0, 2)
        total_marks_obtained = round(float(sem_df["total_marks"].sum()), 2)
        total_marks_max = round(float(len(sem_df) * MAX_SUBJECT_TOTAL), 2)
        semester_pct = round((total_marks_obtained / total_marks_max) * 100.0, 2) if total_marks_max > 0 else 0.0
        total_working_days = int(sem_df["working_days"].sum())
        total_attended_days = int(sem_df["days_attended"].sum())
        overall_attendance_pct = round((total_attended_days / total_working_days) * 100.0, 2) if total_working_days > 0 else 0.0
        low_attendance_subjects = sem_df.loc[sem_df["below_75"], ["subject_code", "subject_name", "attendance_pct"]].to_dict(orient="records")
        passed_count = int((sem_df["pass_status"] == "Pass").sum())
        failed_count = int((sem_df["pass_status"] == "Fail").sum())
    else:
        avg_internal = 0.0
        avg_internal_pct = 0.0
        total_marks_obtained = 0.0
        total_marks_max = 0.0
        semester_pct = 0.0
        total_working_days = 0
        total_attended_days = 0
        overall_attendance_pct = 0.0
        low_attendance_subjects = []
        passed_count = 0
        failed_count = 0

    total_backlogs = int((all_df["pass_status"] == "Fail").sum()) if not all_df.empty else 0

    return {
        "student": student,
        "selected_semester": int(target_sem),
        "available_semesters": available_sems,
        "semester_df": sem_df,
        "all_records_df": all_df,
        "gpa_df": gpa_df,
        "avg_internal": avg_internal,
        "avg_internal_pct": avg_internal_pct,
        "total_marks_obtained": total_marks_obtained,
        "total_marks_max": total_marks_max,
        "semester_pct": semester_pct,
        "selected_gpa": selected_gpa,
        "current_cgpa": current_cgpa,
        "total_working_days": total_working_days,
        "total_attended_days": total_attended_days,
        "overall_attendance_pct": overall_attendance_pct,
        "low_attendance_subjects": low_attendance_subjects,
        "passed_count": passed_count,
        "failed_count": failed_count,
        "total_backlogs": total_backlogs,
    }


def predict_academic_performance_ml(
    summary: dict,
    studytime_override: int | None = None,
    famsup_override: str | None = None,
    schoolsup_override: str | None = None,
    higher_override: str | None = None,
) -> dict:
    """Predict Good/Average/Low academic performance using trained ML models + student's real metrics."""
    student = summary["student"]
    sem_df = summary["semester_df"]

    # Map real academic metrics (0-100 scale) onto UCI 0-20 scale for G1 & G2
    g1_scaled = int(round(min(max((summary["avg_internal_pct"] / 100.0) * 20.0, 0.0), 20.0)))
    g2_scaled = int(round(min(max((summary["semester_pct"] / 100.0) * 20.0, 0.0), 20.0)))

    missed_days = max(summary["total_working_days"] - summary["total_attended_days"], 0)
    absences_scaled = int(min(missed_days, 93))
    failures_scaled = int(min(summary["total_backlogs"], 4))

    ml_features = dict(
        FEATURE_DEFAULTS,
        subject="math",
        studytime=int(studytime_override if studytime_override is not None else student.get("studytime", 2)),
        failures=failures_scaled,
        absences=absences_scaled,
        famsup=str(famsup_override or student.get("famsup", "yes")),
        schoolsup=str(schoolsup_override or student.get("schoolsup", "no")),
        higher=str(higher_override or student.get("higher", "yes")),
        G1=g1_scaled,
        G2=g2_scaled,
    )

    ml_pred = predict_student(ml_features, include_prior_grades=True)
    predicted_pct = ml_pred["predicted_percentage"]

    if predicted_pct >= 70.0 and summary["current_cgpa"] >= 7.0:
        performance_band = "Good Performance"
    elif predicted_pct >= 50.0 and ml_pred["pass_probability_pct"] >= 50.0:
        performance_band = "Average Performance"
    else:
        performance_band = "Low Performance (At-Risk)"

    # Build targeted academic improvement recommendations across Marks, CGPA, and Attendance
    suggestions: list[dict] = []

    if not sem_df.empty:
        weak_subjects = sem_df.sort_values("total_marks").head(2)
        low_mark_names = [
            f"{r['subject_name']} ({r['total_marks']:.1f}/100)"
            for _, r in weak_subjects.iterrows()
            if r["total_marks"] < 60.0
        ]
        if low_mark_names:
            suggestions.append({
                "area": "Marks",
                "advice": f"Prioritize targeted revision and past-paper practice in: {', '.join(low_mark_names)}.",
            })

        low_internal = sem_df[sem_df["internal_avg"] < 15.0]
        if not low_internal.empty:
            names = ", ".join(low_internal["subject_name"].tolist())
            suggestions.append({
                "area": "Internal Assessments",
                "advice": f"Average internal score is below 60% in {names} — aim for >=18/25 on upcoming internal tests.",
            })

    if summary["current_cgpa"] < 6.5 or summary["total_backlogs"] > 0:
        suggestions.append({
            "area": "CGPA",
            "advice": (
                f"Current CGPA is {summary['current_cgpa']:.2f} with {summary['total_backlogs']} backlog(s). "
                "Focus on high-credit courses (4 credits) and clear backlogs first to lift cumulative CGPA."
            ),
        })
    elif summary["current_cgpa"] < 8.0:
        suggestions.append({
            "area": "CGPA",
            "advice": f"CGPA is {summary['current_cgpa']:.2f}. Improving 4-credit subjects into the 80+ range can push CGPA above 8.0.",
        })

    if summary["low_attendance_subjects"]:
        names = ", ".join(
            f"{item['subject_name']} ({item['attendance_pct']:.1f}%)"
            for item in summary["low_attendance_subjects"]
        )
        suggestions.append({
            "area": "Attendance",
            "advice": f"Attendance is below the 75% requirement in: {names}. Attend upcoming classes consistently to avoid exam debarment.",
        })
    elif summary["overall_attendance_pct"] < 80.0:
        suggestions.append({
            "area": "Attendance",
            "advice": f"Overall attendance is {summary['overall_attendance_pct']:.1f}%. Maintain a buffer above 80% to stay safe from the 75% cutoff.",
        })

    for tip in ml_pred["recommendations"]:
        suggestions.append({"area": "ML Study Habit Insight", "advice": tip})

    return {
        "performance_band": performance_band,
        "predicted_g3": ml_pred["predicted_g3"],
        "predicted_percentage": predicted_pct,
        "pass_probability_pct": ml_pred["pass_probability_pct"],
        "predicted_grade_tier": ml_pred["predicted_grade_tier"],
        "grade_tier_probabilities": ml_pred["grade_tier_probabilities"],
        "risk_level": ml_pred["risk_level"],
        "ml_input_snapshot": {
            "G1 (Internal Scaled 0-20)": g1_scaled,
            "G2 (Semester Scaled 0-20)": g2_scaled,
            "Absences": absences_scaled,
            "Backlogs/Failures": failures_scaled,
            "Study Time Level": ml_features["studytime"],
        },
        "suggestions": suggestions,
    }

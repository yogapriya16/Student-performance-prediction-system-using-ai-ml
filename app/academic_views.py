"""Modular Streamlit UI views for Student Academic Performance Monitoring & Prediction."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.academic_charts import (
    make_attendance_pie_chart,
    make_attendance_subject_chart,
    make_cgpa_progress_chart,
    make_grade_probability_chart,
    make_internal_marks_bar_chart,
    make_semester_marks_bar_chart,
)
from src.academic_db import (
    MAX_EXTERNAL_EXAM,
    MAX_INTERNAL_TEST,
    predict_academic_performance_ml,
    upsert_student,
    upsert_subject_record,
)
from src.config import GRADE_TIER_LABELS


def render_student_header(summary: dict) -> None:
    """Render responsive student identity banner and equal-height academic KPI cards."""
    student = summary["student"]
    initials = "".join(part[0] for part in student["name"].split()[:2]).upper() or "ST"
    backlog_class = "status-pill-ok" if summary["total_backlogs"] == 0 else "status-pill-alert"
    backlog_text = "0 Backlogs (All Clear)" if summary["total_backlogs"] == 0 else f"{summary['total_backlogs']} Backlog(s)"

    st.markdown(
        f"""
        <div class="profile-banner">
            <div class="profile-left">
                <div class="profile-avatar">{initials}</div>
                <div>
                    <div class="profile-eyebrow">STUDENT ACADEMIC PROFILE</div>
                    <div class="profile-name">{student['name']}</div>
                    <div class="profile-meta">
                        <span><strong>Register No:</strong> {student['register_no']}</span>
                        <span><strong>Department:</strong> {student['department']}</span>
                        <span><strong>Current Semester:</strong> Sem {student['current_semester']}</span>
                    </div>
                </div>
            </div>
            <div class="profile-right">
                <span class="status-pill status-pill-neutral">Viewing Semester {summary['selected_semester']}</span>
                <span class="status-pill {backlog_class}">{backlog_text}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4, gap="medium")
    k1.metric(
        "Avg Internal Marks",
        f"{summary['avg_internal']:.2f} / 25",
        f"{summary['avg_internal_pct']:.1f}%",
    )
    k2.metric(
        f"Sem {summary['selected_semester']} Marks",
        f"{summary['total_marks_obtained']:.0f} / {summary['total_marks_max']:.0f}",
        f"{summary['semester_pct']:.1f}%",
    )
    k3.metric(
        "Current CGPA",
        f"{summary['current_cgpa']:.2f} / 10",
        f"Sem {summary['selected_semester']} GPA: {summary['selected_gpa']:.2f}",
    )
    att_delta = (
        f"{len(summary['low_attendance_subjects'])} subject(s) < 75%"
        if summary["low_attendance_subjects"]
        else "All subjects >= 75%"
    )
    k4.metric(
        "Attendance Percentage",
        f"{summary['overall_attendance_pct']:.1f}%",
        att_delta,
        delta_color="inverse" if summary["low_attendance_subjects"] else "normal",
    )


def render_student_dashboard_overview(summary: dict) -> None:
    """Render the unified Student Academic Performance Dashboard in an aligned grid."""
    st.markdown("### Student Academic Performance Dashboard")
    render_student_header(summary)

    sem_df = summary["semester_df"]
    gpa_df = summary["gpa_df"]

    if summary["low_attendance_subjects"]:
        names = ", ".join(
            f"{s['subject_name']} ({s['attendance_pct']:.1f}%)"
            for s in summary["low_attendance_subjects"]
        )
        st.warning(f"Attendance Alert (< 75%): {names}")

    if not sem_df.empty:
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            with st.container(border=True):
                st.plotly_chart(make_semester_marks_bar_chart(sem_df), use_container_width=True)
        with c2:
            with st.container(border=True):
                st.plotly_chart(
                    make_attendance_pie_chart(summary["total_attended_days"], summary["total_working_days"]),
                    use_container_width=True,
                )

    if not gpa_df.empty:
        with st.container(border=True):
            st.plotly_chart(make_cgpa_progress_chart(gpa_df), use_container_width=True)

    # Embedded ML Academic Prediction Snapshot
    with st.container(border=True):
        st.markdown("#### AI/ML Academic Performance Snapshot")
        pred = predict_academic_performance_ml(summary)
        p1, p2, p3 = st.columns(3, gap="medium")
        p1.metric("ML Performance Category", pred["performance_band"])
        p2.metric("Predicted Final Score", f"{pred['predicted_g3']} / 20", f"{pred['predicted_percentage']}%")
        p3.metric("Pass Probability", f"{pred['pass_probability_pct']}%", f"Tier {pred['predicted_grade_tier']}")

        st.markdown("##### Key Recommendations")
        for item in pred["suggestions"][:3]:
            st.info(f"**{item['area']}**: {item['advice']}")

    with st.expander("Register / Add a New Student Profile"):
        with st.form("add_student_form"):
            c1, c2 = st.columns(2, gap="medium")
            reg_no = c1.text_input("Register Number", placeholder="e.g., 22CS104")
            name = c2.text_input("Student Name", placeholder="e.g., Ananya Rao")
            c3, c4 = st.columns(2, gap="medium")
            dept = c3.text_input("Department", value="Computer Science & Engineering")
            cur_sem = c4.number_input("Current Semester", min_value=1, max_value=8, value=1)
            c5, c6, c7 = st.columns(3, gap="medium")
            study = c5.selectbox("Weekly Study Time", [1, 2, 3, 4], index=2)
            famsup = c6.selectbox("Family Support", ["yes", "no"], index=0)
            higher = c7.selectbox("Higher Ed Goal", ["yes", "no"], index=0)

            if st.form_submit_button("Save Student Profile", type="primary", use_container_width=True):
                if reg_no.strip() and name.strip():
                    upsert_student(reg_no, name, dept, int(cur_sem), int(study), famsup, "no", higher)
                    st.success(f"Saved student {name} ({reg_no}). Add subjects in Internal Marks or Attendance tabs.")
                    st.rerun()
                else:
                    st.error("Please provide both Register Number and Student Name.")


def render_internal_marks_page(summary: dict) -> None:
    """Render subject-wise Internal Test 1, 2, 3, Average Internal, chart, and editor."""
    st.markdown("### Student Internal Assessment Marks")
    render_student_header(summary)
    sem_df = summary["semester_df"]

    if not sem_df.empty:
        display_df = sem_df[
            ["subject_code", "subject_name", "test1", "test2", "test3", "internal_avg", "internal_pct"]
        ].rename(
            columns={
                "subject_code": "Code",
                "subject_name": "Subject",
                "test1": "Test 1 (/25)",
                "test2": "Test 2 (/25)",
                "test3": "Test 3 (/25)",
                "internal_avg": "Average (/25)",
                "internal_pct": "Internal %",
            }
        )
        with st.container(border=True):
            st.markdown("#### Subject-wise Internal Test Breakdown")
            st.dataframe(display_df, use_container_width=True, hide_index=True)

        with st.container(border=True):
            st.plotly_chart(make_internal_marks_bar_chart(sem_df), use_container_width=True)
    else:
        st.info("No subjects recorded for this semester yet. Add a subject below.")

    with st.expander("Add or Update Subject Internal Marks"):
        _render_subject_record_editor(summary, key_prefix="internal")


def render_semester_results_page(summary: dict) -> None:
    """Render semester examination marks, totals, percentage, and pass/fail status."""
    st.markdown(f"### Semester {summary['selected_semester']} Examination Results")
    render_student_header(summary)
    sem_df = summary["semester_df"]

    if not sem_df.empty:
        c1, c2, c3, c4 = st.columns(4, gap="medium")
        c1.metric("Total Marks", f"{summary['total_marks_obtained']:.1f} / {summary['total_marks_max']:.0f}")
        c2.metric("Semester Percentage", f"{summary['semester_pct']:.2f}%")
        c3.metric("Subjects Passed", summary["passed_count"])
        c4.metric("Subjects Failed", summary["failed_count"])

        display_df = sem_df[
            ["subject_code", "subject_name", "credits", "internal_avg", "external_marks", "total_marks", "grade_point", "pass_status"]
        ].rename(
            columns={
                "subject_code": "Code",
                "subject_name": "Subject",
                "credits": "Credits",
                "internal_avg": "Internal Avg (/25)",
                "external_marks": "External (/75)",
                "total_marks": "Total (/100)",
                "grade_point": "Grade Point",
                "pass_status": "Status",
            }
        )
        with st.container(border=True):
            st.markdown("#### Subject-wise Semester Marks")
            st.dataframe(display_df, use_container_width=True, hide_index=True)

        with st.container(border=True):
            st.plotly_chart(make_semester_marks_bar_chart(sem_df), use_container_width=True)
    else:
        st.info("No semester examination records available for this semester.")

    with st.expander("Add or Update Semester Exam Marks"):
        _render_subject_record_editor(summary, key_prefix="semester")


def render_cgpa_page(summary: dict) -> None:
    """Render CGPA, semester-wise GPA table, and CGPA progress chart."""
    st.markdown("### CGPA & Semester-wise GPA Progression")
    render_student_header(summary)
    gpa_df = summary["gpa_df"]

    if not gpa_df.empty:
        c1, c2, c3 = st.columns(3, gap="medium")
        c1.metric("Current Cumulative CGPA", f"{summary['current_cgpa']:.2f} / 10.0")
        c2.metric(f"Semester {summary['selected_semester']} GPA", f"{summary['selected_gpa']:.2f} / 10.0")
        c3.metric("Semesters Recorded", len(gpa_df))

        table_df = gpa_df.rename(
            columns={
                "semester": "Semester",
                "credits": "Credits",
                "gpa": "Semester GPA",
                "cgpa": "Cumulative CGPA",
                "semester_pct": "Semester %",
                "subjects_passed": "Passed",
                "subjects_failed": "Failed",
            }
        )
        with st.container(border=True):
            st.markdown("#### Semester-wise Academic Summary")
            st.dataframe(table_df, use_container_width=True, hide_index=True)

        with st.container(border=True):
            st.plotly_chart(make_cgpa_progress_chart(gpa_df), use_container_width=True)
    else:
        st.info("No semester GPA history available yet.")


def render_attendance_page(summary: dict) -> None:
    """Render subject-wise attendance, working/attended days, <75% highlights, and pie/bar charts."""
    st.markdown("### Student Attendance Details")
    render_student_header(summary)
    sem_df = summary["semester_df"]

    if summary["low_attendance_subjects"]:
        st.error(
            "Subjects Below 75% Minimum Attendance Requirement: "
            + ", ".join(
                f"{s['subject_name']} ({s['attendance_pct']:.1f}%)"
                for s in summary["low_attendance_subjects"]
            )
        )
    else:
        st.success("All subjects meet the 75% minimum attendance requirement.")

    if not sem_df.empty:
        c1, c2, c3 = st.columns(3, gap="medium")
        c1.metric("Total Working Days", summary["total_working_days"])
        c2.metric("Total Days Attended", summary["total_attended_days"])
        c3.metric("Overall Attendance %", f"{summary['overall_attendance_pct']:.2f}%")

        ch1, ch2 = st.columns(2, gap="medium")
        with ch1:
            with st.container(border=True):
                st.plotly_chart(
                    make_attendance_pie_chart(summary["total_attended_days"], summary["total_working_days"]),
                    use_container_width=True,
                )
        with ch2:
            with st.container(border=True):
                st.plotly_chart(make_attendance_subject_chart(sem_df), use_container_width=True)

        att_df = sem_df[
            ["subject_code", "subject_name", "working_days", "days_attended", "attendance_pct", "below_75"]
        ].copy()
        att_df["below_75"] = att_df["below_75"].map({True: "Below 75% (Alert)", False: "Eligible (>=75%)"})
        att_df = att_df.rename(
            columns={
                "subject_code": "Code",
                "subject_name": "Subject",
                "working_days": "Working Days",
                "days_attended": "Days Attended",
                "attendance_pct": "Attendance %",
                "below_75": "Status",
            }
        )
        with st.container(border=True):
            st.markdown("#### Subject-wise Attendance Register")
            st.dataframe(att_df, use_container_width=True, hide_index=True)
    else:
        st.info("No attendance records found for this semester.")

    with st.expander("Update Subject Attendance"):
        _render_subject_record_editor(summary, key_prefix="attendance")


def render_academic_prediction_page(summary: dict) -> None:
    """Render ML-based Good/Average/Low academic performance prediction and improvement plan."""
    st.markdown("### AI/ML Academic Performance Prediction & Improvement Plan")
    render_student_header(summary)

    student = summary["student"]
    with st.container(border=True):
        st.markdown("#### Study & Support Simulation Controls")
        c1, c2, c3, c4 = st.columns(4, gap="medium")
        study_labels = {1: "1 (<2h/wk)", 2: "2 (2-5h/wk)", 3: "3 (5-10h/wk)", 4: "4 (>10h/wk)"}
        studytime = c1.selectbox(
            "Weekly Study Time",
            [1, 2, 3, 4],
            format_func=lambda x: study_labels[x],
            index=[1, 2, 3, 4].index(int(student.get("studytime", 2))),
        )
        famsup = c2.selectbox("Family Support", ["yes", "no"], index=0 if student.get("famsup", "yes") == "yes" else 1)
        schoolsup = c3.selectbox("Extra School Support", ["yes", "no"], index=0 if student.get("schoolsup", "no") == "yes" else 1)
        higher = c4.selectbox("Higher Education Goal", ["yes", "no"], index=0 if student.get("higher", "yes") == "yes" else 1)

    pred = predict_academic_performance_ml(
        summary,
        studytime_override=studytime,
        famsup_override=famsup,
        schoolsup_override=schoolsup,
        higher_override=higher,
    )

    r1, r2, r3, r4 = st.columns(4, gap="medium")
    r1.metric("Predicted Performance", pred["performance_band"])
    r2.metric("Predicted Exam Score", f"{pred['predicted_g3']} / 20", f"{pred['predicted_percentage']}%")
    r3.metric("Pass Probability", f"{pred['pass_probability_pct']}%", pred["risk_level"])
    r4.metric("Predicted Grade Category", f"Grade {pred['predicted_grade_tier']}")

    if pred["performance_band"].startswith("Good"):
        st.success(f"Outcome: **{pred['performance_band']}** — Student demonstrates strong academic consistency.")
    elif pred["performance_band"].startswith("Average"):
        st.warning(f"Outcome: **{pred['performance_band']}** — Targeted improvements can elevate performance to Good.")
    else:
        st.error(f"Outcome: **{pred['performance_band']}** — Early academic & attendance intervention is strongly advised.")

    col_left, col_right = st.columns([1.15, 1.0], gap="medium")
    with col_left:
        with st.container(border=True):
            st.markdown("#### Personalized Suggestions (Marks, CGPA & Attendance)")
            for item in pred["suggestions"]:
                st.info(f"**{item['area']}**: {item['advice']}")

        with st.container(border=True):
            st.markdown("#### Derived ML Feature Inputs")
            st.dataframe(
                pd.DataFrame(
                    [{"Feature": k, "Value": v} for k, v in pred["ml_input_snapshot"].items()]
                ),
                use_container_width=True,
                hide_index=True,
            )

    with col_right:
        with st.container(border=True):
            st.plotly_chart(
                make_grade_probability_chart(pred["grade_tier_probabilities"], GRADE_TIER_LABELS),
                use_container_width=True,
            )


def _render_subject_record_editor(summary: dict, key_prefix: str) -> None:
    """Reusable form to add or update a subject's marks and attendance in SQLite."""
    sem_df = summary["semester_df"]
    existing_codes = sem_df["subject_code"].tolist() if not sem_df.empty else []

    mode = st.radio(
        "Action",
        ["Update Existing Subject", "Add New Subject"],
        horizontal=True,
        key=f"{key_prefix}_mode",
    )

    if mode == "Update Existing Subject" and existing_codes:
        selected_code = st.selectbox("Select Subject", existing_codes, key=f"{key_prefix}_sel")
        row = sem_df[sem_df["subject_code"] == selected_code].iloc[0]
        def_name = str(row["subject_name"])
        def_credits = int(row["credits"])
        def_t1 = float(row["test1"])
        def_t2 = float(row["test2"])
        def_t3 = float(row["test3"])
        def_ext = float(row["external_marks"])
        def_wd = int(row["working_days"])
        def_att = int(row["days_attended"])
    else:
        selected_code = ""
        def_name = ""
        def_credits = 4
        def_t1 = 20.0
        def_t2 = 20.0
        def_t3 = 21.0
        def_ext = 58.0
        def_wd = 45
        def_att = 40

    with st.form(f"{key_prefix}_edit_form"):
        c1, c2, c3 = st.columns(3, gap="medium")
        code = c1.text_input("Subject Code", value=selected_code, placeholder="e.g., CS505")
        name = c2.text_input("Subject Name", value=def_name, placeholder="e.g., Deep Learning")
        credits = c3.number_input("Credits", min_value=1, max_value=6, value=def_credits)

        m1, m2, m3, m4 = st.columns(4, gap="medium")
        t1 = m1.number_input("Internal Test 1 (/25)", min_value=0.0, max_value=MAX_INTERNAL_TEST, value=def_t1, step=0.5)
        t2 = m2.number_input("Internal Test 2 (/25)", min_value=0.0, max_value=MAX_INTERNAL_TEST, value=def_t2, step=0.5)
        t3 = m3.number_input("Internal Test 3 (/25)", min_value=0.0, max_value=MAX_INTERNAL_TEST, value=def_t3, step=0.5)
        ext = m4.number_input("External Marks (/75)", min_value=0.0, max_value=MAX_EXTERNAL_EXAM, value=def_ext, step=1.0)

        a1, a2 = st.columns(2, gap="medium")
        wd = a1.number_input("Total Working Days", min_value=1, max_value=120, value=def_wd)
        att = a2.number_input("Days Attended", min_value=0, max_value=120, value=def_att)

        if st.form_submit_button("Save Subject Record", type="primary", use_container_width=True):
            if code.strip() and name.strip():
                upsert_subject_record(
                    register_no=summary["student"]["register_no"],
                    semester=summary["selected_semester"],
                    subject_code=code,
                    subject_name=name,
                    credits=int(credits),
                    test1=float(t1),
                    test2=float(t2),
                    test3=float(t3),
                    external_marks=float(ext),
                    working_days=int(wd),
                    days_attended=int(att),
                )
                st.success(f"Saved {code.upper()} — {name} to database!")
                st.rerun()
            else:
                st.error("Subject Code and Subject Name are required.")

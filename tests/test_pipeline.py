"""Tests for preprocessing, EDA, ML models, academic SQLite dashboard, charts, and Streamlit UI."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.academic_charts import (
    make_attendance_pie_chart,
    make_attendance_subject_chart,
    make_cgpa_progress_chart,
    make_internal_marks_bar_chart,
    make_semester_marks_bar_chart,
)
from src.academic_db import (
    compute_student_academic_summary,
    list_students,
    predict_academic_performance_ml,
    upsert_student,
    upsert_subject_record,
)
from src.config import COMBINED_DATA_PATH, FEATURE_DEFAULTS, FIGURES_DIR, METRICS_PATH, MODELS_DIR
from src.data_prep import clean_student_dataframe, load_dataset, parse_uploaded_csv, prepare_inference_dataframe
from src.predict import predict_batch, predict_student


def test_combined_dataset_present_and_valid():
    assert COMBINED_DATA_PATH.exists()
    df = load_dataset()
    assert len(df) == 1044
    assert {"G3", "pass_fail", "pass_binary", "grade_tier", "subject"}.issubset(df.columns)
    assert set(df["subject"].unique()) == {"math", "portuguese"}


def test_clean_student_dataframe_handles_duplicates_and_missing():
    sample = pd.DataFrame([
        dict(FEATURE_DEFAULTS, G3=15),
        dict(FEATURE_DEFAULTS, G3=15),
        dict(FEATURE_DEFAULTS, studytime=None, famsup=None, G3=11),
    ])
    cleaned, stats = clean_student_dataframe(sample)
    assert stats["raw_rows"] == 3
    assert stats["duplicates_removed"] == 1
    assert stats["cleaned_rows"] == 2
    assert stats["missing_values_after"] == 0


def test_parse_uploaded_csv_handles_semicolon_and_comma():
    semi_df = parse_uploaded_csv(b"subject;G1;G2;G3\nmath;14;15;16\n")
    comma_df = parse_uploaded_csv(b"subject,G1,G2,G3\nportuguese,12,13,14\n")
    assert list(semi_df.columns) == ["subject", "G1", "G2", "G3"]
    assert list(comma_df.columns) == ["subject", "G1", "G2", "G3"]


def test_all_required_models_and_eda_artifacts_exist():
    assert METRICS_PATH.exists()
    for fig_name in [
        "target_distribution.png",
        "correlation_heatmap.png",
        "behavioral_factors.png",
        "previous_grades_and_support.png",
        "model_comparison.png",
        "feature_importance.png",
        "confusion_matrices.png",
    ]:
        assert (FIGURES_DIR / fig_name).exists()

    for mode in ("full", "early_warning"):
        assert (MODELS_DIR / f"regressor_{mode}.joblib").exists()
        assert (MODELS_DIR / f"classifier_binary_{mode}.joblib").exists()
        assert (MODELS_DIR / f"classifier_tier_{mode}.joblib").exists()
        for reg_slug in ("linear_regression", "decision_tree_regressor", "random_forest_regressor"):
            assert (MODELS_DIR / f"regressor_{mode}_{reg_slug}.joblib").exists()
        for cls_slug in ("logistic_regression", "decision_tree_classifier", "random_forest_classifier"):
            assert (MODELS_DIR / f"classifier_binary_{mode}_{cls_slug}.joblib").exists()
            assert (MODELS_DIR / f"classifier_tier_{mode}_{cls_slug}.joblib").exists()


def test_prepare_inference_dataframe_modes():
    full_df = prepare_inference_dataframe([{"subject": "math", "G1": 15}], include_prior_grades=True)
    early_df = prepare_inference_dataframe([{"subject": "math"}], include_prior_grades=False)
    assert "G1" in full_df.columns and "G2" in full_df.columns
    assert "G1" not in early_df.columns and "G2" not in early_df.columns


def test_predict_student_specific_and_auto_models():
    high_student = dict(FEATURE_DEFAULTS, G1=18, G2=18, studytime=4, failures=0, absences=0)
    full_res = predict_student(high_student, include_prior_grades=True)
    assert 0 <= full_res["predicted_g3"] <= 20
    assert full_res["predicted_pass_fail"] == "Pass"
    assert full_res["predicted_grade_tier"] in {"A", "B", "C", "D", "F"}
    assert len(full_res["recommendations"]) >= 1

    lin_res = predict_student(
        high_student,
        include_prior_grades=True,
        regressor_name="Linear Regression",
        binary_name="Logistic Regression",
        tier_name="Decision Tree Classifier",
    )
    assert 0 <= lin_res["predicted_g3"] <= 20

    early_res = predict_student(high_student, include_prior_grades=False)
    assert early_res["mode"] == "early_warning"
    assert 0 <= early_res["predicted_g3"] <= 20


def test_predict_batch():
    sample = pd.DataFrame([
        dict(FEATURE_DEFAULTS, G1=17, G2=17, studytime=4, absences=1),
        dict(FEATURE_DEFAULTS, G1=6, G2=5, failures=2, absences=20),
    ])
    out = predict_batch(sample, include_prior_grades=True)
    assert len(out) == 2
    assert {"predicted_G3", "predicted_pass_fail", "predicted_grade_tier"}.issubset(out.columns)


def test_academic_db_calculations_and_ml_prediction(tmp_path):
    db_file = tmp_path / "test_academic.db"
    students = list_students(db_path=db_file)
    assert len(students) >= 3

    upsert_student("22TEST01", "Test Student", "CSE", 2, studytime=3, db_path=db_file)
    upsert_subject_record(
        register_no="22TEST01",
        semester=1,
        subject_code="CS101",
        subject_name="Intro CS",
        credits=4,
        test1=20,
        test2=22,
        test3=24,
        external_marks=65,
        working_days=50,
        days_attended=45,
        db_path=db_file,
    )
    upsert_subject_record(
        register_no="22TEST01",
        semester=2,
        subject_code="CS201",
        subject_name="Data Structures",
        credits=4,
        test1=15,
        test2=15,
        test3=15,
        external_marks=50,
        working_days=50,
        days_attended=30,  # 60% -> below 75%
        db_path=db_file,
    )

    summary = compute_student_academic_summary("22TEST01", semester=2, db_path=db_file)
    assert summary["avg_internal"] == 15.0
    assert summary["total_marks_obtained"] == 65.0
    assert summary["semester_pct"] == 65.0
    assert summary["overall_attendance_pct"] == 60.0
    assert len(summary["low_attendance_subjects"]) == 1
    assert summary["low_attendance_subjects"][0]["subject_code"] == "CS201"
    assert summary["selected_gpa"] == 7.0
    assert summary["current_cgpa"] == 8.0  # Sem1 87 (9pt) + Sem2 65 (7pt), equal 4 credits -> 8.0

    # Verify Plotly charts build cleanly
    sem_df = summary["semester_df"]
    assert len(make_internal_marks_bar_chart(sem_df).data) == 4
    assert len(make_semester_marks_bar_chart(sem_df).data) >= 1
    assert len(make_cgpa_progress_chart(summary["gpa_df"]).data) == 2
    assert len(make_attendance_pie_chart(30, 50).data) == 1
    assert len(make_attendance_subject_chart(sem_df).data) >= 1

    # Verify ML academic prediction
    pred = predict_academic_performance_ml(summary)
    assert pred["performance_band"] in {
        "Good Performance",
        "Average Performance",
        "Low Performance (At-Risk)",
    }
    assert any(s["area"] == "Attendance" for s in pred["suggestions"])


def test_streamlit_app_all_pages_render_cleanly():
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parent.parent / "app" / "streamlit_app.py"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    assert not at.exception

    pages = [
        "Internal Marks",
        "Semester Results",
        "CGPA & GPA",
        "Attendance Details",
        "Academic Performance Prediction",
        "UCI ML Predictor",
        "EDA & Visualizations",
        "Model Evaluation & Comparison",
        "Custom CSV Upload",
    ]
    for page_name in pages:
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception

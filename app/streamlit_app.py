"""Interactive Streamlit Web Application for Student Academic Monitoring & ML Prediction."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.academic_views import (
    render_academic_prediction_page,
    render_attendance_page,
    render_cgpa_page,
    render_internal_marks_page,
    render_semester_results_page,
    render_student_dashboard_overview,
)
from src.academic_charts import make_grade_probability_chart
from src.academic_db import compute_student_academic_summary, list_students
from src.config import (
    EDA_SUMMARY_PATH,
    FEATURE_DEFAULTS,
    FIGURES_DIR,
    GRADE_TIER_LABELS,
    METRICS_PATH,
)
from src.data_prep import clean_student_dataframe, load_dataset, parse_uploaded_csv
from src.predict import clear_model_cache, predict_batch, predict_student
from src.train import train_all_models

st.set_page_config(
    page_title="Student Performance Prediction — AI/ML",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1360px;
        overflow-x: hidden;
    }
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 14px 16px;
        min-height: 112px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        display: flex;
        flex-direction: column;
        justify-content: center;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.84rem;
        font-weight: 600;
        color: #475569;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.55rem;
        font-weight: 700;
        color: #0f172a;
    }
    .profile-banner {
        background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        padding: 18px 22px;
        margin-bottom: 16px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 16px;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.05);
    }
    .profile-left {
        display: flex;
        align-items: center;
        gap: 16px;
        flex-wrap: wrap;
    }
    .profile-avatar {
        width: 54px;
        height: 54px;
        border-radius: 14px;
        background: linear-gradient(135deg, #2563eb, #1d4ed8);
        color: #ffffff;
        font-size: 1.25rem;
        font-weight: 800;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }
    .profile-eyebrow {
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        color: #64748b;
    }
    .profile-name {
        font-size: 1.4rem;
        font-weight: 800;
        color: #0f172a;
        line-height: 1.2;
        margin: 2px 0 6px;
    }
    .profile-meta {
        display: flex;
        flex-wrap: wrap;
        gap: 14px;
        font-size: 0.9rem;
        color: #475569;
    }
    .profile-right {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
    }
    .status-pill {
        display: inline-block;
        padding: 6px 12px;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 700;
        white-space: nowrap;
    }
    .status-pill-neutral {
        background: #eff6ff;
        color: #1d4ed8;
        border: 1px solid #bfdbfe;
    }
    .status-pill-ok {
        background: #dcfce7;
        color: #166534;
        border: 1px solid #bbf7d0;
    }
    .status-pill-alert {
        background: #fee2e2;
        color: #991b1b;
        border: 1px solid #fecaca;
    }
    .tier-pill {
        display: inline-block;
        padding: 6px 16px;
        border-radius: 10px;
        font-weight: 800;
        font-size: 1.4rem;
    }
    .tier-A { background: #dcfce7; color: #166534; }
    .tier-B { background: #dbeafe; color: #1e40af; }
    .tier-C { background: #fef9c3; color: #854d0e; }
    .tier-D { background: #ffedd5; color: #9a3412; }
    .tier-F { background: #fee2e2; color: #991b1b; }
    @media (max-width: 768px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }
        .profile-banner {
            padding: 14px;
        }
        .profile-meta {
            gap: 8px;
            flex-direction: column;
        }
        [data-testid="stMetric"] {
            min-height: auto;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

PRESETS = {
    "High Achiever": dict(
        FEATURE_DEFAULTS,
        subject="math",
        studytime=4,
        absences=2,
        failures=0,
        G1=17,
        G2=18,
        higher="yes",
        famsup="yes",
        Medu=4,
        Fedu=4,
        Dalc=1,
        Walc=1,
    ),
    "Average Student": dict(
        FEATURE_DEFAULTS,
        subject="portuguese",
        studytime=2,
        absences=4,
        failures=0,
        G1=12,
        G2=12,
        higher="yes",
        famsup="yes",
    ),
    "At-Risk Student": dict(
        FEATURE_DEFAULTS,
        subject="math",
        school="MS",
        sex="M",
        age=19,
        address="R",
        studytime=1,
        absences=18,
        failures=2,
        G1=7,
        G2=6,
        higher="no",
        famsup="no",
        schoolsup="no",
        Dalc=3,
        Walc=4,
        goout=5,
    ),
}


def load_json(path: Path) -> dict:
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def ensure_artifacts_ready() -> tuple[dict, dict]:
    if not METRICS_PATH.exists() or not EDA_SUMMARY_PATH.exists():
        with st.spinner("Training ML models on UCI Student Performance dataset..."):
            train_all_models()
    return load_json(EDA_SUMMARY_PATH), load_json(METRICS_PATH)


def init_input_state() -> None:
    if "student_inputs" not in st.session_state:
        st.session_state["student_inputs"] = dict(FEATURE_DEFAULTS)


def apply_preset(name: str) -> None:
    st.session_state["student_inputs"] = dict(PRESETS[name])


def render_predictor_page(eda: dict, metrics: dict, include_prior: bool) -> None:
    mode_key = "full" if include_prior else "early_warning"
    mode_metrics = metrics.get("modes", {}).get(mode_key, {})

    reg_best = mode_metrics.get("regression", {}).get("models", [{}])[0]
    bin_best = mode_metrics.get("classification_binary", {}).get("models", [{}])[0]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Dataset Records", f"{eda.get('total_records', 0):,}")
    k2.metric("Dataset Pass Rate", f"{eda.get('pass_rate_pct', 0)}%")
    k3.metric(
        f"Best Regressor ({reg_best.get('model', 'N/A').replace(' Regressor', '')})",
        f"R² = {reg_best.get('test_r2', '—')}",
    )
    k4.metric(
        f"Best Classifier ({bin_best.get('model', 'N/A').replace(' Classifier', '')})",
        f"Acc = {round(bin_best.get('test_accuracy', 0) * 100, 1)}%",
    )

    st.divider()

    left_col, right_col = st.columns([1.45, 1.0], gap="large")

    with left_col:
        st.subheader("Student Academic & Behavioral Profile (UCI ML Simulation)")
        p1, p2, p3, _ = st.columns([1, 1, 1, 1])
        if p1.button("High Achiever Preset", use_container_width=True):
            apply_preset("High Achiever")
        if p2.button("Average Student Preset", use_container_width=True):
            apply_preset("Average Student")
        if p3.button("At-Risk Preset", use_container_width=True):
            apply_preset("At-Risk Student")

        inp = st.session_state["student_inputs"]

        with st.form("prediction_form"):
            tab_acad, tab_habit, tab_demo = st.tabs(
                ["Academic & Grades", "Study & Support", "Demographics & Lifestyle"]
            )

            with tab_acad:
                c1, c2 = st.columns(2)
                inp["subject"] = c1.selectbox(
                    "Course Subject",
                    ["math", "portuguese"],
                    index=0 if inp.get("subject", "math") == "math" else 1,
                )
                inp["failures"] = c2.number_input(
                    "Past Class Failures (0–4)", min_value=0, max_value=4, value=int(inp.get("failures", 0))
                )

                c3, c4 = st.columns(2)
                inp["G1"] = c3.slider(
                    "1st Period Grade G1 (0–20)",
                    min_value=0,
                    max_value=20,
                    value=int(inp.get("G1", 12)),
                    disabled=not include_prior,
                )
                inp["G2"] = c4.slider(
                    "2nd Period Grade G2 (0–20)",
                    min_value=0,
                    max_value=20,
                    value=int(inp.get("G2", 12)),
                    disabled=not include_prior,
                )

            with tab_habit:
                c1, c2 = st.columns(2)
                study_options = {
                    1: "1 — < 2 hours / week",
                    2: "2 — 2 to 5 hours / week",
                    3: "3 — 5 to 10 hours / week",
                    4: "4 — > 10 hours / week",
                }
                inp["studytime"] = c1.selectbox(
                    "Weekly Study Time",
                    options=[1, 2, 3, 4],
                    format_func=lambda x: study_options[x],
                    index=[1, 2, 3, 4].index(int(inp.get("studytime", 2))),
                )
                inp["absences"] = c2.number_input(
                    "School Absences (Attendance, 0–93)",
                    min_value=0,
                    max_value=93,
                    value=int(inp.get("absences", 4)),
                )

                c3, c4, c5 = st.columns(3)
                inp["famsup"] = c3.selectbox(
                    "Family Support", ["yes", "no"], index=0 if inp.get("famsup", "yes") == "yes" else 1
                )
                inp["schoolsup"] = c4.selectbox(
                    "Extra School Support", ["yes", "no"], index=0 if inp.get("schoolsup", "no") == "yes" else 1
                )
                inp["higher"] = c5.selectbox(
                    "Wants Higher Education", ["yes", "no"], index=0 if inp.get("higher", "yes") == "yes" else 1
                )

                c6, c7, c8 = st.columns(3)
                inp["paid"] = c6.selectbox(
                    "Extra Paid Classes", ["yes", "no"], index=0 if inp.get("paid", "no") == "yes" else 1
                )
                inp["activities"] = c7.selectbox(
                    "Extracurricular Activities", ["yes", "no"], index=0 if inp.get("activities", "yes") == "yes" else 1
                )
                inp["internet"] = c8.selectbox(
                    "Home Internet Access", ["yes", "no"], index=0 if inp.get("internet", "yes") == "yes" else 1
                )

            with tab_demo:
                c1, c2, c3, c4 = st.columns(4)
                inp["school"] = c1.selectbox("School", ["GP", "MS"], index=0 if inp.get("school", "GP") == "GP" else 1)
                inp["sex"] = c2.selectbox("Sex", ["F", "M"], index=0 if inp.get("sex", "F") == "F" else 1)
                inp["age"] = c3.number_input("Age", min_value=15, max_value=22, value=int(inp.get("age", 17)))
                inp["address"] = c4.selectbox("Address", ["U", "R"], index=0 if inp.get("address", "U") == "U" else 1)

                c5, c6, c7, c8 = st.columns(4)
                inp["Medu"] = c5.slider("Mother Edu (0–4)", 0, 4, int(inp.get("Medu", 3)))
                inp["Fedu"] = c6.slider("Father Edu (0–4)", 0, 4, int(inp.get("Fedu", 3)))
                inp["traveltime"] = c7.slider("Travel Time (1–4)", 1, 4, int(inp.get("traveltime", 1)))
                inp["famrel"] = c8.slider("Family Rel (1–5)", 1, 5, int(inp.get("famrel", 4)))

                c9, c10, c11, c12 = st.columns(4)
                inp["goout"] = c9.slider("Going Out (1–5)", 1, 5, int(inp.get("goout", 3)))
                inp["Dalc"] = c10.slider("Workday Alcohol (1–5)", 1, 5, int(inp.get("Dalc", 1)))
                inp["Walc"] = c11.slider("Weekend Alcohol (1–5)", 1, 5, int(inp.get("Walc", 2)))
                inp["health"] = c12.slider("Health (1–5)", 1, 5, int(inp.get("health", 4)))

                c13, c14 = st.columns(2)
                inp["freetime"] = c13.slider("Free Time (1–5)", 1, 5, int(inp.get("freetime", 3)))
                inp["romantic"] = c14.selectbox(
                    "Romantic Relationship", ["no", "yes"], index=0 if inp.get("romantic", "no") == "no" else 1
                )

            st.markdown("##### Model Selection")
            m1, m2, m3 = st.columns(3)
            reg_choice = m1.selectbox(
                "Regression Model",
                ["Auto (Best Model)", "Linear Regression", "Decision Tree Regressor", "Random Forest Regressor"],
            )
            bin_choice = m2.selectbox(
                "Pass/Fail Classifier",
                ["Auto (Best Model)", "Logistic Regression", "Decision Tree Classifier", "Random Forest Classifier"],
            )
            tier_choice = m3.selectbox(
                "Grade Category Classifier",
                ["Auto (Best Model)", "Logistic Regression", "Decision Tree Classifier", "Random Forest Classifier"],
            )

            st.form_submit_button("Predict Student Performance", type="primary", use_container_width=True)

    with right_col:
        with st.container(border=True):
            st.subheader("Prediction Results")
            pred = predict_student(
                inp,
                include_prior_grades=include_prior,
                regressor_name=None if reg_choice.startswith("Auto") else reg_choice,
                binary_name=None if bin_choice.startswith("Auto") else bin_choice,
                tier_name=None if tier_choice.startswith("Auto") else tier_choice,
            )

            st.caption(
                "Mode: Full-Feature (includes G1 & G2)"
                if include_prior
                else "Mode: Early-Warning (demographics & behavior only, excludes G1 & G2)"
            )

            r1, r2 = st.columns(2, gap="medium")
            r1.metric("Predicted Final Score (G3)", f"{pred['predicted_g3']} / 20", f"{pred['predicted_percentage']}%")
            r2.metric("Pass / Fail Outcome", pred["predicted_pass_fail"], f"{pred['pass_probability_pct']}% Pass Prob.")

            st.progress(min(max(pred["pass_probability_pct"] / 100.0, 0.0), 1.0))

            tier = pred["predicted_grade_tier"]
            g1, g2 = st.columns([1, 1.5], gap="medium")
            with g1:
                st.markdown("**Predicted Grade Category**")
                st.markdown(f"<span class='tier-pill tier-{tier}'>Grade {tier}</span>", unsafe_allow_html=True)
            with g2:
                st.markdown("**Risk Assessment**")
                if pred["risk_level"] == "Low Risk":
                    st.success(f"{pred['risk_level']} — On track to pass")
                elif pred["risk_level"] == "Moderate Risk":
                    st.warning(f"{pred['risk_level']} — Monitor progress closely")
                else:
                    st.error(f"{pred['risk_level']} — Immediate intervention recommended")

            st.plotly_chart(
                make_grade_probability_chart(pred["grade_tier_probabilities"], GRADE_TIER_LABELS),
                use_container_width=True,
            )

            st.markdown("**Recommendations for Improvement**")
            for tip in pred["recommendations"]:
                st.info(tip)


def render_eda_page(eda: dict) -> None:
    st.subheader("Exploratory Data Analysis (UCI Student Dataset)")
    df = load_dataset()

    subject_options = ["All Subjects"] + (sorted(df["subject"].unique().tolist()) if "subject" in df.columns else [])
    selected_subject = st.selectbox("Filter Dataset View by Subject", subject_options)
    filtered = df if selected_subject == "All Subjects" else df[df["subject"] == selected_subject]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Filtered Records", f"{len(filtered):,}")
    c2.metric("Mean Final Grade (G3)", f"{filtered['G3'].mean():.2f} / 20")
    c3.metric("Mean Absences", f"{filtered['absences'].mean():.2f}")
    c4.metric("Pass Rate", f"{(filtered['pass_fail'] == 'Pass').mean() * 100:.1f}%")

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "Score & Grade Distribution",
            "Attendance, Study Time & Failures",
            "Previous Grades (G1/G2) & Support",
            "Correlation Matrix & Summary Stats",
        ]
    )

    with tab1:
        img_path = FIGURES_DIR / "target_distribution.png"
        if img_path.exists():
            st.image(str(img_path), use_container_width=True)

    with tab2:
        img_path = FIGURES_DIR / "behavioral_factors.png"
        if img_path.exists():
            st.image(str(img_path), use_container_width=True)

    with tab3:
        img_path = FIGURES_DIR / "previous_grades_and_support.png"
        if img_path.exists():
            st.image(str(img_path), use_container_width=True)

    with tab4:
        img_path = FIGURES_DIR / "correlation_heatmap.png"
        if img_path.exists():
            st.image(str(img_path), use_container_width=True)
        if eda.get("top_correlations_with_g3"):
            st.markdown("**Top Feature Correlations with Final Grade (G3)**")
            st.dataframe(pd.DataFrame(eda["top_correlations_with_g3"]), use_container_width=True, hide_index=True)
        st.markdown("**Descriptive Statistics (Numeric Features)**")
        st.dataframe(filtered.describe().round(2), use_container_width=True)


def render_evaluation_page(metrics: dict) -> None:
    st.subheader("Data Preprocessing, Feature Selection & Model Evaluation")

    prep = metrics.get("preprocessing", {})
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Raw Rows", prep.get("raw_rows", metrics.get("dataset_rows", 0)))
    p2.metric("Duplicates Removed", prep.get("duplicates_removed", 0))
    p3.metric("Missing Before -> After", f"{prep.get('missing_values_before', 0)} -> {prep.get('missing_values_after', 0)}")
    p4.metric("Train / Test Split", f"{metrics.get('train_rows', 0)} / {metrics.get('test_rows', 0)}")

    mode_label = st.radio(
        "Evaluation Feature Mode",
        ["Full-Feature Mode (with G1 & G2)", "Early-Warning Mode (without G1 & G2)"],
        horizontal=True,
    )
    mode_key = "full" if mode_label.startswith("Full-Feature") else "early_warning"
    mode_data = metrics["modes"][mode_key]

    st.caption(
        f"Raw input features: {mode_data['raw_feature_count']} | "
        f"Encoded & scaled feature dimensions: {mode_data['encoded_feature_count']}"
    )

    st.markdown("### 1. Regression Models (Predicting Final Exam Score G3)")
    st.success(f"Best Regression Model (Lowest 5-Fold CV RMSE): **{mode_data['regression']['best_model']}**")
    st.dataframe(pd.DataFrame(mode_data["regression"]["models"]), use_container_width=True, hide_index=True)

    st.markdown("### 2. Binary Classification Models (Predicting Pass vs Fail)")
    st.success(f"Best Pass/Fail Classifier (Highest 5-Fold CV F1): **{mode_data['classification_binary']['best_model']}**")
    st.dataframe(pd.DataFrame(mode_data["classification_binary"]["models"]), use_container_width=True, hide_index=True)

    st.markdown("### 3. Grade Category Classification Models (Grades A–F)")
    st.success(f"Best Grade Category Classifier (Highest 5-Fold CV F1): **{mode_data['classification_tier']['best_model']}**")
    st.dataframe(pd.DataFrame(mode_data["classification_tier"]["models"]), use_container_width=True, hide_index=True)

    st.markdown("### 4. Visual Model Comparisons & Confusion Matrices")
    c1, c2 = st.columns(2)
    comp_img = FIGURES_DIR / "model_comparison.png"
    imp_img = FIGURES_DIR / "feature_importance.png"
    cm_img = FIGURES_DIR / "confusion_matrices.png"
    if comp_img.exists():
        c1.image(str(comp_img), caption="Regression R² & Pass/Fail F1 Comparison", use_container_width=True)
    if imp_img.exists():
        c2.image(str(imp_img), caption="Top Predictive Features", use_container_width=True)
    if cm_img.exists():
        st.image(str(cm_img), caption="Confusion Matrices (Best Full-Feature Classifiers)", use_container_width=True)

    st.markdown("### 5. Univariate Feature Selection (SelectKBest F-Scores)")
    f1, f2 = st.columns(2)
    f1.markdown("**Top Features for Regression (`f_regression`)**")
    f1.dataframe(pd.DataFrame(mode_data.get("selected_features_regression", [])), use_container_width=True, hide_index=True)
    f2.markdown("**Top Features for Pass/Fail Classification (`f_classif`)**")
    f2.dataframe(pd.DataFrame(mode_data.get("selected_features_classification", [])), use_container_width=True, hide_index=True)


def render_custom_csv_page(include_prior: bool) -> None:
    st.subheader("Custom CSV Upload — Batch Prediction & Custom Model Retraining")
    st.write(
        "Upload any comma- or semicolon-delimited CSV dataset in UCI Student Performance format. "
        "You can run batch predictions on student cohorts or retrain and evaluate all models on your uploaded dataset."
    )

    uploaded = st.file_uploader("Upload Student CSV Dataset", type=["csv"])
    if uploaded is not None:
        raw_df = parse_uploaded_csv(uploaded.getvalue())
        st.markdown(f"**Uploaded Dataset Preview** ({raw_df.shape[0]} rows, {raw_df.shape[1]} columns)")
        st.dataframe(raw_df.head(15), use_container_width=True)

        cleaned_df, clean_stats = clean_student_dataframe(raw_df)
        st.info(
            f"Preprocessing Report — Raw rows: {clean_stats['raw_rows']}, "
            f"Duplicates removed: {clean_stats['duplicates_removed']}, "
            f"Missing values handled: {clean_stats['missing_values_before']} -> {clean_stats['missing_values_after']}"
        )

        col_pred, col_train = st.columns(2)

        with col_pred:
            if st.button("Run Batch Predictions on Uploaded CSV", type="primary", use_container_width=True):
                pred_df = predict_batch(cleaned_df, include_prior_grades=include_prior)
                pass_count = int((pred_df["predicted_pass_fail"] == "Pass").sum())
                st.success(
                    f"Predicted {len(pred_df)} students: {pass_count} Pass "
                    f"({pass_count / len(pred_df) * 100:.1f}%), Avg G3 = {pred_df['predicted_G3'].mean():.2f}/20"
                )
                st.dataframe(pred_df.head(25), use_container_width=True)
                st.download_button(
                    "Download Predictions CSV",
                    data=pred_df.to_csv(index=False),
                    file_name="student_predictions.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

        with col_train:
            has_g3 = "G3" in cleaned_df.columns and len(cleaned_df) >= 30
            if st.button(
                "Retrain & Evaluate All Models on This CSV",
                disabled=not has_g3,
                use_container_width=True,
            ):
                with st.spinner("Training and evaluating models on uploaded dataset..."):
                    train_all_models(df=cleaned_df)
                    clear_model_cache()
                st.success("All models retrained on your custom dataset! Switch to 'Model Evaluation & Comparison' to inspect metrics.")
                st.rerun()
            if not has_g3:
                st.caption("Custom retraining requires a `G3` target column and at least 30 rows.")

    st.divider()
    if st.button("Reset Models Back to Default UCI Dataset"):
        with st.spinner("Restoring default UCI Student Performance models..."):
            train_all_models(df=load_dataset())
            clear_model_cache()
        st.success("Restored models trained on the official UCI Student Performance dataset.")
        st.rerun()


def main() -> None:
    init_input_state()
    eda, metrics = ensure_artifacts_ready()
    students = list_students()

    st.title("🎓 Student Performance Monitoring & ML Prediction System")
    st.caption(
        "AI-Powered Student Academic Dashboard (Internal Marks · Semester Results · CGPA · Attendance) "
        "+ UCI Machine Learning Analytics"
    )

    with st.sidebar:
        st.header("Navigation")
        page = st.radio(
            "Select Section",
            [
                "Student Dashboard",
                "Internal Marks",
                "Semester Results",
                "CGPA & GPA",
                "Attendance Details",
                "Academic Performance Prediction",
                "UCI ML Predictor",
                "EDA & Visualizations",
                "Model Evaluation & Comparison",
                "Custom CSV Upload",
            ],
        )

        st.divider()
        st.subheader("Student Selector (Database)")
        student_labels = {
            s["register_no"]: f"{s['register_no']} — {s['name']}" for s in students
        }
        selected_reg = st.selectbox(
            "Active Student",
            options=list(student_labels.keys()),
            format_func=lambda r: student_labels[r],
        )

        base_summary = compute_student_academic_summary(selected_reg)
        selected_sem = st.selectbox(
            "Select Semester",
            options=base_summary["available_semesters"],
            index=len(base_summary["available_semesters"]) - 1,
            format_func=lambda s: f"Semester {s}",
        )
        academic_summary = compute_student_academic_summary(selected_reg, semester=selected_sem)

        st.divider()
        include_prior = st.toggle(
            "UCI ML: Include Prior Grades (G1 & G2)",
            value=True,
            help="Applies to UCI ML Predictor & Custom CSV batch predictions.",
        )

    if page == "Student Dashboard":
        render_student_dashboard_overview(academic_summary)
    elif page == "Internal Marks":
        render_internal_marks_page(academic_summary)
    elif page == "Semester Results":
        render_semester_results_page(academic_summary)
    elif page == "CGPA & GPA":
        render_cgpa_page(academic_summary)
    elif page == "Attendance Details":
        render_attendance_page(academic_summary)
    elif page == "Academic Performance Prediction":
        render_academic_prediction_page(academic_summary)
    elif page == "UCI ML Predictor":
        render_predictor_page(eda, metrics, include_prior)
    elif page == "EDA & Visualizations":
        render_eda_page(eda)
    elif page == "Model Evaluation & Comparison":
        render_evaluation_page(metrics)
    else:
        render_custom_csv_page(include_prior)


if __name__ == "__main__":
    main()

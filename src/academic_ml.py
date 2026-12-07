"""Academic Student Performance ML Pipeline (Regression + 5-Class Performance Category).

Trains Random Forest, Decision Tree, and Linear/Logistic Regression on a clearly
labelled synthetic institutional demonstration dataset using a leakage-free
train/test split and scikit-learn Pipelines.
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    root_mean_squared_error,
)
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from backend.config import (
    ACADEMIC_CLASSIFIER_PATH,
    ACADEMIC_ML_METRICS_PATH,
    ACADEMIC_REGRESSOR_PATH,
    ACADEMIC_SYNTHETIC_DATASET_PATH,
)

ACADEMIC_FEATURE_COLUMNS = [
    "prev_semester_gpa",
    "current_internal_marks",
    "attendance_pct",
    "prev_semester_marks",
    "assignment_performance",
    "num_backlogs",
    "subject_wise_avg",
    "semester_number",
    "prev_academic_history_cgpa",
]

PERFORMANCE_CATEGORIES = [
    "Excellent Performance",
    "Good Performance",
    "Average Performance",
    "Needs Improvement",
    "At-Risk Student",
]


def gpa_to_performance_category(gpa: float, attendance_pct: float, backlogs: int) -> str:
    """Assign 1 of 5 performance categories deterministically."""
    if gpa < 5.2 or backlogs >= 3 or (attendance_pct < 62.0 and gpa < 6.0):
        return "At-Risk Student"
    if gpa < 6.3 or backlogs >= 2 or attendance_pct < 72.0:
        return "Needs Improvement"
    if gpa < 7.5:
        return "Average Performance"
    if gpa < 8.6:
        return "Good Performance"
    return "Excellent Performance"


def generate_synthetic_academic_dataset(
    n_samples: int = 1200,
    seed: int = 42,
    save_path: Path = ACADEMIC_SYNTHETIC_DATASET_PATH,
) -> pd.DataFrame:
    """Generate a documented synthetic demonstration dataset for academic GPA prediction."""
    rng = np.random.default_rng(seed)

    # Latent academic strength factor
    ability = rng.normal(loc=0.68, scale=0.17, size=n_samples)
    ability = np.clip(ability, 0.15, 0.99)

    semester_number = rng.integers(1, 9, size=n_samples)
    prev_academic_history_cgpa = np.clip(ability * 9.5 + rng.normal(0, 0.45, n_samples), 3.0, 9.95)
    prev_semester_gpa = np.clip(prev_academic_history_cgpa + rng.normal(0, 0.55, n_samples), 2.8, 10.0)
    prev_semester_marks = np.clip(prev_semester_gpa * 9.4 + rng.normal(0, 3.8, n_samples), 28.0, 98.0)

    attendance_pct = np.clip(55.0 + ability * 41.0 + rng.normal(0, 6.5, n_samples), 40.0, 100.0)
    current_internal_marks = np.clip(8.0 + ability * 16.5 + (attendance_pct - 75.0) * 0.05 + rng.normal(0, 1.8, n_samples), 4.0, 25.0)
    assignment_performance = np.clip(35.0 + ability * 60.0 + rng.normal(0, 7.5, n_samples), 20.0, 100.0)
    subject_wise_avg = np.clip(
        0.5 * prev_semester_marks + 0.5 * (current_internal_marks / 25.0 * 100.0) + rng.normal(0, 4.0, n_samples),
        25.0,
        98.0,
    )

    backlog_lambda = np.clip((0.72 - ability) * 3.6 + np.where(attendance_pct < 70, 0.8, 0.0), 0.03, 4.5)
    num_backlogs = np.clip(rng.poisson(backlog_lambda), 0, 6)

    # Target: Next/Current Semester GPA (0-10 scale) with realistic non-linear & linear drivers + noise
    target_gpa = (
        0.28 * prev_semester_gpa
        + 0.22 * prev_academic_history_cgpa
        + 0.18 * (current_internal_marks / 25.0 * 10.0)
        + 0.12 * (subject_wise_avg / 10.0)
        + 0.09 * (assignment_performance / 10.0)
        + 0.08 * (attendance_pct / 10.0)
        - 0.38 * num_backlogs
        - 0.03 * np.maximum(0, semester_number - 4)
        + rng.normal(0, 0.36, n_samples)
    )
    target_gpa = np.round(np.clip(target_gpa, 2.0, 10.0), 2)

    categories = [
        gpa_to_performance_category(float(g), float(a), int(b))
        for g, a, b in zip(target_gpa, attendance_pct, num_backlogs)
    ]

    df = pd.DataFrame({
        "prev_semester_gpa": np.round(prev_semester_gpa, 2),
        "current_internal_marks": np.round(current_internal_marks, 2),
        "attendance_pct": np.round(attendance_pct, 2),
        "prev_semester_marks": np.round(prev_semester_marks, 2),
        "assignment_performance": np.round(assignment_performance, 2),
        "num_backlogs": num_backlogs.astype(int),
        "subject_wise_avg": np.round(subject_wise_avg, 2),
        "semester_number": semester_number.astype(int),
        "prev_academic_history_cgpa": np.round(prev_academic_history_cgpa, 2),
        "target_gpa": target_gpa,
        "performance_category": categories,
    })

    save_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(save_path, index=False)
    return df


def train_academic_ml_models(force_retrain: bool = True) -> dict:
    """Train, evaluate, compare, and persist regression & classification models without data leakage."""
    if not force_retrain and ACADEMIC_ML_METRICS_PATH.exists() and ACADEMIC_REGRESSOR_PATH.exists() and ACADEMIC_CLASSIFIER_PATH.exists():
        return json.loads(ACADEMIC_ML_METRICS_PATH.read_text(encoding="utf-8"))

    df = generate_synthetic_academic_dataset()
    X = df[ACADEMIC_FEATURE_COLUMNS]
    y_reg = df["target_gpa"]
    y_cls = df["performance_category"]

    # Single stratified split so train/test sets have zero leakage across tasks
    X_train, X_test, y_reg_train, y_reg_test, y_cls_train, y_cls_test = train_test_split(
        X, y_reg, y_cls, test_size=0.2, random_state=42, stratify=y_cls
    )

    regressors = {
        "Random Forest Regressor": RandomForestRegressor(n_estimators=200, max_depth=12, min_samples_leaf=3, random_state=42, n_jobs=-1),
        "Decision Tree Regressor": DecisionTreeRegressor(max_depth=7, min_samples_leaf=5, random_state=42),
        "Linear Regression": LinearRegression(),
    }

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    reg_results = []
    best_reg_name = ""
    best_reg_pipe = None
    best_reg_rmse = float("inf")

    for name, est in regressors.items():
        pipe = Pipeline([("scaler", StandardScaler()), ("model", est)])
        cv_rmse = float(-cross_val_score(pipe, X_train, y_reg_train, cv=kf, scoring="neg_root_mean_squared_error").mean())
        pipe.fit(X_train, y_reg_train)
        preds = np.clip(pipe.predict(X_test), 0.0, 10.0)
        mae = float(mean_absolute_error(y_reg_test, preds))
        rmse = float(root_mean_squared_error(y_reg_test, preds))
        r2 = float(r2_score(y_reg_test, preds))

        reg_results.append({
            "model": name,
            "cv_rmse": round(cv_rmse, 4),
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "r2_score": round(r2, 4),
        })
        if cv_rmse < best_reg_rmse:
            best_reg_rmse = cv_rmse
            best_reg_name = name
            best_reg_pipe = pipe

    reg_results.sort(key=lambda r: r["rmse"])
    joblib.dump(best_reg_pipe, ACADEMIC_REGRESSOR_PATH)

    # Feature importance from Random Forest or best regressor
    rf_reg = regressors["Random Forest Regressor"]
    rf_pipe = Pipeline([("scaler", StandardScaler()), ("model", rf_reg)])
    rf_pipe.fit(X_train, y_reg_train)
    importances = rf_pipe.named_steps["model"].feature_importances_
    feature_importance = sorted(
        [{"feature": f, "importance": round(float(imp), 4)} for f, imp in zip(ACADEMIC_FEATURE_COLUMNS, importances)],
        key=lambda x: x["importance"],
        reverse=True,
    )

    classifiers = {
        "Random Forest Classifier": RandomForestClassifier(n_estimators=200, max_depth=12, min_samples_leaf=3, random_state=42, n_jobs=-1),
        "Decision Tree Classifier": DecisionTreeClassifier(max_depth=7, min_samples_leaf=5, random_state=42),
        "Logistic Regression": LogisticRegression(max_iter=1500, random_state=42),
    }

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cls_results = []
    best_cls_name = ""
    best_cls_pipe = None
    best_cls_f1 = -1.0
    best_cm: list[list[int]] = []

    present_labels = [c for c in PERFORMANCE_CATEGORIES if c in set(y_cls)]

    for name, est in classifiers.items():
        pipe = Pipeline([("scaler", StandardScaler()), ("model", est)])
        cv_f1 = float(cross_val_score(pipe, X_train, y_cls_train, cv=skf, scoring="f1_weighted").mean())
        pipe.fit(X_train, y_cls_train)
        preds = pipe.predict(X_test)
        acc = float(accuracy_score(y_cls_test, preds))
        prec = float(precision_score(y_cls_test, preds, average="weighted", zero_division=0))
        rec = float(recall_score(y_cls_test, preds, average="weighted", zero_division=0))
        f1 = float(f1_score(y_cls_test, preds, average="weighted", zero_division=0))
        cm = confusion_matrix(y_cls_test, preds, labels=present_labels).tolist()

        cls_results.append({
            "model": name,
            "cv_f1_weighted": round(cv_f1, 4),
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "confusion_matrix": cm,
        })
        if cv_f1 > best_cls_f1:
            best_cls_f1 = cv_f1
            best_cls_name = name
            best_cls_pipe = pipe
            best_cm = cm

    cls_results.sort(key=lambda c: c["f1_score"], reverse=True)
    joblib.dump(best_cls_pipe, ACADEMIC_CLASSIFIER_PATH)

    summary = {
        "dataset_type": "synthetic_demonstration",
        "dataset_notice": (
            "Models are trained on a documented synthetic institutional demonstration dataset (1,200 rows) "
            "to avoid misrepresenting real institutional records. Predictions are advisory indicators, not guaranteed outcomes."
        ),
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "features": ACADEMIC_FEATURE_COLUMNS,
        "categories": present_labels,
        "regression": {
            "best_model": best_reg_name,
            "best_test_rmse": next(r["rmse"] for r in reg_results if r["model"] == best_reg_name),
            "models": reg_results,
            "feature_importance": feature_importance,
        },
        "classification": {
            "best_model": best_cls_name,
            "labels": present_labels,
            "best_confusion_matrix": best_cm,
            "models": cls_results,
        },
    }
    ACADEMIC_ML_METRICS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def ensure_academic_models_ready() -> dict:
    """Load academic ML metrics, training models first if artifacts are missing."""
    if not (ACADEMIC_ML_METRICS_PATH.exists() and ACADEMIC_REGRESSOR_PATH.exists() and ACADEMIC_CLASSIFIER_PATH.exists()):
        return train_academic_ml_models(force_retrain=True)
    return json.loads(ACADEMIC_ML_METRICS_PATH.read_text(encoding="utf-8"))


def predict_academic_student(features: dict) -> dict:
    """Run real inference using the saved best regression & classification pipelines."""
    metrics = ensure_academic_models_ready()
    reg_pipe = joblib.load(ACADEMIC_REGRESSOR_PATH)
    cls_pipe = joblib.load(ACADEMIC_CLASSIFIER_PATH)

    row = {col: float(features.get(col, 0.0)) for col in ACADEMIC_FEATURE_COLUMNS}
    X_in = pd.DataFrame([row], columns=ACADEMIC_FEATURE_COLUMNS)

    pred_gpa = float(np.clip(reg_pipe.predict(X_in)[0], 0.0, 10.0))
    margin = float(metrics["regression"].get("best_test_rmse", 0.4))
    gpa_min = round(max(0.0, pred_gpa - margin), 2)
    gpa_max = round(min(10.0, pred_gpa + margin), 2)

    pred_cat = str(cls_pipe.predict(X_in)[0])
    probs_raw = cls_pipe.predict_proba(X_in)[0]
    classes = [str(c) for c in cls_pipe.classes_]
    cat_probs = {cls: round(float(p) * 100.0, 1) for cls, p in zip(classes, probs_raw)}
    confidence = round(float(max(probs_raw)) * 100.0, 1)

    if pred_cat == "At-Risk Student" or (pred_gpa < 5.5 and row["num_backlogs"] >= 2):
        risk_level = "High Risk"
    elif pred_cat == "Needs Improvement" or row["attendance_pct"] < 75.0 or row["num_backlogs"] >= 1:
        risk_level = "Medium Risk"
    else:
        risk_level = "Low Risk"

    recs: list[str] = []
    if row["attendance_pct"] < 75.0:
        recs.append(f"Attendance is {row['attendance_pct']:.1f}% (below 75%). Prioritize regular class attendance immediately.")
    if row["current_internal_marks"] < 15.0:
        recs.append(f"Current internal score ({row['current_internal_marks']:.1f}/25) can be raised through upcoming internal tests and lab work.")
    if row["assignment_performance"] < 70.0:
        recs.append("Complete assignments on schedule and review feedback to boost continuous assessment scores.")
    if row["num_backlogs"] > 0:
        recs.append(f"Clear your {int(row['num_backlogs'])} active backlog(s) first, as backlogs strongly impact projected GPA.")
    if row["prev_semester_gpa"] > pred_gpa + 0.4:
        recs.append("Projected GPA is slightly below your previous semester GPA; schedule structured weekly revision.")
    if not recs:
        recs.append("Strong academic indicators — maintain consistent attendance and targeted exam preparation.")

    return {
        "predicted_gpa": round(pred_gpa, 2),
        "expected_gpa_range": [gpa_min, gpa_max],
        "predicted_percentage": round(pred_gpa * 9.5, 1),
        "performance_category": pred_cat,
        "category_probabilities": cat_probs,
        "confidence_score": confidence,
        "academic_risk_level": risk_level,
        "improvement_recommendations": recs,
        "model_used": f"{metrics['regression']['best_model']} + {metrics['classification']['best_model']}",
        "dataset_type": metrics["dataset_type"],
        "dataset_notice": metrics["dataset_notice"],
        "features": row,
    }


if __name__ == "__main__":
    out = train_academic_ml_models(force_retrain=True)
    print("Academic ML trained successfully:")
    print("Best Regressor:", out["regression"]["best_model"], out["regression"]["models"])
    print("Best Classifier:", out["classification"]["best_model"])

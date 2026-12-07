"""Model training, preprocessing pipeline, feature selection, evaluation, and export."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.feature_selection import SelectKBest, f_classif, f_regression
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from src.config import (
    FIGURES_DIR,
    GRADE_TIER_LABELS,
    METRICS_PATH,
    MODELS_DIR,
    RANDOM_STATE,
    TEST_SIZE,
    get_feature_columns,
)
from src.data_prep import clean_student_dataframe, load_dataset
from src.eda import generate_eda_artifacts


def build_preprocessor(include_prior_grades: bool = True) -> ColumnTransformer:
    """Create a ColumnTransformer with imputation, scaling, and one-hot encoding."""
    numeric_cols, categorical_cols = get_feature_columns(include_prior_grades=include_prior_grades)

    numeric_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    categorical_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])

    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, numeric_cols),
            ("cat", categorical_pipeline, categorical_cols),
        ]
    )


def _get_regressors() -> dict[str, object]:
    return {
        "Linear Regression": LinearRegression(),
        "Decision Tree Regressor": DecisionTreeRegressor(
            max_depth=6, min_samples_leaf=5, random_state=RANDOM_STATE
        ),
        "Random Forest Regressor": RandomForestRegressor(
            n_estimators=250, max_depth=12, min_samples_leaf=2, random_state=RANDOM_STATE, n_jobs=-1
        ),
    }


def _get_classifiers() -> dict[str, object]:
    return {
        "Logistic Regression": LogisticRegression(max_iter=1500, random_state=RANDOM_STATE),
        "Decision Tree Classifier": DecisionTreeClassifier(
            max_depth=6, min_samples_leaf=5, random_state=RANDOM_STATE
        ),
        "Random Forest Classifier": RandomForestClassifier(
            n_estimators=250, max_depth=12, min_samples_leaf=2, random_state=RANDOM_STATE, n_jobs=-1
        ),
    }


def _slugify(name: str) -> str:
    return name.lower().replace(" ", "_")


def _compute_univariate_feature_selection(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    include_prior_grades: bool,
    task: str,
    top_k: int = 12,
) -> list[dict]:
    """Run SelectKBest univariate feature scoring (f_regression / f_classif) on preprocessed features."""
    preprocessor = build_preprocessor(include_prior_grades)
    X_proc = preprocessor.fit_transform(X_train)
    score_fn = f_regression if task == "regression" else f_classif

    k = min(top_k, X_proc.shape[1])
    selector = SelectKBest(score_func=score_fn, k=k)
    selector.fit(X_proc, y_train)

    feature_names = [n.split("__", 1)[-1] for n in preprocessor.get_feature_names_out()]
    scores = np.nan_to_num(selector.scores_, nan=0.0)
    order = np.argsort(scores)[::-1][:k]

    return [
        {"feature": feature_names[i], "f_score": round(float(scores[i]), 2)}
        for i in order
    ]


def _extract_feature_importances(pipeline: Pipeline, top_n: int = 12) -> list[dict]:
    """Extract normalized feature importances from a fitted sklearn Pipeline."""
    preprocessor: ColumnTransformer = pipeline.named_steps["preprocessor"]
    estimator = pipeline.named_steps["model"]
    feature_names = preprocessor.get_feature_names_out()

    if hasattr(estimator, "feature_importances_"):
        raw_scores = np.asarray(estimator.feature_importances_, dtype=float)
    elif hasattr(estimator, "coef_"):
        coef = np.asarray(estimator.coef_, dtype=float)
        raw_scores = np.mean(np.abs(coef), axis=0) if coef.ndim > 1 else np.abs(coef)
    else:
        return []

    total = raw_scores.sum()
    if total > 0:
        raw_scores = raw_scores / total

    cleaned_names = [name.split("__", 1)[-1] for name in feature_names]
    order = np.argsort(raw_scores)[::-1][:top_n]
    return [
        {"feature": cleaned_names[i], "importance": round(float(raw_scores[i]), 4)}
        for i in order
    ]


def _evaluate_regression_suite(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    include_prior_grades: bool,
    mode_key: str,
    models_dir: Path,
) -> tuple[str, Pipeline, list[dict]]:
    cv = KFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    results = []
    best_name = ""
    best_pipeline = None
    best_cv_rmse = float("inf")

    for name, estimator in _get_regressors().items():
        pipe = Pipeline([
            ("preprocessor", build_preprocessor(include_prior_grades)),
            ("model", estimator),
        ])
        cv_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="neg_root_mean_squared_error")
        cv_rmse = float(-cv_scores.mean())

        pipe.fit(X_train, y_train)
        preds = np.clip(pipe.predict(X_test), 0, 20)

        test_mae = float(mean_absolute_error(y_test, preds))
        test_mse = float(mean_squared_error(y_test, preds))
        test_rmse = float(root_mean_squared_error(y_test, preds))
        test_r2 = float(r2_score(y_test, preds))

        joblib.dump(pipe, models_dir / f"regressor_{mode_key}_{_slugify(name)}.joblib")

        results.append({
            "model": name,
            "cv_rmse": round(cv_rmse, 4),
            "test_mae": round(test_mae, 4),
            "test_mse": round(test_mse, 4),
            "test_rmse": round(test_rmse, 4),
            "test_r2": round(test_r2, 4),
        })

        if cv_rmse < best_cv_rmse:
            best_cv_rmse = cv_rmse
            best_name = name
            best_pipeline = pipe

    results.sort(key=lambda r: r["cv_rmse"])
    return best_name, best_pipeline, results


def _evaluate_classification_suite(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    include_prior_grades: bool,
    is_binary: bool,
    labels: list[str] | list[int],
    task_prefix: str,
    mode_key: str,
    models_dir: Path,
) -> tuple[str, Pipeline, list[dict], list[list[int]]]:
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    results = []
    best_name = ""
    best_pipeline = None
    best_cv_f1 = -1.0
    best_cm = []

    for name, estimator in _get_classifiers().items():
        pipe = Pipeline([
            ("preprocessor", build_preprocessor(include_prior_grades)),
            ("model", estimator),
        ])
        cv_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="f1_weighted")
        cv_f1 = float(cv_scores.mean())

        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        acc = float(accuracy_score(y_test, preds))
        prec = float(precision_score(y_test, preds, average="weighted", zero_division=0))
        rec = float(recall_score(y_test, preds, average="weighted", zero_division=0))
        f1 = float(f1_score(y_test, preds, average="weighted", zero_division=0))

        joblib.dump(pipe, models_dir / f"{task_prefix}_{mode_key}_{_slugify(name)}.joblib")

        row = {
            "model": name,
            "cv_f1_weighted": round(cv_f1, 4),
            "test_accuracy": round(acc, 4),
            "test_precision": round(prec, 4),
            "test_recall": round(rec, 4),
            "test_f1_weighted": round(f1, 4),
        }

        if is_binary and hasattr(pipe, "predict_proba"):
            probs = pipe.predict_proba(X_test)[:, 1]
            row["test_roc_auc"] = round(float(roc_auc_score(y_test, probs)), 4)

        results.append(row)

        if cv_f1 > best_cv_f1:
            best_cv_f1 = cv_f1
            best_name = name
            best_pipeline = pipe
            best_cm = confusion_matrix(y_test, preds, labels=labels).tolist()

    results.sort(key=lambda r: r["cv_f1_weighted"], reverse=True)
    return best_name, best_pipeline, results, best_cm


def _plot_model_comparison(metrics: dict, figures_dir: Path) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))

    reg_rows = []
    for mode_key, label in [("full", "Full-Feature (with G1/G2)"), ("early_warning", "Early-Warning (no G1/G2)")]:
        for r in metrics["modes"][mode_key]["regression"]["models"]:
            reg_rows.append({"Model": r["model"], "R²": r["test_r2"], "Mode": label})
    reg_df = pd.DataFrame(reg_rows)
    sns.barplot(data=reg_df, x="Model", y="R²", hue="Mode", palette=["#2563eb", "#f59e0b"], ax=axes[0])
    axes[0].set_title("Regression Test R² Score Comparison")
    axes[0].set_ylim(0, 1.05)
    axes[0].tick_params(axis="x", rotation=12)

    cls_rows = []
    for mode_key, label in [("full", "Full-Feature (with G1/G2)"), ("early_warning", "Early-Warning (no G1/G2)")]:
        for r in metrics["modes"][mode_key]["classification_binary"]["models"]:
            cls_rows.append({"Model": r["model"], "F1": r["test_f1_weighted"], "Mode": label})
    cls_df = pd.DataFrame(cls_rows)
    sns.barplot(data=cls_df, x="Model", y="F1", hue="Mode", palette=["#10b981", "#8b5cf6"], ax=axes[1])
    axes[1].set_title("Pass/Fail Classification F1-Score Comparison")
    axes[1].set_ylim(0, 1.05)
    axes[1].tick_params(axis="x", rotation=12)

    plt.tight_layout()
    plt.savefig(figures_dir / "model_comparison.png", bbox_inches="tight")
    plt.close(fig)


def _plot_feature_importances(metrics: dict, figures_dir: Path) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    for ax, (mode_key, title, color) in zip(
        axes,
        [
            ("full", "Top Predictors — Full-Feature Regression", "#2563eb"),
            ("early_warning", "Top Predictors — Early-Warning Regression", "#10b981"),
        ],
    ):
        items = metrics["modes"][mode_key]["regression"]["feature_importances"][:10]
        if items:
            imp_df = pd.DataFrame(items).iloc[::-1]
            sns.barplot(data=imp_df, x="importance", y="feature", color=color, ax=ax)
        ax.set_title(title)
        ax.set_xlabel("Relative Importance")
        ax.set_ylabel("")

    plt.tight_layout()
    plt.savefig(figures_dir / "feature_importance.png", bbox_inches="tight")
    plt.close(fig)


def _plot_confusion_matrices(metrics: dict, figures_dir: Path) -> None:
    sns.set_theme(style="white", context="notebook")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    cm_bin = np.array(metrics["modes"]["full"]["classification_binary"]["confusion_matrix"])
    sns.heatmap(
        cm_bin,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=["Fail", "Pass"],
        yticklabels=["Fail", "Pass"],
        ax=axes[0],
    )
    axes[0].set_title("Full-Feature Pass/Fail Confusion Matrix")
    axes[0].set_xlabel("Predicted")
    axes[0].set_ylabel("Actual")

    cm_tier = np.array(metrics["modes"]["full"]["classification_tier"]["confusion_matrix"])
    sns.heatmap(
        cm_tier,
        annot=True,
        fmt="d",
        cmap="Greens",
        xticklabels=GRADE_TIER_LABELS,
        yticklabels=GRADE_TIER_LABELS,
        ax=axes[1],
    )
    axes[1].set_title("Full-Feature Grade Category Confusion Matrix")
    axes[1].set_xlabel("Predicted")
    axes[1].set_ylabel("Actual")

    plt.tight_layout()
    plt.savefig(figures_dir / "confusion_matrices.png", bbox_inches="tight")
    plt.close(fig)


def train_all_models(
    df: pd.DataFrame | None = None,
    models_dir: Path = MODELS_DIR,
    metrics_path: Path = METRICS_PATH,
    figures_dir: Path = FIGURES_DIR,
) -> dict:
    """Clean dataset, run EDA, train & compare all required models, and export artifacts."""
    models_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)

    if df is None:
        df = load_dataset()
    df, clean_stats = clean_student_dataframe(df)

    generate_eda_artifacts(df=df, figures_dir=figures_dir)

    strat_col = df["grade_tier"] if df["grade_tier"].value_counts().min() >= 2 else None
    train_idx, test_idx = train_test_split(
        df.index,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=strat_col,
    )

    metrics = {
        "dataset_rows": int(len(df)),
        "train_rows": int(len(train_idx)),
        "test_rows": int(len(test_idx)),
        "preprocessing": clean_stats,
        "modes": {},
    }

    for mode_key, include_prior in [("full", True), ("early_warning", False)]:
        num_cols, cat_cols = get_feature_columns(include_prior_grades=include_prior)
        feature_cols = num_cols + cat_cols

        X_train = df.loc[train_idx, feature_cols]
        X_test = df.loc[test_idx, feature_cols]

        # 1. Regression (G3)
        y_reg_train = df.loc[train_idx, "G3"]
        y_reg_test = df.loc[test_idx, "G3"]
        best_reg_name, best_reg_pipe, reg_results = _evaluate_regression_suite(
            X_train, X_test, y_reg_train, y_reg_test, include_prior, mode_key, models_dir
        )
        joblib.dump(best_reg_pipe, models_dir / f"regressor_{mode_key}.joblib")

        # 2. Binary Classification (Pass/Fail: 1=Pass, 0=Fail)
        y_bin_train = df.loc[train_idx, "pass_binary"]
        y_bin_test = df.loc[test_idx, "pass_binary"]
        best_bin_name, best_bin_pipe, bin_results, bin_cm = _evaluate_classification_suite(
            X_train,
            X_test,
            y_bin_train,
            y_bin_test,
            include_prior,
            is_binary=True,
            labels=[0, 1],
            task_prefix="classifier_binary",
            mode_key=mode_key,
            models_dir=models_dir,
        )
        joblib.dump(best_bin_pipe, models_dir / f"classifier_binary_{mode_key}.joblib")

        # 3. Multi-class Classification (Grade Category: F, D, C, B, A)
        y_tier_train = df.loc[train_idx, "grade_tier"]
        y_tier_test = df.loc[test_idx, "grade_tier"]
        best_tier_name, best_tier_pipe, tier_results, tier_cm = _evaluate_classification_suite(
            X_train,
            X_test,
            y_tier_train,
            y_tier_test,
            include_prior,
            is_binary=False,
            labels=GRADE_TIER_LABELS,
            task_prefix="classifier_tier",
            mode_key=mode_key,
            models_dir=models_dir,
        )
        joblib.dump(best_tier_pipe, models_dir / f"classifier_tier_{mode_key}.joblib")

        metrics["modes"][mode_key] = {
            "include_prior_grades": include_prior,
            "raw_feature_count": len(feature_cols),
            "encoded_feature_count": int(best_reg_pipe.named_steps["preprocessor"].transform(X_train[:1]).shape[1]),
            "selected_features_regression": _compute_univariate_feature_selection(
                X_train, y_reg_train, include_prior, task="regression"
            ),
            "selected_features_classification": _compute_univariate_feature_selection(
                X_train, y_bin_train, include_prior, task="classification"
            ),
            "regression": {
                "best_model": best_reg_name,
                "models": reg_results,
                "feature_importances": _extract_feature_importances(best_reg_pipe),
            },
            "classification_binary": {
                "best_model": best_bin_name,
                "models": bin_results,
                "confusion_matrix": bin_cm,
                "feature_importances": _extract_feature_importances(best_bin_pipe),
            },
            "classification_tier": {
                "best_model": best_tier_name,
                "labels": GRADE_TIER_LABELS,
                "models": tier_results,
                "confusion_matrix": tier_cm,
                "feature_importances": _extract_feature_importances(best_tier_pipe),
            },
        }

    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    _plot_model_comparison(metrics, figures_dir)
    _plot_feature_importances(metrics, figures_dir)
    _plot_confusion_matrices(metrics, figures_dir)

    return metrics


if __name__ == "__main__":
    summary = train_all_models()
    for mode_key, data in summary["modes"].items():
        reg_best = data["regression"]["models"][0]
        bin_best = data["classification_binary"]["models"][0]
        tier_best = data["classification_tier"]["models"][0]
        print(f"[{mode_key}] Best Reg: {reg_best['model']} (R2={reg_best['test_r2']}, MAE={reg_best['test_mae']}, MSE={reg_best['test_mse']})")
        print(f"[{mode_key}] Best Pass/Fail: {bin_best['model']} (Acc={bin_best['test_accuracy']}, Prec={bin_best['test_precision']}, Rec={bin_best['test_recall']}, F1={bin_best['test_f1_weighted']})")
        print(f"[{mode_key}] Best Tier: {tier_best['model']} (Acc={tier_best['test_accuracy']}, F1={tier_best['test_f1_weighted']})")

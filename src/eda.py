"""Exploratory Data Analysis summary and visualization generator."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from src.config import EDA_SUMMARY_PATH, FIGURES_DIR, GRADE_TIER_LABELS
from src.data_prep import clean_student_dataframe, load_dataset


def _configure_style() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 140
    plt.rcParams["axes.titlesize"] = 12
    plt.rcParams["axes.titleweight"] = "bold"


def generate_eda_artifacts(
    df: pd.DataFrame | None = None,
    figures_dir: Path = FIGURES_DIR,
    summary_path: Path = EDA_SUMMARY_PATH,
) -> dict:
    """Compute EDA statistics and generate EDA plots covering grades, study time, attendance, and factors."""
    _configure_style()
    figures_dir.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    if df is None:
        df = load_dataset()
    df, clean_stats = clean_student_dataframe(df)

    # 1. Target distribution & grade tier breakdown
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    has_subject = "subject" in df.columns and df["subject"].nunique() > 1
    if has_subject:
        sns.histplot(
            data=df,
            x="G3",
            hue="subject",
            bins=21,
            kde=True,
            palette={"math": "#2563eb", "portuguese": "#10b981"},
            ax=axes[0],
        )
    else:
        sns.histplot(data=df, x="G3", bins=21, kde=True, color="#2563eb", ax=axes[0])

    axes[0].axvline(10, color="#ef4444", linestyle="--", linewidth=1.4, label="Pass Threshold (10)")
    axes[0].set_title("Final Grade (G3) Distribution")
    axes[0].set_xlabel("Final Grade G3 (0–20)")
    axes[0].set_ylabel("Student Count")
    axes[0].legend()

    tier_counts = df["grade_tier"].value_counts().reindex(GRADE_TIER_LABELS, fill_value=0)
    tier_palette = ["#ef4444", "#f59e0b", "#eab308", "#3b82f6", "#10b981"]
    sns.barplot(x=tier_counts.index, y=tier_counts.values, hue=tier_counts.index, palette=tier_palette, legend=False, ax=axes[1])
    axes[1].set_title("Grade Tier Breakdown (A–F)")
    axes[1].set_xlabel("Grade Tier")
    axes[1].set_ylabel("Student Count")
    for idx, val in enumerate(tier_counts.values):
        axes[1].text(idx, val + max(2, int(len(df) * 0.008)), str(int(val)), ha="center", va="bottom", fontsize=9, fontweight="bold")

    plt.tight_layout()
    plt.savefig(figures_dir / "target_distribution.png", bbox_inches="tight")
    plt.close(fig)

    # 2. Correlation heatmap for key numeric attributes
    candidate_corr_cols = [
        "age", "Medu", "Fedu", "traveltime", "studytime",
        "failures", "famrel", "freetime", "goout", "Dalc",
        "Walc", "health", "absences", "G1", "G2", "G3",
    ]
    corr_cols = [c for c in candidate_corr_cols if c in df.columns]
    corr = df[corr_cols].corr()
    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(
        corr,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        center=0,
        square=True,
        linewidths=0.4,
        annot_kws={"size": 7.5},
        ax=ax,
    )
    ax.set_title("Numeric Feature Correlation Matrix")
    plt.tight_layout()
    plt.savefig(figures_dir / "correlation_heatmap.png", bbox_inches="tight")
    plt.close(fig)

    # 3. Behavioral factors (Study Time, Past Failures, Attendance/Absences)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.3))
    sns.boxplot(data=df, x="studytime", y="G3", hue="studytime", palette="Blues", legend=False, ax=axes[0])
    axes[0].set_title("Weekly Study Time vs G3")
    axes[0].set_xlabel("Study Time (1:<2h, 2:2-5h, 3:5-10h, 4:>10h)")
    axes[0].set_ylabel("Final Grade (G3)")

    sns.boxplot(data=df, x="failures", y="G3", hue="failures", palette="Reds_r", legend=False, ax=axes[1])
    axes[1].set_title("Past Class Failures vs G3")
    axes[1].set_xlabel("Past Failures")
    axes[1].set_ylabel("Final Grade (G3)")

    sns.scatterplot(
        data=df,
        x="absences",
        y="G3",
        hue="pass_fail",
        palette={"Pass": "#10b981", "Fail": "#ef4444"},
        alpha=0.65,
        ax=axes[2],
    )
    axes[2].set_title("Student Absences (Attendance) vs G3")
    axes[2].set_xlabel("Number of Absences")
    axes[2].set_ylabel("Final Grade (G3)")

    plt.tight_layout()
    plt.savefig(figures_dir / "behavioral_factors.png", bbox_inches="tight")
    plt.close(fig)

    # 4. Previous grades (G1, G2) & academic support factors vs G3
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.3))
    if "G1" in df.columns:
        sns.regplot(
            data=df,
            x="G1",
            y="G3",
            scatter_kws={"alpha": 0.45, "color": "#2563eb"},
            line_kws={"color": "#ef4444", "linewidth": 2},
            ax=axes[0],
        )
        axes[0].set_title("1st Period Grade (G1) vs Final Grade (G3)")
        axes[0].set_xlabel("G1 Grade (0–20)")
        axes[0].set_ylabel("Final Grade (G3)")

    if "G2" in df.columns:
        sns.regplot(
            data=df,
            x="G2",
            y="G3",
            scatter_kws={"alpha": 0.45, "color": "#10b981"},
            line_kws={"color": "#ef4444", "linewidth": 2},
            ax=axes[1],
        )
        axes[1].set_title("2nd Period Grade (G2) vs Final Grade (G3)")
        axes[1].set_xlabel("G2 Grade (0–20)")
        axes[1].set_ylabel("Final Grade (G3)")

    sns.boxplot(data=df, x="higher", y="G3", hue="famsup", palette={"yes": "#3b82f6", "no": "#f59e0b"}, ax=axes[2])
    axes[2].set_title("Higher Ed Goal & Family Support vs G3")
    axes[2].set_xlabel("Wants Higher Education (yes / no)")
    axes[2].set_ylabel("Final Grade (G3)")

    plt.tight_layout()
    plt.savefig(figures_dir / "previous_grades_and_support.png", bbox_inches="tight")
    plt.close(fig)

    g3_corr = corr["G3"].drop("G3").sort_values(key=lambda s: s.abs(), ascending=False)
    summary = {
        "total_records": int(len(df)),
        "math_records": int((df["subject"] == "math").sum()) if "subject" in df.columns else 0,
        "portuguese_records": int((df["subject"] == "portuguese").sum()) if "subject" in df.columns else 0,
        "feature_count": int(df.shape[1]),
        "missing_values": clean_stats["missing_values_after"],
        "preprocessing": clean_stats,
        "mean_g3": round(float(df["G3"].mean()), 2),
        "median_g3": round(float(df["G3"].median()), 2),
        "std_g3": round(float(df["G3"].std()), 2),
        "mean_absences": round(float(df["absences"].mean()), 2),
        "pass_rate_pct": round(float((df["pass_fail"] == "Pass").mean() * 100), 2),
        "subject_mean_g3": {
            "math": round(float(df.loc[df["subject"] == "math", "G3"].mean()), 2) if "subject" in df.columns and (df["subject"] == "math").any() else None,
            "portuguese": round(float(df.loc[df["subject"] == "portuguese", "G3"].mean()), 2) if "subject" in df.columns and (df["subject"] == "portuguese").any() else None,
        },
        "grade_tier_counts": {tier: int(tier_counts[tier]) for tier in GRADE_TIER_LABELS},
        "top_correlations_with_g3": [
            {"feature": feat, "correlation": round(float(val), 3)}
            for feat, val in g3_corr.head(10).items()
        ],
    }

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary


if __name__ == "__main__":
    result = generate_eda_artifacts()
    print(f"Generated EDA artifacts. Total records: {result['total_records']}, Pass rate: {result['pass_rate_pct']}%")

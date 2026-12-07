"""Data loading, cleaning, deduplication, target engineering, and normalization."""

from __future__ import annotations

import io
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

from src.config import (
    CATEGORICAL_FEATURES,
    COMBINED_DATA_PATH,
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    FEATURE_DEFAULTS,
    NUMERIC_BASE_FEATURES,
    PRIOR_GRADE_FEATURES,
    get_feature_columns,
    score_to_grade_tier,
    score_to_pass_fail,
)

UCI_DATASET_URL = "https://archive.ics.uci.edu/static/public/320/student+performance.zip"


def ensure_raw_dataset(raw_dir: Path = DATA_RAW_DIR) -> tuple[Path, Path]:
    """Ensure UCI student-mat.csv and student-por.csv exist locally, downloading if needed."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    math_path = raw_dir / "student-mat.csv"
    por_path = raw_dir / "student-por.csv"

    if math_path.exists() and por_path.exists():
        return math_path, por_path

    response = urllib.request.urlopen(UCI_DATASET_URL, timeout=30)
    with zipfile.ZipFile(io.BytesIO(response.read())) as outer_zip:
        outer_zip.extractall(raw_dir)

    inner_zip_path = raw_dir / "student.zip"
    if inner_zip_path.exists():
        with zipfile.ZipFile(inner_zip_path) as inner_zip:
            inner_zip.extractall(raw_dir)

    if not (math_path.exists() and por_path.exists()):
        raise FileNotFoundError("Failed to locate student-mat.csv and student-por.csv after download.")

    return math_path, por_path


def add_derived_targets(df: pd.DataFrame) -> pd.DataFrame:
    """Attach pass/fail and grade tier columns derived from G3."""
    out = df.copy()
    out["pass_fail"] = out["G3"].apply(score_to_pass_fail)
    out["pass_binary"] = (out["pass_fail"] == "Pass").astype(int)
    out["grade_tier"] = out["G3"].apply(score_to_grade_tier)
    return out


def clean_student_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean missing values, strip strings, remove duplicate records, and validate targets."""
    out = df.copy()
    raw_rows = int(len(out))
    missing_before = int(out.isna().sum().sum())

    # Strip whitespace in object/string columns
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].astype(str).str.strip().replace({"nan": pd.NA, "": pd.NA})

    # Drop exact duplicate rows
    out = out.drop_duplicates().reset_index(drop=True)
    duplicates_removed = raw_rows - int(len(out))

    # Ensure expected feature columns exist and handle missing values cleanly
    for col in NUMERIC_BASE_FEATURES + PRIOR_GRADE_FEATURES:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
            median_val = out[col].median()
            fill_val = FEATURE_DEFAULTS[col] if pd.isna(median_val) else median_val
            out[col] = out[col].fillna(fill_val)

    for col in CATEGORICAL_FEATURES:
        if col not in out.columns:
            out[col] = FEATURE_DEFAULTS[col]
        else:
            mode_series = out[col].mode(dropna=True)
            fill_val = mode_series.iloc[0] if not mode_series.empty else FEATURE_DEFAULTS[col]
            out[col] = out[col].fillna(fill_val).astype(str)

    if "G3" in out.columns:
        out["G3"] = pd.to_numeric(out["G3"], errors="coerce")
        out = out.dropna(subset=["G3"]).reset_index(drop=True)
        out["G3"] = out["G3"].clip(0, 20)
        out = add_derived_targets(out)

    stats = {
        "raw_rows": raw_rows,
        "cleaned_rows": int(len(out)),
        "duplicates_removed": duplicates_removed,
        "missing_values_before": missing_before,
        "missing_values_after": int(out.isna().sum().sum()),
    }
    return out, stats


def parse_uploaded_csv(raw_bytes: bytes) -> pd.DataFrame:
    """Parse a comma- or semicolon-delimited uploaded CSV into a DataFrame."""
    text = raw_bytes.decode("utf-8", errors="replace")
    first_line = text.splitlines()[0] if text.splitlines() else ""
    sep = ";" if first_line.count(";") > first_line.count(",") else ","
    return pd.read_csv(io.StringIO(text), sep=sep)


def build_combined_dataset(
    raw_dir: Path = DATA_RAW_DIR,
    output_path: Path = COMBINED_DATA_PATH,
) -> pd.DataFrame:
    """Load Math and Portuguese UCI datasets, clean them, engineer targets, and save CSV."""
    math_path, por_path = ensure_raw_dataset(raw_dir)

    math_df = pd.read_csv(math_path, sep=";")
    math_df["subject"] = "math"

    por_df = pd.read_csv(por_path, sep=";")
    por_df["subject"] = "portuguese"

    combined = pd.concat([math_df, por_df], ignore_index=True)
    combined, _ = clean_student_dataframe(combined)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output_path, index=False)
    return combined


def load_dataset(path: Path = COMBINED_DATA_PATH) -> pd.DataFrame:
    """Load the combined processed dataset, building it first if not yet generated."""
    if not path.exists():
        return build_combined_dataset(output_path=path)
    return pd.read_csv(path)


def prepare_inference_dataframe(
    records: list[dict] | pd.DataFrame,
    include_prior_grades: bool = True,
) -> pd.DataFrame:
    """Normalize single or batch records into the exact feature schema expected by pipelines."""
    df = records.copy() if isinstance(records, pd.DataFrame) else pd.DataFrame(records)
    numeric_cols, categorical_cols = get_feature_columns(include_prior_grades=include_prior_grades)

    for col in numeric_cols:
        if col not in df.columns:
            df[col] = FEATURE_DEFAULTS[col]
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(FEATURE_DEFAULTS[col])

    for col in categorical_cols:
        if col not in df.columns:
            df[col] = FEATURE_DEFAULTS[col]
        df[col] = df[col].fillna(FEATURE_DEFAULTS[col]).astype(str).str.strip()

    return df[numeric_cols + categorical_cols]


if __name__ == "__main__":
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    dataset = build_combined_dataset()
    print(f"Built combined dataset: {dataset.shape[0]} rows, {dataset.shape[1]} columns -> {COMBINED_DATA_PATH}")

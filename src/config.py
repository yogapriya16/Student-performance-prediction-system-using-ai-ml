"""Shared paths, feature definitions, and grading mappings."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

COMBINED_DATA_PATH = DATA_PROCESSED_DIR / "students_combined.csv"
METRICS_PATH = REPORTS_DIR / "metrics.json"
EDA_SUMMARY_PATH = REPORTS_DIR / "eda_summary.json"

RANDOM_STATE = 42
TEST_SIZE = 0.2
PASS_THRESHOLD = 10  # Portuguese 0-20 grading scale: >= 10 is Pass

NUMERIC_BASE_FEATURES = [
    "age",
    "Medu",
    "Fedu",
    "traveltime",
    "studytime",
    "failures",
    "famrel",
    "freetime",
    "goout",
    "Dalc",
    "Walc",
    "health",
    "absences",
]

PRIOR_GRADE_FEATURES = ["G1", "G2"]

CATEGORICAL_FEATURES = [
    "subject",
    "school",
    "sex",
    "address",
    "famsize",
    "Pstatus",
    "Mjob",
    "Fjob",
    "reason",
    "guardian",
    "schoolsup",
    "famsup",
    "paid",
    "activities",
    "nursery",
    "higher",
    "internet",
    "romantic",
]

GRADE_TIER_LABELS = ["F", "D", "C", "B", "A"]

FEATURE_DEFAULTS = {
    "subject": "math",
    "school": "GP",
    "sex": "F",
    "age": 17,
    "address": "U",
    "famsize": "GT3",
    "Pstatus": "T",
    "Medu": 3,
    "Fedu": 3,
    "Mjob": "services",
    "Fjob": "other",
    "reason": "course",
    "guardian": "mother",
    "traveltime": 1,
    "studytime": 2,
    "failures": 0,
    "schoolsup": "no",
    "famsup": "yes",
    "paid": "no",
    "activities": "yes",
    "nursery": "yes",
    "higher": "yes",
    "internet": "yes",
    "romantic": "no",
    "famrel": 4,
    "freetime": 3,
    "goout": 3,
    "Dalc": 1,
    "Walc": 2,
    "health": 4,
    "absences": 4,
    "G1": 12,
    "G2": 12,
}


def score_to_grade_tier(score: float) -> str:
    """Map a 0-20 final grade (G3) to a grade tier (A, B, C, D, or F)."""
    if score >= 16:
        return "A"
    if score >= 14:
        return "B"
    if score >= 12:
        return "C"
    if score >= PASS_THRESHOLD:
        return "D"
    return "F"


def score_to_pass_fail(score: float) -> str:
    """Map a 0-20 final grade (G3) to Pass or Fail."""
    return "Pass" if score >= PASS_THRESHOLD else "Fail"


def get_feature_columns(include_prior_grades: bool = True) -> tuple[list[str], list[str]]:
    """Return (numeric_cols, categorical_cols) for the requested feature mode."""
    numeric_cols = list(NUMERIC_BASE_FEATURES)
    if include_prior_grades:
        numeric_cols.extend(PRIOR_GRADE_FEATURES)
    return numeric_cols, list(CATEGORICAL_FEATURES)

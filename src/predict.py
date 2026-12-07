"""Inference service for single-student and batch CSV student performance predictions."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.config import FEATURE_DEFAULTS, MODELS_DIR, score_to_grade_tier, score_to_pass_fail
from src.data_prep import prepare_inference_dataframe


def _slugify(name: str) -> str:
    return name.lower().replace(" ", "_")


@lru_cache(maxsize=24)
def _load_joblib_cached(path_str: str):
    return joblib.load(path_str)


def load_mode_models(
    mode_key: str,
    models_dir: Path = MODELS_DIR,
    regressor_name: str | None = None,
    binary_name: str | None = None,
    tier_name: str | None = None,
) -> dict:
    """Load trained pipelines for a feature mode ('full' or 'early_warning'), optionally by specific model name."""
    if mode_key not in {"full", "early_warning"}:
        raise ValueError(f"Unsupported mode: {mode_key}")

    reg_file = f"regressor_{mode_key}_{_slugify(regressor_name)}.joblib" if regressor_name else f"regressor_{mode_key}.joblib"
    bin_file = f"classifier_binary_{mode_key}_{_slugify(binary_name)}.joblib" if binary_name else f"classifier_binary_{mode_key}.joblib"
    tier_file = f"classifier_tier_{mode_key}_{_slugify(tier_name)}.joblib" if tier_name else f"classifier_tier_{mode_key}.joblib"

    return {
        "regressor": _load_joblib_cached(str(models_dir / reg_file)),
        "binary": _load_joblib_cached(str(models_dir / bin_file)),
        "tier": _load_joblib_cached(str(models_dir / tier_file)),
    }


def clear_model_cache() -> None:
    """Clear cached joblib models (called after retraining on a custom dataset)."""
    _load_joblib_cached.cache_clear()


def generate_recommendations(features: dict, predicted_g3: float, pass_prob: float) -> list[str]:
    """Generate actionable, student-specific academic guidance based on inputs and risk."""
    tips: list[str] = []

    studytime = float(features.get("studytime", FEATURE_DEFAULTS["studytime"]))
    absences = float(features.get("absences", FEATURE_DEFAULTS["absences"]))
    failures = float(features.get("failures", FEATURE_DEFAULTS["failures"]))
    dalc = float(features.get("Dalc", FEATURE_DEFAULTS["Dalc"]))
    walc = float(features.get("Walc", FEATURE_DEFAULTS["Walc"]))
    higher = str(features.get("higher", FEATURE_DEFAULTS["higher"])).lower()
    schoolsup = str(features.get("schoolsup", FEATURE_DEFAULTS["schoolsup"])).lower()
    famsup = str(features.get("famsup", FEATURE_DEFAULTS["famsup"])).lower()

    if studytime <= 1:
        tips.append("Increase weekly study time from <2 hours to at least 2–5 hours with structured revision blocks.")
    if absences >= 10:
        tips.append("High absence count detected (>=10): prioritize consistent attendance to prevent missed core concepts.")
    if failures >= 1:
        tips.append("Prior course failure indicates foundational gaps; schedule targeted tutoring or peer study sessions.")
    if dalc >= 3 or walc >= 4:
        tips.append("High alcohol consumption correlates with lower exam performance; consider wellness & routine adjustments.")
    if pass_prob < 0.65 and schoolsup == "no":
        tips.append("Student is in the moderate/high-risk band — enrolling in extra educational school support is advised.")
    if pass_prob < 0.65 and famsup == "no":
        tips.append("Encourage structured family study check-ins and a distraction-free study environment at home.")
    if higher == "no":
        tips.append("Discuss long-term academic and career goals to strengthen motivation toward higher education.")

    if not tips:
        if predicted_g3 >= 16:
            tips.append("Strong academic trajectory — maintain current study consistency and explore enrichment projects.")
        else:
            tips.append("Steady performance — focus on practice tests and early exam prep to move into the A/B grade category.")

    return tips


def predict_student(
    features: dict,
    include_prior_grades: bool = True,
    regressor_name: str | None = None,
    binary_name: str | None = None,
    tier_name: str | None = None,
) -> dict:
    """Predict final score, Pass/Fail outcome, Grade Category, and personalized recommendations."""
    mode_key = "full" if include_prior_grades else "early_warning"
    models = load_mode_models(
        mode_key,
        regressor_name=regressor_name,
        binary_name=binary_name,
        tier_name=tier_name,
    )
    X = prepare_inference_dataframe([features], include_prior_grades=include_prior_grades)

    pred_score = float(np.clip(models["regressor"].predict(X)[0], 0.0, 20.0))

    bin_probs = models["binary"].predict_proba(X)[0]
    bin_classes = list(models["binary"].classes_)
    pass_idx = bin_classes.index(1) if 1 in bin_classes else int(np.argmax(bin_probs))
    pass_prob = float(bin_probs[pass_idx])
    pass_label = "Pass" if pass_prob >= 0.5 else "Fail"

    tier_probs_raw = models["tier"].predict_proba(X)[0]
    tier_classes = list(models["tier"].classes_)
    tier_probs = {str(cls): round(float(prob) * 100, 1) for cls, prob in zip(tier_classes, tier_probs_raw)}
    pred_tier = str(models["tier"].predict(X)[0])

    if pass_prob >= 0.80:
        risk_level = "Low Risk"
    elif pass_prob >= 0.50:
        risk_level = "Moderate Risk"
    else:
        risk_level = "High Risk"

    return {
        "mode": mode_key,
        "predicted_g3": round(pred_score, 2),
        "predicted_percentage": round((pred_score / 20.0) * 100.0, 1),
        "score_derived_tier": score_to_grade_tier(pred_score),
        "score_derived_pass_fail": score_to_pass_fail(pred_score),
        "predicted_pass_fail": pass_label,
        "pass_probability_pct": round(pass_prob * 100.0, 1),
        "fail_probability_pct": round((1.0 - pass_prob) * 100.0, 1),
        "predicted_grade_tier": pred_tier,
        "grade_tier_probabilities": tier_probs,
        "risk_level": risk_level,
        "recommendations": generate_recommendations(features, pred_score, pass_prob),
    }


def predict_batch(df: pd.DataFrame, include_prior_grades: bool = True) -> pd.DataFrame:
    """Run batch predictions on an uploaded DataFrame and append prediction columns."""
    mode_key = "full" if include_prior_grades else "early_warning"
    models = load_mode_models(mode_key)
    X = prepare_inference_dataframe(df, include_prior_grades=include_prior_grades)

    scores = np.clip(models["regressor"].predict(X), 0.0, 20.0)
    bin_probs = models["binary"].predict_proba(X)
    bin_classes = list(models["binary"].classes_)
    pass_idx = bin_classes.index(1) if 1 in bin_classes else 0
    pass_probs = bin_probs[:, pass_idx]
    tiers = models["tier"].predict(X)

    out = df.copy()
    out["predicted_G3"] = np.round(scores, 2)
    out["predicted_pct"] = np.round((scores / 20.0) * 100.0, 1)
    out["predicted_pass_fail"] = np.where(pass_probs >= 0.5, "Pass", "Fail")
    out["pass_probability_pct"] = np.round(pass_probs * 100.0, 1)
    out["predicted_grade_tier"] = tiers
    return out

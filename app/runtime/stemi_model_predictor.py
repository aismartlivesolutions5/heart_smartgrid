
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin

BASE_DIR = Path(__file__).resolve().parent

TARGET_WORD_PATTERNS = [
    r"\bstemi\b",
    r"\bnstemi\b",
    r"\bacute mi\b",
    r"\bmi\b",
    r"\bmyocardial infarction\b",
    r"\binfarction\b",
    r"\bacute coronary syndrome\b",
    r"\bacs\b",
    r"\bcoronary syndrome\b",
    r"\bthrombolysis\b",
    r"\bthrombolysed\b",
]


# IMPORTANT:
# Saved pipeline expects this class name from __main__ while loading.
class TextColumnExtractor(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        return self

    def transform(self, X):
        if isinstance(X, pd.DataFrame):
            if X.shape[1] != 1:
                raise ValueError("TextColumnExtractor expects exactly one text column.")
            return X.iloc[:, 0].fillna("").astype(str).values
        if isinstance(X, pd.Series):
            return X.fillna("").astype(str).values
        arr = np.asarray(X)
        if arr.ndim == 2 and arr.shape[1] == 1:
            return pd.Series(arr[:, 0]).fillna("").astype(str).values
        return pd.Series(arr.ravel()).fillna("").astype(str).values


def normalize_yes_no(value: Any) -> float | None:
    if pd.isna(value):
        return None
    s = str(value).strip().lower()
    if s in {"yes", "y", "true", "1", "positive", "present"}:
        return 1.0
    if s in {"no", "n", "false", "0", "negative", "absent"}:
        return 0.0
    return None


def parse_dt(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce", dayfirst=True)


def safe_minutes(later: pd.Series, earlier: pd.Series) -> pd.Series:
    delta = (later - earlier).dt.total_seconds() / 60.0
    delta = delta.where(delta >= 0)
    delta = delta.where(delta <= 60 * 24 * 14)
    return delta


def clean_text_value(value: Any) -> str:
    if pd.isna(value):
        return ""
    s = str(value).strip().lower()
    s = re.sub(r"[^a-z0-9\s\-\_/]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def sanitize_target_words(text: str) -> str:
    s = clean_text_value(text)
    for pat in TARGET_WORD_PATTERNS:
        s = re.sub(pat, " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_keyword_flags(text: pd.Series, keywords: list[str], prefix: str) -> pd.DataFrame:
    out = {}
    lower = text.fillna("").astype(str).str.lower()
    for kw in keywords:
        col = f"{prefix}_{re.sub(r'[^a-z0-9]+', '_', kw.lower()).strip('_')}"
        out[col] = lower.str.contains(re.escape(kw.lower()), regex=True).astype(float)
    return pd.DataFrame(out)


def engineer_no_leakage_features(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()

    for col in ["incident_time", "onset_symptom_time", "ecg_datetime"]:
        if col in work.columns:
            work[col] = parse_dt(work[col])

    for col in ["chest_pain", "dyspnea_class", "syncope"]:
        if col in work.columns:
            work[f"{col}_bin"] = work[col].map(normalize_yes_no)

    if {"ecg_datetime", "onset_symptom_time"}.issubset(work.columns):
        work["symptom_to_ecg_minutes"] = safe_minutes(work["ecg_datetime"], work["onset_symptom_time"])
    if {"ecg_datetime", "incident_time"}.issubset(work.columns):
        work["incident_to_ecg_minutes"] = safe_minutes(work["ecg_datetime"], work["incident_time"])

    if "spo2" in work.columns:
        spo2_num = pd.to_numeric(work["spo2"], errors="coerce")
        work["low_spo2_flag"] = spo2_num.lt(94).astype(float)
    if "pulse" in work.columns:
        pulse_num = pd.to_numeric(work["pulse"], errors="coerce")
        work["tachy_like_flag"] = pulse_num.gt(100).astype(float)
        work["brady_like_flag"] = pulse_num.lt(60).astype(float)
    if "bp_sys" in work.columns:
        bp_sys_num = pd.to_numeric(work["bp_sys"], errors="coerce")
        work["hypotension_flag"] = bp_sys_num.lt(90).astype(float)
    if "bp_dia" in work.columns:
        bp_dia_num = pd.to_numeric(work["bp_dia"], errors="coerce")
        work["severe_hypotension_combo_flag"] = (
            (pd.to_numeric(work.get("bp_sys"), errors="coerce") < 90) |
            (bp_dia_num < 60)
        ).astype(float)

    for col in ["finding_in_ecg", "other_findings", "chest_pain_type"]:
        if col in work.columns:
            work[col] = work[col].map(clean_text_value)

    ecg_text_cols = [c for c in ["finding_in_ecg", "other_findings"] if c in work.columns]
    if ecg_text_cols:
        combined = work[ecg_text_cols].fillna("").agg(" ".join, axis=1).str.strip()
        work["ecg_text_sanitized"] = combined.map(sanitize_target_words)
    else:
        work["ecg_text_sanitized"] = ""

    ecg_keywords = [
        "st elevation",
        "t inversion",
        "q wave",
        "anterior",
        "inferior",
        "lateral",
        "posterior",
        "tachycardia",
        "bradycardia",
        "heart block",
        "arrhythmia",
        "sinus rhythm",
        "sinus tachycardia",
        "poor r wave progression",
    ]
    kw_df = build_keyword_flags(work["ecg_text_sanitized"], ecg_keywords, "ecg_kw")
    work = pd.concat([work, kw_df], axis=1)

    return work


def select_feature_columns(df: pd.DataFrame) -> list[str]:
    numeric_cols = [
        c for c in [
            "age",
            "pulse",
            "bp_sys",
            "bp_dia",
            "spo2",
            "chest_pain_bin",
            "dyspnea_class_bin",
            "syncope_bin",
            "symptom_to_ecg_minutes",
            "incident_to_ecg_minutes",
            "low_spo2_flag",
            "tachy_like_flag",
            "brady_like_flag",
            "hypotension_flag",
            "severe_hypotension_combo_flag",
        ] if c in df.columns
    ]
    numeric_cols += [c for c in df.columns if c.startswith("ecg_kw_")]

    categorical_cols = [
        c for c in [
            "gender",
            "chest_pain_type",
        ] if c in df.columns
    ]

    text_cols = [c for c in ["ecg_text_sanitized"] if c in df.columns]
    return numeric_cols + categorical_cols + text_cols


def confidence_band(probability: float, alert_threshold: float = 0.30, high_conf_threshold: float = 0.56) -> str:
    if probability >= high_conf_threshold:
        return "high_confidence_stemi_suspicion"
    if probability >= alert_threshold:
        return "probable_stemi_urgent_review"
    return "lower_stemi_likelihood"


def load_pipeline(pipeline_path: str | Path):
    fp = Path(pipeline_path)
    if not fp.exists():
        raise FileNotFoundError(f"Pipeline not found: {fp}")
    return joblib.load(fp)


def predict_case(
    case_payload: dict[str, Any],
    *,
    pipeline_path: str | Path,
    alert_threshold: float = 0.30,
    high_conf_threshold: float = 0.56,
) -> dict[str, Any]:
    pipeline = load_pipeline(pipeline_path)

    raw_df = pd.DataFrame([case_payload])
    feat_df = engineer_no_leakage_features(raw_df)
    feature_cols = select_feature_columns(feat_df)
    X = feat_df[feature_cols].copy()

    probability = float(pipeline.predict_proba(X)[:, 1][0])
    predicted_label = int(probability >= alert_threshold)

    return {
        "case_id": str(case_payload.get("case_id", "")),
        "predicted_probability": probability,
        "predicted_label_at_alert_threshold": predicted_label,
        "alert_threshold": float(alert_threshold),
        "high_confidence_threshold": float(high_conf_threshold),
        "confidence_band": confidence_band(probability, alert_threshold, high_conf_threshold),
        "model_name": getattr(pipeline, "model_name", "unknown"),
        "model_threshold_from_training": getattr(pipeline, "threshold", None),
        "features_used": feature_cols,
    }


def default_demo_payload() -> dict[str, Any]:
    return {
        "case_id": "predictor_demo_case",
        "age": 58,
        "gender": "Male",
        "pulse": 106,
        "bp_sys": 118,
        "bp_dia": 76,
        "spo2": 97,
        "chest_pain": "Yes",
        "chest_pain_type": "central chest pain radiating to left arm",
        "dyspnea_class": "Yes",
        "syncope": "No",
        "incident_time": "2026-04-09T09:00:00",
        "onset_symptom_time": "2026-04-09T09:05:00",
        "ecg_datetime": "2026-04-09T09:28:00",
        "finding_in_ecg": "Anterior wall st elevation with q wave changes",
        "other_findings": "Sinus tachycardia",
    }


def parse_args() -> argparse.Namespace:
    default_pipeline = BASE_DIR / "stemi_model_artifacts_no_leakage" / "stemi_no_leakage_pipeline.joblib"

    parser = argparse.ArgumentParser(description="Predict STEMI probability from one case payload.")
    parser.add_argument("--pipeline", type=str, default=str(default_pipeline), help="Path to trained joblib pipeline")
    parser.add_argument("--json-file", type=str, default="", help="Path to JSON payload file for one case")
    parser.add_argument("--alert-threshold", type=float, default=0.30, help="Operational alert threshold")
    parser.add_argument("--high-conf-threshold", type=float, default=0.56, help="High confidence threshold")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    if args.json_file:
        payload_path = Path(args.json_file)
        if not payload_path.exists():
            raise FileNotFoundError(f"JSON payload file not found: {payload_path}")
        payload = json.loads(payload_path.read_text(encoding="utf-8"))
    else:
        payload = default_demo_payload()

    result = predict_case(
        payload,
        pipeline_path=args.pipeline,
        alert_threshold=args.alert_threshold,
        high_conf_threshold=args.high_conf_threshold,
    )

    print("=" * 100)
    print("STEMI MODEL PREDICTION")
    print(json.dumps(result, indent=2))
    print("=" * 100)

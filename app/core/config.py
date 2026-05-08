from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]


def resolve_path(value: str | None, default: str) -> Path:
    """
    Convert environment path into absolute project path.
    If path is already absolute, keep it.
    If path is relative, resolve it from project root.
    """
    raw = value or default
    p = Path(raw)

    if p.is_absolute():
        return p

    return BASE_DIR / p


APP_ENV = os.getenv("APP_ENV", "local")


# -------------------------
# Demo ECG sample files
# -------------------------
ECG_DEMO_X_PATH = resolve_path(
    os.getenv("ECG_DEMO_X_PATH"),
    "./data/sample/demo_X.npy"
)

ECG_DEMO_LABELS_PATH = resolve_path(
    os.getenv("ECG_DEMO_LABELS_PATH"),
    "./data/sample/demo_labels.csv"
)

SAMPLE_ECG_CSV_PATH = resolve_path(
    os.getenv("SAMPLE_ECG_CSV_PATH"),
    "./data/sample/sample_ecg.csv"
)

SAMPLE_ECG_XML_PATH = resolve_path(
    os.getenv("SAMPLE_ECG_XML_PATH"),
    "./data/sample/ecg_template.xml"
)


# -------------------------
# ECG CNN model artifacts
# -------------------------
ECG_CNN_MODEL_PATH = resolve_path(
    os.getenv("ECG_CNN_MODEL_PATH"),
    "./artifacts/ecg_cnn/ecg_multilabel_cnn.pt"
)

ECG_LABEL_MAPPING_PATH = resolve_path(
    os.getenv("ECG_LABEL_MAPPING_PATH"),
    "./artifacts/ecg_cnn/label_mapping.json"
)

ECG_THRESHOLDS_PATH = resolve_path(
    os.getenv("ECG_THRESHOLDS_PATH"),
    "./artifacts/ecg_cnn/thresholds.json"
)

ECG_CNN_METRICS_PATH = resolve_path(
    os.getenv("ECG_CNN_METRICS_PATH"),
    "./artifacts/ecg_cnn/metrics.json"
)


# -------------------------
# Tabular STEMI model artifacts
# -------------------------
TABULAR_MODEL_PATH = resolve_path(
    os.getenv("TABULAR_MODEL_PATH"),
    "./artifacts/tabular/stemi_tabular_model.joblib"
)

TABULAR_FEATURE_SCHEMA_PATH = resolve_path(
    os.getenv("TABULAR_FEATURE_SCHEMA_PATH"),
    "./artifacts/tabular/feature_schema.json"
)

TABULAR_METRICS_PATH = resolve_path(
    os.getenv("TABULAR_METRICS_PATH"),
    "./artifacts/tabular/metrics.json"
)

TABULAR_THRESHOLD_PATH = resolve_path(
    os.getenv("TABULAR_THRESHOLD_PATH"),
    "./artifacts/tabular/threshold.json"
)


# -------------------------
# Runtime folders
# -------------------------
UPLOAD_DIR = resolve_path(
    os.getenv("UPLOAD_DIR"),
    "./uploads"
)

SQLITE_DB_PATH = resolve_path(
    os.getenv("SQLITE_DB_PATH"),
    "./storage/sqlite/stemi_cases.db"
)


# -------------------------
# Optional external services
# -------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")


# -------------------------
# Create runtime folders
# -------------------------
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

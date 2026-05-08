# STEMI SmartGrid — ECG Analysis & Case Management Platform

A real-time STEMI (ST-Elevation Myocardial Infarction) detection and clinical decision-support platform built for a hub-and-spoke cardiac care network. It combines a rule-based ECG engine, a CNN multi-label classifier, and a tabular ML model to triage patients and route cases through a cardiologist review workflow.

---

## Features

- **ECG Rule Engine** — Detects ST-elevation across contiguous leads using clinical thresholds (age/gender-adjusted), reciprocal changes, and STEMI criteria
- **CNN ECG Classifier** — PyTorch multi-label CNN trained on PTB-XL for 12-lead ECG pattern recognition
- **Tabular STEMI Model** — CatBoost/scikit-learn model on vitals + clinical features for STEMI probability scoring
- **LLM Explainability** — Groq-powered natural language explanation of each decision (llama-3.3-70b)
- **Case Journey Tracking** — SQLite-backed case store tracking each patient from spoke intake through hub review to final action
- **Multi-screen Web UI** — Dark-themed dashboard with five role-based views (no frontend framework needed)

---

## UI Screens

| Route | Role | Purpose |
|---|---|---|
| `/ui/spoke` | Spoke nurse/doctor | Submit patient vitals + ECG for triage |
| `/ui/hub` | Hub cardiologist | Review pending cases, approve/reject thrombolysis |
| `/ui/dashboard` | Admin | Real-time case feed across the network |
| `/ui/hospital` | Hospital coordinator | Bed and cath-lab preparedness status |
| `/ui/upload` | ECG technician | Upload raw ECG files (CSV or XML) |

---

## Architecture

```
main.py  (FastAPI entry point)
└── app/runtime/
    ├── stemi_unified_single_server.py   # Route assembly
    ├── stemi_ecg_multilabel_integrated_api.py  # Core API + SQLite
    ├── stemi_rule_engine.py             # ST-elevation rule logic
    ├── stemi_model_predictor.py         # CNN + tabular inference
    ├── stemi_llm_explainability.py      # Groq LLM narrative
    ├── stemi_case_journey_api.py        # Case lifecycle endpoints
    ├── stemi_hub_review_api.py          # Hub review submission
    ├── ecg_xml_csv_parser.py            # ECG file ingestion
    └── ...UI modules...
artifacts/
    ├── ecg_cnn/     # CNN model config (weights excluded from git)
    └── tabular/     # Tabular model config (weights excluded from git)
data/sample/         # Demo ECG samples
```

---

## Quickstart

### 1. Clone and install

```bash
git clone <your-repo-url>
cd hack
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and fill in your GROQ_API_KEY
```

### 3. Add model weights

The trained model binaries are excluded from git (large files). Place them at:

```
artifacts/ecg_cnn/ecg_multilabel_cnn.pt
artifacts/tabular/stemi_tabular_model.joblib
```

### 4. Run the server

```bash
uvicorn main:app --reload --port 8000
```

Open [http://localhost:8000/ui/spoke](http://localhost:8000/ui/spoke) to start.

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `APP_ENV` | Environment (`local` / `prod`) | `local` |
| `ECG_CNN_MODEL_PATH` | Path to `.pt` CNN weights | `./artifacts/ecg_cnn/ecg_multilabel_cnn.pt` |
| `ECG_LABEL_MAPPING_PATH` | Label index JSON | `./artifacts/ecg_cnn/label_mapping.json` |
| `ECG_THRESHOLDS_PATH` | Per-label thresholds JSON | `./artifacts/ecg_cnn/thresholds.json` |
| `TABULAR_MODEL_PATH` | Path to `.joblib` tabular model | `./artifacts/tabular/stemi_tabular_model.joblib` |
| `TABULAR_FEATURE_SCHEMA_PATH` | Feature schema JSON | `./artifacts/tabular/feature_schema.json` |
| `TABULAR_THRESHOLD_PATH` | Decision threshold JSON | `./artifacts/tabular/threshold.json` |
| `UPLOAD_DIR` | ECG file upload directory | `./uploads` |
| `SQLITE_DB_PATH` | Case database path | `./storage/sqlite/stemi_cases.db` |
| `GROQ_API_KEY` | Groq API key for LLM explainability | *(required)* |
| `GROQ_EXPLAIN_MODEL` | Groq model ID | `llama-3.3-70b-versatile` |

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health/unified` | Health check |
| `POST` | `/evaluate` | Run STEMI evaluation on patient data + ECG |
| `GET` | `/cases/latest` | Recent cases feed |
| `GET` | `/hub-pending-cases` | Cases awaiting hub cardiologist review |
| `POST` | `/hub-review-submit-final` | Submit hub review decision |
| `POST` | `/upload-ecg` | Upload ECG file (CSV or XML) |
| `GET` | `/ui/*` | Web UI screens |

---

## Tech Stack

- **Backend** — FastAPI, Uvicorn
- **ML** — PyTorch (CNN), scikit-learn / CatBoost (tabular), NumPy, Pandas
- **ECG data** — WFDB (PTB-XL format), custom XML/CSV parser
- **LLM** — Groq SDK (llama-3.3-70b)
- **Storage** — SQLite
- **UI** — Server-rendered HTML (no JS framework)

---

## Data

The PTB-XL ECG dataset is used for CNN training and is **not included** in this repository. Download it from [PhysioNet](https://physionet.org/content/ptb-xl/1.0.3/) and place it under `ptbxl_subset/` if re-training is needed.

---

## License

For hackathon / research use. Not intended for clinical deployment without regulatory review.

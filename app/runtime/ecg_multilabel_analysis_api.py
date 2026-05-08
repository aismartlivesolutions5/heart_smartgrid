
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional

import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app.core.config import ECG_CNN_MODEL_PATH, ECG_DEMO_X_PATH

try:
    import torch
    import torch.nn as nn
except Exception as e:
    raise SystemExit(
        "PyTorch is required for this file.\n"
        "Install it first:\n"
        "  pip install torch\n"
        f"Original import error: {e}"
    )


DEFAULT_LABEL_COLUMNS = [
    "mi",
    "arrhythmia",
    "heart_failure_pattern_proxy",
    "critical_rhythm_proxy",
    "normal",
]


class SmallECGMultiLabelCNN(nn.Module):
    def __init__(self, in_channels: int = 12, num_labels: int = 5) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv1d(in_channels, 32, kernel_size=7, padding=3),
            nn.BatchNorm1d(32),
            nn.ReLU(),
            nn.MaxPool1d(2),

            nn.Conv1d(32, 64, kernel_size=5, padding=2),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.MaxPool1d(2),

            nn.Conv1d(64, 128, kernel_size=5, padding=2),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.MaxPool1d(2),

            nn.Conv1d(128, 128, kernel_size=3, padding=1),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.AdaptiveAvgPool1d(1),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(0.25),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(0.20),
            nn.Linear(64, num_labels),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.features(x)
        return self.classifier(x)


def format_condition_name(label: str) -> str:
    mapping = {
        "mi": "myocardial infarction",
        "arrhythmia": "arrhythmia",
        "heart_failure_pattern_proxy": "heart-failure-related ECG pattern",
        "critical_rhythm_proxy": "critical rhythm abnormality",
        "normal": "normal ECG pattern",
    }
    return mapping.get(label, label.replace("_", " "))


def choose_top_condition(probabilities: dict[str, float]) -> str:
    return max(probabilities.items(), key=lambda kv: kv[1])[0]


def build_severity_band(probabilities: dict[str, float], thresholds: dict[str, float]) -> str:
    crit = probabilities.get("critical_rhythm_proxy", 0.0)
    mi = probabilities.get("mi", 0.0)
    arr = probabilities.get("arrhythmia", 0.0)
    hf = probabilities.get("heart_failure_pattern_proxy", 0.0)
    norm = probabilities.get("normal", 0.0)

    crit_thr = thresholds.get("critical_rhythm_proxy", 0.5)
    mi_thr = thresholds.get("mi", 0.5)
    arr_thr = thresholds.get("arrhythmia", 0.5)
    hf_thr = thresholds.get("heart_failure_pattern_proxy", 0.5)
    norm_thr = thresholds.get("normal", 0.5)

    if crit >= max(0.85, crit_thr):
        return "critical_emergency"
    if mi >= max(0.75, mi_thr):
        return "high_mi_risk"
    if arr >= max(0.65, arr_thr):
        return "significant_rhythm_abnormality"
    if hf >= max(0.65, hf_thr):
        return "structural_pattern_abnormality"
    if norm >= max(0.65, norm_thr):
        return "likely_normal_pattern"
    return "mixed_or_uncertain_pattern"


def build_readable_summary(
    probabilities: dict[str, float],
    thresholds: dict[str, float],
    severity_band: str,
) -> str:
    positive_labels = []
    for label, prob in probabilities.items():
        thr = thresholds.get(label, 0.5)
        if prob >= thr:
            positive_labels.append((label, prob))

    positive_labels = sorted(positive_labels, key=lambda x: x[1], reverse=True)

    if severity_band == "critical_emergency":
        return "ECG model suggests a critical rhythm abnormality. Immediate emergency cardiology response is advised."
    if severity_band == "high_mi_risk":
        return "ECG model suggests high myocardial infarction likelihood. Urgent cardiology review is advised."
    if severity_band == "significant_rhythm_abnormality":
        return "ECG model suggests a significant rhythm abnormality. Cardiac rhythm review and monitoring are advised."
    if severity_band == "structural_pattern_abnormality":
        return "ECG model suggests a heart-failure-related or structural ECG abnormality pattern. Clinical cardiology review is advised."
    if severity_band == "likely_normal_pattern":
        return "ECG model suggests a likely normal ECG pattern, though clinical correlation is still required."

    if positive_labels:
        labels_text = ", ".join(format_condition_name(label) for label, _ in positive_labels[:3])
        return f"ECG model shows a mixed or uncertain pattern with leading signals for: {labels_text}."
    return "ECG model is uncertain. The pattern does not cross the learned decision thresholds clearly."


def load_model_checkpoint(model_path: str | Path) -> tuple[nn.Module, list[str], list[float], int, str]:
    model_fp = Path(model_path)
    if not model_fp.exists():
        raise FileNotFoundError(f"Model checkpoint not found: {model_fp}")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    checkpoint = torch.load(model_fp, map_location=device)

    label_columns = checkpoint.get("label_columns", DEFAULT_LABEL_COLUMNS)
    thresholds = checkpoint.get("thresholds", [0.5 for _ in label_columns])
    in_channels = int(checkpoint.get("in_channels", 12))
    input_length = int(checkpoint.get("input_length", 1000))

    model = SmallECGMultiLabelCNN(in_channels=in_channels, num_labels=len(label_columns))
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    model.to(device)

    return model, label_columns, thresholds, input_length, device


def load_input_tensor(
    *,
    x_path: Optional[str] = None,
    index: Optional[int] = None,
    tensor_path: Optional[str] = None,
    expected_length: int = 1000,
) -> tuple[np.ndarray, dict[str, Any]]:
    if tensor_path:
        arr = np.load(tensor_path).astype(np.float32)
        if arr.ndim != 2:
            raise ValueError(f"Expected tensor_path array shape [12, T], got {arr.shape}")
        source = {"mode": "tensor_path", "path": str(tensor_path)}
    elif x_path is not None:
        if index is None:
            raise ValueError("When using x_path, index is required.")
        X = np.load(x_path).astype(np.float32)
        if X.ndim != 3:
            raise ValueError(f"Expected X.npy shape [N, 12, T], got {X.shape}")
        if not (0 <= index < len(X)):
            raise IndexError(f"Index {index} is out of range for X with length {len(X)}")
        arr = X[index]
        source = {"mode": "x_path", "path": str(x_path), "index": int(index)}
    else:
        raise ValueError("Provide either tensor_path or x_path + index.")

    if arr.shape[0] != 12:
        raise ValueError(f"Expected 12 ECG leads, got shape {arr.shape}")
    if arr.shape[1] != expected_length:
        raise ValueError(
            f"Expected input length {expected_length}, got {arr.shape[1]}. "
            "Use the same preprocessing target length as training."
        )
    return arr, source


@torch.no_grad()
def run_prediction(
    *,
    model_path: str,
    x_path: Optional[str] = None,
    index: Optional[int] = None,
    tensor_path: Optional[str] = None,
) -> dict[str, Any]:
    model, label_columns, threshold_list, input_length, device = load_model_checkpoint(model_path)
    arr, source = load_input_tensor(
        x_path=x_path,
        index=index,
        tensor_path=tensor_path,
        expected_length=input_length,
    )

    x_tensor = torch.tensor(arr[None, ...], dtype=torch.float32, device=device)
    logits = model(x_tensor)
    probs = torch.sigmoid(logits).detach().cpu().numpy()[0]

    probabilities = {label_columns[i]: float(probs[i]) for i in range(len(label_columns))}
    thresholds = {label_columns[i]: float(threshold_list[i]) for i in range(len(label_columns))}
    predicted_positive = {label: int(probabilities[label] >= thresholds[label]) for label in label_columns}

    top_condition = choose_top_condition(probabilities)
    severity_band = build_severity_band(probabilities, thresholds)
    readable_summary = build_readable_summary(probabilities, thresholds, severity_band)

    return {
        "probabilities": probabilities,
        "thresholds": thresholds,
        "predicted_positive_labels": predicted_positive,
        "top_condition": top_condition,
        "top_condition_readable": format_condition_name(top_condition),
        "severity_band": severity_band,
        "readable_summary": readable_summary,
        "device": device,
        "input_shape": list(arr.shape),
        "model_class": "SmallECGMultiLabelCNN",
        "input_length": int(input_length),
        "label_columns": label_columns,
        "source": source,
    }


class PredictFromXRequest(BaseModel):
    model_path: str = Field(..., description="Path to trained multi-label ECG model")
    x_path: str = Field(..., description="Path to X.npy shaped [N, 12, T]")
    index: int = Field(..., ge=0, description="Record index inside X.npy")


class PredictFromTensorRequest(BaseModel):
    model_path: str = Field(..., description="Path to trained multi-label ECG model")
    tensor_path: str = Field(..., description="Path to a single tensor .npy shaped [12, T]")


app = FastAPI(
    title="ECG Multi-label Analysis API",
    version="1.0.0",
    description="Multi-condition ECG analysis API for MI, arrhythmia, heart-failure-pattern proxy, critical-rhythm proxy, and normal pattern detection.",
)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "ecg-multilabel-analysis-api",
    }


@app.post("/ecg/predict-from-x")
def predict_from_x(req: PredictFromXRequest) -> dict[str, Any]:
    try:
        return run_prediction(model_path=req.model_path, x_path=req.x_path, index=req.index)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/ecg/predict-from-tensor")
def predict_from_tensor(req: PredictFromTensorRequest) -> dict[str, Any]:
    try:
        return run_prediction(model_path=req.model_path, tensor_path=req.tensor_path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


def _http_get_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _run_real_http_self_test() -> None:
    import uvicorn

    host = "127.0.0.1"
    port = 8060
    base = f"http://{host}:{port}"

    default_model = ECG_CNN_MODEL_PATH
    default_x = ECG_DEMO_X_PATH

    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config=config)

    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    time.sleep(2.0)

    print("=" * 100)
    print("REAL ECG MULTILABEL ANALYSIS API SELF-TEST START")
    print(f"API URL     : {base}")
    print(f"MODEL PATH  : {default_model}")
    print(f"X PATH      : {default_x}")
    print("-" * 100)

    try:
        print("GET /health")
        print(json.dumps(_http_get_json(f"{base}/health"), indent=2))
    except Exception as e:
        print(f"Health check failed: {e}")

    if default_model.exists() and default_x.exists():
        payload = {
            "model_path": str(default_model),
            "x_path": str(default_x),
            "index": 0,
        }
        try:
            print("-" * 100)
            print("POST /ecg/predict-from-x")
            print(json.dumps(_http_post_json(f"{base}/ecg/predict-from-x", payload), indent=2))
        except urllib.error.HTTPError as e:
            print(f"Prediction HTTP error: {e.code} {e.reason}")
            print(e.read().decode("utf-8"))
        except Exception as e:
            print(f"Prediction failed: {e}")
    else:
        print("-" * 100)
        print("Prediction self-test skipped because default model/X files were not found.")

    print("=" * 100)
    print("REAL ECG MULTILABEL ANALYSIS API SELF-TEST END")
    print("=" * 100)

    server.should_exit = True
    thread.join(timeout=5)


if __name__ == "__main__":
    _run_real_http_self_test()

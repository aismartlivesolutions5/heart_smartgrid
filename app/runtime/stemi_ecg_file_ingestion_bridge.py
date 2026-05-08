
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.runtime.stemi_ecg_multilabel_integrated_api import (
    app,
    EvaluateRequest,
    evaluate,
    get_ecg_multilabel_model_path,
)
from app.runtime.ecg_multilabel_analysis_api import run_prediction
from app.runtime.ecg_xml_csv_parser import ECGXMLCSVParser, CANONICAL_12_LEADS


def _resample_to_length(samples: list[float], target_len: int) -> np.ndarray:
    arr = np.asarray(samples, dtype=np.float32)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("Lead samples are empty or malformed.")
    if arr.size == target_len:
        return arr.astype(np.float32)

    x_old = np.linspace(0.0, 1.0, num=arr.size, endpoint=True, dtype=np.float32)
    x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=True, dtype=np.float32)
    out = np.interp(x_new, x_old, arr).astype(np.float32)
    return out


def _normalize_lead(arr: np.ndarray) -> np.ndarray:
    mean = float(arr.mean())
    std = float(arr.std())
    if std < 1e-6:
        std = 1.0
    return ((arr - mean) / std).astype(np.float32)


def _record_to_tensor(
    *,
    record,
    target_len: int = 1000,
    allow_missing_leads: bool = False,
) -> np.ndarray:
    tensor_rows: list[np.ndarray] = []
    missing: list[str] = []

    for lead_name in CANONICAL_12_LEADS:
        signal = record.leads.get(lead_name)
        if signal is None or not signal.samples:
            if allow_missing_leads:
                tensor_rows.append(np.zeros(target_len, dtype=np.float32))
                missing.append(lead_name)
                continue
            raise ValueError(
                f"Missing required lead: {lead_name}. "
                "Provide all 12 standard leads or set allow_missing_leads=true."
            )

        row = _resample_to_length(signal.samples, target_len)
        row = _normalize_lead(row)
        tensor_rows.append(row)

    tensor = np.stack(tensor_rows, axis=0).astype(np.float32)
    return tensor


def _make_temp_tensor_npy(tensor: np.ndarray) -> Path:
    tmp_dir = Path(tempfile.mkdtemp(prefix="ecg_file_ingest_"))
    out_path = tmp_dir / "single_ecg_tensor.npy"
    np.save(out_path, tensor)
    return out_path


def _parse_and_prepare(
    *,
    file_path: str,
    target_sample_rate_hz: float | None,
    target_len: int,
    allow_missing_leads: bool,
) -> tuple[Any, np.ndarray, dict[str, Any]]:
    parser = ECGXMLCSVParser()
    record = parser.parse(
        file_path,
        target_sample_rate_hz=target_sample_rate_hz,
    )
    tensor = _record_to_tensor(
        record=record,
        target_len=target_len,
        allow_missing_leads=allow_missing_leads,
    )
    summary = record.to_summary()
    preprocess_meta = {
        "target_len": int(target_len),
        "tensor_shape": list(tensor.shape),
        "allow_missing_leads": bool(allow_missing_leads),
        "missing_leads_filled_with_zeros": [
            lead for lead in CANONICAL_12_LEADS
            if lead not in record.leads
        ] if allow_missing_leads else [],
    }
    return record, tensor, {"record_summary": summary, "preprocess_meta": preprocess_meta}


class ECGFilePredictRequest(BaseModel):
    file_path: str = Field(..., description="Path to ECG CSV or XML file")
    model_path: str | None = Field(default=None, description="Optional model checkpoint path")
    target_sample_rate_hz: float | None = Field(default=500.0, description="Optional parser resample rate before tensor conversion")
    target_len: int = Field(default=1000, ge=100, le=10000, description="Final per-lead sample length expected by the model")
    allow_missing_leads: bool = Field(default=False, description="If true, missing leads are filled with zeros")
    keep_temp_tensor: bool = Field(default=False, description="If true, keep the intermediate tensor .npy path in the response")


class ECGFileEvaluateRequest(BaseModel):
    case_id: str = Field(..., min_length=1)
    file_path: str = Field(..., description="Path to ECG CSV or XML file")
    ecg_model_path: str | None = Field(default=None)
    target_sample_rate_hz: float | None = Field(default=500.0)
    target_len: int = Field(default=1000, ge=100, le=10000)
    allow_missing_leads: bool = Field(default=False)
    keep_temp_tensor: bool = Field(default=False)

    fuse_ecg_with_workflow: bool = True

    symptom_onset_time: str | None = None
    ecg_time: str | None = None
    incident_time: str | None = None

    stable: bool | None = None
    pulse_bpm: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    spo2: int | None = None

    age: int | None = None
    gender: str | None = None
    chest_pain: str | None = None
    chest_pain_type: str | None = None
    dyspnea_class: str | None = None
    syncope: str | None = None
    finding_in_ecg: str | None = None
    other_findings: str | None = None

    ongoing_ischemia: bool = False
    hemodynamic_instability: bool = False
    primary_pci_available_within_target: bool = False

    absolute_contraindications: list[str] = Field(default_factory=list)
    relative_contraindications: list[str] = Field(default_factory=list)
    missing_critical_data: list[str] = Field(default_factory=list)


@app.get("/ecg/file-ingestion/health")
def ecg_file_ingestion_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "stemi-ecg-file-ingestion-bridge",
        "default_model_path": str(get_ecg_multilabel_model_path()),
        "supported_formats": ["csv", "xml"],
        "canonical_12_leads": CANONICAL_12_LEADS,
    }


@app.post("/ecg/parse-file")
def parse_file(req: ECGFilePredictRequest) -> dict[str, Any]:
    try:
        record, tensor, extra = _parse_and_prepare(
            file_path=req.file_path,
            target_sample_rate_hz=req.target_sample_rate_hz,
            target_len=req.target_len,
            allow_missing_leads=req.allow_missing_leads,
        )
        return {
            "status": "ok",
            "file_path": req.file_path,
            "format": Path(req.file_path).suffix.lower().lstrip("."),
            **extra,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/ecg/predict-from-csv")
def predict_from_csv(req: ECGFilePredictRequest) -> dict[str, Any]:
    if Path(req.file_path).suffix.lower() != ".csv":
        raise HTTPException(status_code=400, detail="Use /ecg/predict-from-csv only for .csv files.")
    return _predict_from_file(req)


@app.post("/ecg/predict-from-xml")
def predict_from_xml(req: ECGFilePredictRequest) -> dict[str, Any]:
    if Path(req.file_path).suffix.lower() != ".xml":
        raise HTTPException(status_code=400, detail="Use /ecg/predict-from-xml only for .xml files.")
    return _predict_from_file(req)


def _predict_from_file(req: ECGFilePredictRequest) -> dict[str, Any]:
    try:
        _record, tensor, extra = _parse_and_prepare(
            file_path=req.file_path,
            target_sample_rate_hz=req.target_sample_rate_hz,
            target_len=req.target_len,
            allow_missing_leads=req.allow_missing_leads,
        )
        temp_tensor_path = _make_temp_tensor_npy(tensor)
        model_path = req.model_path or str(get_ecg_multilabel_model_path())
        prediction = run_prediction(
            model_path=model_path,
            tensor_path=str(temp_tensor_path),
        )
        prediction["ingestion"] = {
            "file_path": req.file_path,
            "format": Path(req.file_path).suffix.lower().lstrip("."),
            **extra,
        }
        if req.keep_temp_tensor:
            prediction["ingestion"]["temp_tensor_npy"] = str(temp_tensor_path)
        return prediction
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/evaluate-from-csv")
def evaluate_from_csv(req: ECGFileEvaluateRequest) -> dict[str, Any]:
    if Path(req.file_path).suffix.lower() != ".csv":
        raise HTTPException(status_code=400, detail="Use /evaluate-from-csv only for .csv files.")
    return _evaluate_from_file(req)


@app.post("/evaluate-from-xml")
def evaluate_from_xml(req: ECGFileEvaluateRequest) -> dict[str, Any]:
    if Path(req.file_path).suffix.lower() != ".xml":
        raise HTTPException(status_code=400, detail="Use /evaluate-from-xml only for .xml files.")
    return _evaluate_from_file(req)


def _evaluate_from_file(req: ECGFileEvaluateRequest) -> dict[str, Any]:
    try:
        _record, tensor, extra = _parse_and_prepare(
            file_path=req.file_path,
            target_sample_rate_hz=req.target_sample_rate_hz,
            target_len=req.target_len,
            allow_missing_leads=req.allow_missing_leads,
        )
        temp_tensor_path = _make_temp_tensor_npy(tensor)

        eval_req = EvaluateRequest(
            case_id=req.case_id,
            use_ecg_multilabel_model=True,
            ecg_model_path=req.ecg_model_path,
            ecg_tensor_npy=str(temp_tensor_path),
            fuse_ecg_with_workflow=req.fuse_ecg_with_workflow,
            symptom_onset_time=req.symptom_onset_time,
            ecg_time=req.ecg_time,
            incident_time=req.incident_time,
            stable=req.stable,
            pulse_bpm=req.pulse_bpm,
            systolic_bp=req.systolic_bp,
            diastolic_bp=req.diastolic_bp,
            spo2=req.spo2,
            age=req.age,
            gender=req.gender,
            chest_pain=req.chest_pain,
            chest_pain_type=req.chest_pain_type,
            dyspnea_class=req.dyspnea_class,
            syncope=req.syncope,
            finding_in_ecg=req.finding_in_ecg,
            other_findings=req.other_findings,
            ongoing_ischemia=req.ongoing_ischemia,
            hemodynamic_instability=req.hemodynamic_instability,
            primary_pci_available_within_target=req.primary_pci_available_within_target,
            absolute_contraindications=req.absolute_contraindications,
            relative_contraindications=req.relative_contraindications,
            missing_critical_data=req.missing_critical_data,
        )

        result = evaluate(eval_req)
        result["ingestion"] = {
            "file_path": req.file_path,
            "format": Path(req.file_path).suffix.lower().lstrip("."),
            **extra,
        }
        if req.keep_temp_tensor:
            result["ingestion"]["temp_tensor_npy"] = str(temp_tensor_path)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    print("=" * 100)
    print("STEMI ECG FILE INGESTION BRIDGE")
    print("Routes added:")
    print("  POST /ecg/parse-file")
    print("  POST /ecg/predict-from-csv")
    print("  POST /ecg/predict-from-xml")
    print("  POST /evaluate-from-csv")
    print("  POST /evaluate-from-xml")
    print("Default ECG model:", get_ecg_multilabel_model_path())
    print("=" * 100)
    uvicorn.run(app, host="127.0.0.1", port=8085)

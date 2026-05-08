
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Literal

import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.runtime.stemi_ecg_multilabel_integrated_api import (
    EvaluateRequest,
    _patch_case_payload,
    evaluate,
    get_ecg_multilabel_model_path,
    app,
)
from app.runtime.ecg_multilabel_analysis_api import run_prediction
from app.runtime.stemi_rule_engine import (
    LeadUnit,
    _load_tensor_from_file,
    _load_tensor_from_x_path,
    analyze_st_elevation_tensor,
    make_stemi_explainability_text,
)


DecisionMode = Literal["rule_primary"]


def _rule_probability(rule_result: dict[str, Any]) -> float:
    """
    Converts rule output into a workflow probability.

    This is NOT a clinical probability. It is a workflow urgency score for routing.
    Clinical treatment still requires doctor/cardiologist approval.
    """
    if rule_result.get("risk_level") == "UNDETERMINED":
        return 0.50

    if rule_result.get("rule_positive"):
        max_st = float(rule_result.get("max_st_elevation_mm") or 0.0)
        positive_regions = len(rule_result.get("positive_regions") or [])
        base = 0.88
        if positive_regions >= 2:
            base += 0.04
        if max_st >= 2.0:
            base += 0.03
        return min(0.97, base)

    return 0.20


def _decision_source(rule_result: dict[str, Any], cnn_output: dict[str, Any] | None) -> str:
    if rule_result.get("rule_positive") and cnn_output:
        probs = cnn_output.get("probabilities") or {}
        preds = cnn_output.get("predicted_positive_labels") or {}
        if preds.get("mi") or float(probs.get("mi", 0.0)) >= 0.75:
            return "st_elevation_rule_primary_with_cnn_mi_support"
        return "st_elevation_rule_primary_with_cnn_support"
    if rule_result.get("rule_positive"):
        return "st_elevation_rule_primary"
    if cnn_output:
        return "st_elevation_rule_negative_cnn_support_only"
    return "st_elevation_rule_negative"


def _supporting_cnn_from_x(
    *,
    x_path: str,
    index: int,
    model_path: str | None = None,
) -> dict[str, Any] | None:
    try:
        return run_prediction(
            model_path=model_path or str(get_ecg_multilabel_model_path()),
            x_path=x_path,
            index=index,
        )
    except Exception as e:
        return {
            "status": "failed",
            "error": str(e),
            "note": "CNN output is supporting-only and did not affect the ST-elevation-rule-driven workflow.",
        }


def _supporting_cnn_from_tensor(
    *,
    tensor: np.ndarray,
    model_path: str | None = None,
) -> dict[str, Any] | None:
    try:
        tmp_dir = Path(tempfile.mkdtemp(prefix="stemi_rule_primary_cnn_"))
        tensor_path = tmp_dir / "rule_primary_tensor.npy"
        np.save(tensor_path, tensor.astype(np.float32))
        out = run_prediction(
            model_path=model_path or str(get_ecg_multilabel_model_path()),
            tensor_path=str(tensor_path),
        )
        out["supporting_tensor_path"] = str(tensor_path)
        return out
    except Exception as e:
        return {
            "status": "failed",
            "error": str(e),
            "note": "CNN output is supporting-only and did not affect the ST-elevation-rule-driven workflow.",
        }


class STEMIRulePrimaryBase(BaseModel):
    case_id: str = Field(..., min_length=1)

    sampling_rate_hz: float = Field(default=100.0, gt=0)
    age: int | None = None
    gender: str | None = None
    unit: LeadUnit = "normalized"

    include_cnn_support: bool = Field(default=False)
    ecg_model_path: str | None = None

    symptom_onset_time: str | None = None
    ecg_time: str | None = None
    incident_time: str | None = None

    stable: bool | None = None
    pulse_bpm: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    spo2: int | None = None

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


class STEMIRulePrimaryXRequest(STEMIRulePrimaryBase):
    x_path: str
    index: int = Field(default=0, ge=0)


class STEMIRulePrimaryFileRequest(STEMIRulePrimaryBase):
    file_path: str
    target_sample_rate_hz: float | None = Field(default=None)


def _build_evaluate_request(
    *,
    req: STEMIRulePrimaryBase,
    rule_result: dict[str, Any],
    probability: float,
) -> EvaluateRequest:
    return EvaluateRequest(
        case_id=req.case_id,
        probable_stemi=bool(rule_result.get("rule_positive")),
        stemi_probability=probability,
        use_model_prediction=False,
        use_ecg_multilabel_model=False,
        fuse_ecg_with_workflow=False,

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


def _patch_rule_primary_case(
    *,
    case_id: str,
    rule_result: dict[str, Any],
    cnn_output: dict[str, Any] | None,
    probability: float,
) -> None:
    decision_source = _decision_source(rule_result, cnn_output)
    explanation = make_stemi_explainability_text(rule_result, cnn_output)

    patch = {
        "decision_source": decision_source,
        "primary_detection_layer": "st_elevation_rule_engine",
        "stemi_rule_engine_result": rule_result,
        "stemi_rule_engine_probability": probability,
        "stemi_rule_engine_workflow_probable": bool(rule_result.get("rule_positive")),
        "llm_ready_explainability": explanation,
        "effective_probable_stemi": bool(rule_result.get("rule_positive")),
        "effective_stemi_probability": probability,
        "cnn_pattern_support_enabled": bool(cnn_output),
    }

    if cnn_output is not None:
        patch["ecg_multilabel_prediction"] = cnn_output
        patch["cnn_pattern_support_note"] = (
            "CNN ECG model output is retained as supporting evidence only. "
            "Primary workflow decision is driven by ST-elevation rule engine."
        )

    _patch_case_payload(case_id, patch)


def _run_rule_primary_workflow(
    *,
    req: STEMIRulePrimaryBase,
    tensor: np.ndarray,
    source: dict[str, Any],
    cnn_output: dict[str, Any] | None,
) -> dict[str, Any]:
    rule_result = analyze_st_elevation_tensor(
        tensor,
        sampling_rate_hz=req.sampling_rate_hz,
        age=req.age,
        gender=req.gender,
        unit=req.unit,
        source=source,
    )

    probability = _rule_probability(rule_result)
    eval_req = _build_evaluate_request(
        req=req,
        rule_result=rule_result,
        probability=probability,
    )

    workflow_result = evaluate(eval_req)

    _patch_rule_primary_case(
        case_id=req.case_id,
        rule_result=rule_result,
        cnn_output=cnn_output,
        probability=probability,
    )

    workflow_result["decision_source"] = _decision_source(rule_result, cnn_output)
    workflow_result["primary_detection_layer"] = "st_elevation_rule_engine"
    workflow_result["stemi_rule_engine_result"] = rule_result
    workflow_result["stemi_rule_engine_probability"] = probability
    workflow_result["cnn_pattern_support"] = cnn_output
    workflow_result["llm_ready_explainability"] = make_stemi_explainability_text(rule_result, cnn_output)
    workflow_result["important_note"] = (
        "ST-elevation rule engine drives this workflow. Existing CNN ECG pattern detection is optional/supporting only."
    )
    return workflow_result


@app.get("/stemi/rule-primary/health")
def stemi_rule_primary_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "stemi-rule-primary-workflow",
        "primary_detection_layer": "st_elevation_rule_engine",
        "cnn_model_role": "optional_supporting_pattern_detector",
        "routes": [
            "/evaluate-stemi-rule-from-x",
            "/evaluate-stemi-rule-from-file",
        ],
    }


@app.post("/evaluate-stemi-rule-from-x")
def evaluate_stemi_rule_from_x(req: STEMIRulePrimaryXRequest) -> dict[str, Any]:
    try:
        tensor = _load_tensor_from_x_path(req.x_path, req.index)
        cnn_output = None
        if req.include_cnn_support:
            cnn_output = _supporting_cnn_from_x(
                x_path=req.x_path,
                index=req.index,
                model_path=req.ecg_model_path,
            )

        return _run_rule_primary_workflow(
            req=req,
            tensor=tensor,
            source={"mode": "x_path", "path": req.x_path, "index": req.index},
            cnn_output=cnn_output,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.post("/evaluate-stemi-rule-from-file")
def evaluate_stemi_rule_from_file(req: STEMIRulePrimaryFileRequest) -> dict[str, Any]:
    try:
        tensor, record_summary = _load_tensor_from_file(req.file_path, req.target_sample_rate_hz)
        cnn_output = None
        if req.include_cnn_support:
            cnn_output = _supporting_cnn_from_tensor(
                tensor=tensor,
                model_path=req.ecg_model_path,
            )

        return _run_rule_primary_workflow(
            req=req,
            tensor=tensor,
            source={"mode": "file", "record_summary": record_summary},
            cnn_output=cnn_output,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


if __name__ == "__main__":
    import uvicorn

    print("=" * 100)
    print("STEMI RULE-PRIMARY WORKFLOW")
    print("Primary detection layer: ST-elevation rule engine")
    print("CNN ECG model role: optional supporting pattern detector")
    print("Routes:")
    print("  GET  /stemi/rule-primary/health")
    print("  POST /evaluate-stemi-rule-from-x")
    print("  POST /evaluate-stemi-rule-from-file")
    print("=" * 100)
    uvicorn.run(app, host="127.0.0.1", port=8070)

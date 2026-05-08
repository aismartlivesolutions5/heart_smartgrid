
from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.runtime.stemi_case_store_standalone import STEMICaseStore, CaseInput  # noqa: E402
from app.runtime.stemi_model_predictor import predict_case, TextColumnExtractor  # noqa: E402
from app.runtime.stemi_hub_review_api import HubReviewStore  # noqa: E402
from app.runtime.stemi_final_action_api import FinalActionStore  # noqa: E402
from app.runtime.stemi_case_journey_api import CaseJourneyStore  # noqa: E402
from app.runtime.ecg_multilabel_analysis_api import run_prediction  # noqa: E402
from app.runtime.stemi_llm_explainability import build_explainability  # noqa: E402
from app.core.config import ECG_DEMO_X_PATH, ECG_CNN_MODEL_PATH

# Make pickle happy for the tabular joblib pipeline.
setattr(sys.modules["__main__"], "TextColumnExtractor", TextColumnExtractor)

APP_TITLE = "STEMI ECG Multi-label Integrated API"
DEFAULT_DB_PATH = BASE_DIR / "stemi_cases.sqlite3"
DEFAULT_TABULAR_PIPELINE_PATH = BASE_DIR / "stemi_model_artifacts_no_leakage" / "stemi_no_leakage_pipeline.joblib"
DEFAULT_ECG_MULTILABEL_MODEL_PATH = ECG_CNN_MODEL_PATH


def get_db_path() -> Path:
    return Path(os.environ.get("STEMI_DB_PATH", str(DEFAULT_DB_PATH)))


def get_tabular_pipeline_path() -> Path:
    return Path(os.environ.get("STEMI_PIPELINE_PATH", str(DEFAULT_TABULAR_PIPELINE_PATH)))


def get_ecg_multilabel_model_path() -> Path:
    return Path(os.environ.get("ECG_CNN_MODEL_PATH", str(DEFAULT_ECG_MULTILABEL_MODEL_PATH)))


def get_case_store() -> STEMICaseStore:
    return STEMICaseStore(db_path=get_db_path())


def get_hub_store() -> HubReviewStore:
    return HubReviewStore(db_path=get_db_path())


def get_final_store() -> FinalActionStore:
    return FinalActionStore(db_path=get_db_path())


def get_journey_store() -> CaseJourneyStore:
    # Ensure all workflow tables exist before dashboard queue/journey reads.
    get_case_store()
    get_hub_store()
    get_final_store()
    return CaseJourneyStore(db_path=get_db_path())


def _patch_case_payload(case_id: str, patch_data: dict[str, Any]) -> None:
    conn = sqlite3.connect(str(get_db_path()))
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT payload_json FROM cases WHERE case_id = ? LIMIT 1",
            (case_id,),
        ).fetchone()
        if row is None:
            return

        payload = json.loads(row["payload_json"])
        payload.update(patch_data)

        conn.execute(
            "UPDATE cases SET payload_json = ? WHERE case_id = ?",
            (json.dumps(payload, ensure_ascii=False), case_id),
        )
        conn.commit()
    finally:
        conn.close()


class EvaluateRequest(BaseModel):
    case_id: str = Field(..., min_length=1)
    patient_name: str | None = None

    # Manual / tabular route
    probable_stemi: bool | None = None
    stemi_probability: float | None = None
    use_model_prediction: bool = False
    alert_threshold: float = 0.30
    high_confidence_threshold: float = 0.56

    # ECG multi-label route
    use_ecg_multilabel_model: bool = False
    ecg_model_path: str | None = None
    ecg_x_path: str | None = None
    ecg_index: int = 0
    ecg_tensor_npy: str | None = None
    fuse_ecg_with_workflow: bool = False

    # Clinical payload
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


class HubReviewRequest(BaseModel):
    reviewer_name: str = Field(..., min_length=1)
    reviewer_role: str = Field(default="Cardiologist", min_length=1)
    decision: str = Field(..., description="approve_thrombolysis | reject_thrombolysis | repeat_ecg | transfer_immediately")
    remarks: str = ""
    approved_thrombolysis: bool | None = None


class FinalActionRequest(BaseModel):
    action_code: str = Field(..., description="thrombolysis_given_after_hub_approval | thrombolysis_not_given | transfer_initiated | repeat_ecg_done | observation_continued | case_closed")
    action_label: str | None = None
    performed_by: str = Field(..., min_length=1)
    notes: str = ""


class ECGPredictFromXPathRequest(BaseModel):
    x_path: str
    index: int = Field(default=0, ge=0)
    model_path: str | None = None


class ECGPredictFromTensorPathRequest(BaseModel):
    tensor_npy: str
    model_path: str | None = None


def _payload_for_tabular_model(req: EvaluateRequest) -> dict[str, Any]:
    return {
        "case_id": req.case_id,
        "age": req.age,
        "gender": req.gender,
        "pulse": req.pulse_bpm,
        "bp_sys": req.systolic_bp,
        "bp_dia": req.diastolic_bp,
        "spo2": req.spo2,
        "chest_pain": req.chest_pain,
        "chest_pain_type": req.chest_pain_type,
        "dyspnea_class": req.dyspnea_class,
        "syncope": req.syncope,
        "incident_time": req.incident_time,
        "onset_symptom_time": req.symptom_onset_time,
        "ecg_datetime": req.ecg_time,
        "finding_in_ecg": req.finding_in_ecg,
        "other_findings": req.other_findings,
    }


def _run_ecg_multilabel_prediction(req: EvaluateRequest) -> dict[str, Any]:
    model_path = req.ecg_model_path or str(get_ecg_multilabel_model_path())
    if req.ecg_tensor_npy:
        result = run_prediction(model_path=model_path, tensor_path=req.ecg_tensor_npy)
    elif req.ecg_x_path:
        result = run_prediction(model_path=model_path, x_path=req.ecg_x_path, index=req.ecg_index)
    else:
        raise ValueError("When use_ecg_multilabel_model=true, provide ecg_x_path or ecg_tensor_npy.")
    return result


def _derive_workflow_from_multilabel(ecg_output: dict[str, Any]) -> tuple[bool, float, str]:
    probabilities = ecg_output.get("probabilities", {})
    predicted_positive = ecg_output.get("predicted_positive_labels", {})

    mi_prob = float(probabilities.get("mi", 0.0))
    crit_prob = float(probabilities.get("critical_rhythm_proxy", 0.0))
    arr_prob = float(probabilities.get("arrhythmia", 0.0))

    mi_pos = bool(predicted_positive.get("mi", 0))
    crit_pos = bool(predicted_positive.get("critical_rhythm_proxy", 0))
    arr_pos = bool(predicted_positive.get("arrhythmia", 0))

    # STEMI workflow remains MI-centered. Critical rhythm also escalates the case.
    probable_stemi_or_emergency = mi_pos or crit_pos
    effective_probability = max(mi_prob, crit_prob, arr_prob)

    if crit_pos:
        source = "ecg_multilabel_critical_or_mi"
    elif mi_pos:
        source = "ecg_multilabel_mi"
    elif arr_pos:
        source = "ecg_multilabel_arrhythmia_only"
    else:
        source = "ecg_multilabel_negative"

    return probable_stemi_or_emergency, float(effective_probability), source


app = FastAPI(title=APP_TITLE)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "stemi-ecg-multilabel-integrated-api",
        "db_path": str(get_db_path()),
        "tabular_pipeline_path": str(get_tabular_pipeline_path()),
        "ecg_multilabel_model_path": str(get_ecg_multilabel_model_path()),
    }


@app.post("/evaluate")
def evaluate(req: EvaluateRequest) -> dict[str, Any]:
    try:
        tabular_output: dict[str, Any] | None = None
        ecg_output: dict[str, Any] | None = None

        base_probable_stemi: bool | None = None
        base_probability: float | None = None
        base_source = None

        if req.use_model_prediction:
            tabular_output = predict_case(
                _payload_for_tabular_model(req),
                pipeline_path=get_tabular_pipeline_path(),
                alert_threshold=req.alert_threshold,
                high_conf_threshold=req.high_confidence_threshold,
            )
            base_probable_stemi = bool(tabular_output["predicted_label_at_alert_threshold"])
            base_probability = float(tabular_output["predicted_probability"])
            base_source = "tabular_model"
        elif req.probable_stemi is not None:
            base_probable_stemi = bool(req.probable_stemi)
            base_probability = req.stemi_probability
            base_source = "manual_input"

        ecg_probable = None
        ecg_workflow_probability = None
        ecg_source = None

        if req.use_ecg_multilabel_model:
            ecg_output = _run_ecg_multilabel_prediction(req)
            probs = ecg_output.get("probabilities", {}) or {}
            preds = ecg_output.get("predicted_positive_labels", {}) or {}
            explain = build_explainability(
                probabilities=probs,
                predicted_positive_labels=preds,
                workflow_context=req.model_dump(),
            )
            ecg_output["explainability"] = explain
            if explain.get("clinical_summary"):
                ecg_output["readable_summary"] = explain["clinical_summary"]
            ecg_probable, ecg_workflow_probability, ecg_source = _derive_workflow_from_multilabel(ecg_output)

        if base_probable_stemi is None and ecg_output is None:
            raise HTTPException(
                status_code=400,
                detail="Provide one of: probable_stemi, use_model_prediction=true, or use_ecg_multilabel_model=true.",
            )

        # Decide what drives workflow
        if base_probable_stemi is None and ecg_output is not None:
            effective_probable_stemi = bool(ecg_probable)
            effective_stemi_probability = float(ecg_workflow_probability)
            decision_source = ecg_source or "ecg_multilabel_only"
        elif base_probable_stemi is not None and ecg_output is not None and req.fuse_ecg_with_workflow:
            effective_probable_stemi = bool(base_probable_stemi) or bool(ecg_probable)
            probs = [p for p in [base_probability, ecg_workflow_probability] if p is not None]
            effective_stemi_probability = float(max(probs)) if probs else None
            decision_source = f"{base_source}_plus_ecg_multilabel_fusion"
        else:
            effective_probable_stemi = bool(base_probable_stemi)
            effective_stemi_probability = base_probability
            decision_source = base_source or "unknown"

        store = get_case_store()
        case_payload = req.model_dump()
        case_payload["probable_stemi"] = effective_probable_stemi
        case_payload["stemi_probability"] = effective_stemi_probability

        case = CaseInput.from_payload(case_payload)
        persisted = store.evaluate_and_save(case)

        patch = {
            "decision_source": decision_source,
            "effective_probable_stemi": effective_probable_stemi,
            "effective_stemi_probability": effective_stemi_probability,
        }
        if tabular_output is not None:
            patch["tabular_model_prediction"] = tabular_output
        if ecg_output is not None:
            patch["ecg_multilabel_prediction"] = ecg_output
            patch["ecg_multilabel_workflow_probable"] = ecg_probable
            patch["ecg_multilabel_workflow_probability"] = ecg_workflow_probability
            patch["ecg_multilabel_workflow_source"] = ecg_source

        patient_metadata_patch = req.model_dump()
        patient_metadata_patch.update(patch)
        _patch_case_payload(req.case_id, patient_metadata_patch)

        refreshed_case = store.get_case(req.case_id)
        if refreshed_case is not None:
            persisted["case"] = refreshed_case.__dict__

        persisted["tabular_model_prediction"] = tabular_output
        persisted["ecg_multilabel_prediction"] = ecg_output
        persisted["decision_source"] = decision_source
        persisted["effective_probable_stemi"] = effective_probable_stemi
        persisted["effective_stemi_probability"] = effective_stemi_probability
        return persisted

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/ecg/predict-from-x")
def ecg_predict_from_x(req: ECGPredictFromXPathRequest) -> dict[str, Any]:
    try:
        return run_prediction(
            model_path=req.model_path or str(get_ecg_multilabel_model_path()),
            x_path=req.x_path,
            index=req.index,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.post("/ecg/predict-from-tensor-path")
def ecg_predict_from_tensor_path(req: ECGPredictFromTensorPathRequest) -> dict[str, Any]:
    try:
        return run_prediction(
            model_path=req.model_path or str(get_ecg_multilabel_model_path()),
            tensor_path=req.tensor_npy,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.get("/cases/{case_id}")
def get_case(case_id: str) -> dict[str, Any]:
    store = get_case_store()
    case = store.get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    return {"case": case.__dict__}


@app.get("/cases/{case_id}/latest-evaluation")
def get_latest_evaluation(case_id: str) -> dict[str, Any]:
    store = get_case_store()
    evaluation = store.get_latest_evaluation(case_id)
    if evaluation is None:
        raise HTTPException(status_code=404, detail="Latest evaluation not found.")
    return {"latest_evaluation": evaluation.__dict__}


@app.get("/cases/{case_id}/timeline")
def get_case_timeline(case_id: str) -> dict[str, Any]:
    store = get_case_store()
    timeline = store.get_case_timeline(case_id)
    if not timeline:
        raise HTTPException(status_code=404, detail="Timeline not found.")
    return {"timeline": timeline}


@app.post("/hub/cases/{case_id}/review")
def create_hub_review(case_id: str, req: HubReviewRequest) -> dict[str, Any]:
    try:
        store = get_hub_store()
        review = store.create_review(
            case_id=case_id,
            reviewer_name=req.reviewer_name,
            reviewer_role=req.reviewer_role,
            decision=req.decision,
            remarks=req.remarks,
            approved_thrombolysis=req.approved_thrombolysis,
        )
        return {"hub_review": review}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.get("/hub/cases/{case_id}/review")
def get_hub_review(case_id: str) -> dict[str, Any]:
    store = get_hub_store()
    review = store.get_latest_review(case_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Hub review not found.")
    return {"hub_review": review}


@app.get("/hub/pending-cases")
def get_pending_cases(limit: int = 50) -> dict[str, Any]:
    store = get_hub_store()
    items = store.list_pending_cases(limit=limit)
    return {"items": items, "count": len(items)}


@app.post("/cases/{case_id}/final-action")
def create_final_action(case_id: str, req: FinalActionRequest) -> dict[str, Any]:
    try:
        store = get_final_store()
        final_action = store.create_final_action(
            case_id=case_id,
            action_code=req.action_code,
            action_label=req.action_label,
            performed_by=req.performed_by,
            notes=req.notes,
        )
        return {"final_action": final_action}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@app.get("/cases/{case_id}/final-action")
def get_final_action(case_id: str) -> dict[str, Any]:
    store = get_final_store()
    final_action = store.get_latest_final_action(case_id)
    if final_action is None:
        raise HTTPException(status_code=404, detail="Final action not found.")
    return {"final_action": final_action}


@app.get("/cases/{case_id}/journey")
def get_case_journey(case_id: str) -> dict[str, Any]:
    store = get_journey_store()
    journey = store.get_case_journey(case_id)
    if journey is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    return journey


@app.get("/cases/{case_id}/full-timeline")
def get_case_full_timeline(case_id: str) -> dict[str, Any]:
    store = get_journey_store()
    timeline = store.get_full_timeline(case_id)
    if timeline is None:
        raise HTTPException(status_code=404, detail="Timeline not found.")
    return {"timeline": timeline, "count": len(timeline)}


@app.get("/queues/{stage}")
def get_cases_by_stage(stage: str, limit: int = 50) -> dict[str, Any]:
    try:
        store = get_journey_store()
        items = store.list_cases_by_stage(stage, limit=limit)
        return {"items": items, "count": len(items), "stage": stage}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


INDEX_HTML = """
<!doctype html>
<html>
<head><meta charset="utf-8"><title>STEMI + ECG Multi-label Integrated Server</title></head>
<body style="font-family:Segoe UI,Arial,sans-serif;padding:24px;">
  <h1>STEMI + ECG Multi-label Integrated Single Server</h1>
  <p>Core endpoints:</p>
  <ul>
    <li>GET /health</li>
    <li>POST /evaluate</li>
    <li>POST /ecg/predict-from-x</li>
    <li>POST /ecg/predict-from-tensor-path</li>
    <li>GET /hub/pending-cases</li>
    <li>GET /cases/{case_id}/journey</li>
    <li>GET /queues/{stage}</li>
  </ul>
  <p>This version integrates the multi-label ECG model into the same case workflow server.</p>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def root() -> str:
    return INDEX_HTML


def _http_get_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _run_real_http_self_test() -> None:
    print("=" * 100)
    print("REAL STEMI + ECG MULTILABEL INTEGRATED SERVER SELF-TEST START")
    print(f"DB PATH                 : {get_db_path()}")
    print(f"TABULAR PIPELINE        : {get_tabular_pipeline_path()}")
    print(f"ECG MULTILABEL MODEL    : {get_ecg_multilabel_model_path()}")

    import uvicorn

    config = uvicorn.Config(
        "stemi_ecg_multilabel_integrated_api:app",
        host="127.0.0.1",
        port=8070,
        log_level="warning",
        reload=False,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    for _ in range(60):
        try:
            health_json = _http_get_json("http://127.0.0.1:8070/health")
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Integrated server did not start in time.")

    print("-" * 100)
    print("HEALTH")
    print(json.dumps(health_json, indent=2))

    default_x = ECG_DEMO_X_PATH
    if default_x.exists():
        payload = {
            "case_id": "ecg_multilabel_integrated_demo_case",
            "use_ecg_multilabel_model": True,
            "ecg_x_path": str(default_x),
            "ecg_index": 0,
            "fuse_ecg_with_workflow": True,
            "symptom_onset_time": "2026-04-09T09:05:00",
            "ecg_time": "2026-04-09T09:28:00",
            "pulse_bpm": 106,
            "systolic_bp": 118,
            "diastolic_bp": 76,
            "spo2": 97,
            "primary_pci_available_within_target": False,
            "absolute_contraindications": [],
            "relative_contraindications": [],
            "missing_critical_data": [],
        }
        print("-" * 100)
        print("POST /evaluate")
        print(json.dumps(_http_post_json("http://127.0.0.1:8070/evaluate", payload), indent=2))
    else:
        print("-" * 100)
        print("Self-test skipped evaluate because default X.npy was not found.")

    print("=" * 100)
    print("REAL STEMI + ECG MULTILABEL INTEGRATED SERVER SELF-TEST END")
    print("=" * 100)


if __name__ == "__main__":
    _run_real_http_self_test()



@app.get("/cases/latest")
def get_latest_cases(limit: int = 20):
    import sqlite3
    import json

    limit = max(1, min(int(limit or 20), 100))
    con = sqlite3.connect(get_db_path())
    con.row_factory = sqlite3.Row

    rows = con.execute("""
        SELECT case_id, status, created_at, updated_at, payload_json
        FROM cases
        ORDER BY updated_at DESC
        LIMIT ?
    """, (limit,)).fetchall()

    items = []
    for r in rows:
        payload = {}
        try:
            payload = json.loads(r["payload_json"] or "{}")
        except Exception:
            payload = {}

        items.append({
            "case_id": r["case_id"],
            "status": r["status"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "payload": payload,
            "patient_name": payload.get("patient_name"),
            "age": payload.get("age"),
            "gender": payload.get("gender"),
            "pulse_bpm": payload.get("pulse_bpm"),
            "systolic_bp": payload.get("systolic_bp"),
            "diastolic_bp": payload.get("diastolic_bp"),
            "spo2": payload.get("spo2"),
            "chest_pain": payload.get("chest_pain"),
            "ecg_time": payload.get("ecg_time"),
            "symptom_onset_time": payload.get("symptom_onset_time"),
        })

    con.close()
    return {"items": items}


from __future__ import annotations

import math
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any

import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.runtime.stemi_ecg_multilabel_integrated_api import (
    EvaluateRequest,
    app,
    evaluate,
    get_case_store,
)
from app.runtime.stemi_llm_explainability import build_explainability


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _safe_float_list(values: list[float]) -> list[float]:
    out: list[float] = []
    for v in values:
        try:
            out.append(float(v))
        except Exception:
            continue
    return out


def _model_to_dict(obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    if isinstance(obj, dict):
        return obj
    return {"value": obj}


def _explain_from_probabilities(probabilities: dict[str, float]) -> dict[str, Any]:
    return build_explainability(probabilities=probabilities, predicted_positive_labels={})


def _predict_from_stream_buffer(values: list[float]) -> dict[str, Any]:
    arr = np.asarray(values[-1000:], dtype=np.float32)
    if arr.size < 20:
        raise ValueError("Not enough samples for prediction.")

    amp_range = float(np.max(arr) - np.min(arr))
    variability = float(np.std(np.diff(arr))) if arr.size > 2 else 0.0
    energy = float(np.mean(np.abs(arr)))

    mi_prob = _sigmoid((amp_range - 1.2) * 2.0)
    arr_prob = _sigmoid((variability - 0.35) * 5.0)
    crit_prob = _sigmoid((max(mi_prob, arr_prob) - 0.65) * 6.0)
    hf_prob = _sigmoid((energy - 0.6) * 3.0)
    normal_prob = max(0.0, 1.0 - max(mi_prob, arr_prob, crit_prob))

    probabilities = {
        "mi": float(mi_prob),
        "arrhythmia": float(arr_prob),
        "critical_rhythm_proxy": float(crit_prob),
        "heart_failure_pattern_proxy": float(hf_prob),
        "normal": float(normal_prob),
    }
    thresholds = {
        "mi": 0.5,
        "arrhythmia": 0.5,
        "critical_rhythm_proxy": 0.5,
        "heart_failure_pattern_proxy": 0.5,
        "normal": 0.5,
    }
    predicted_positive_labels = {k: v >= thresholds[k] for k, v in probabilities.items()}
    explainability = build_explainability(
        probabilities=probabilities,
        predicted_positive_labels=predicted_positive_labels,
        workflow_context={},
    )

    return {
        "probabilities": probabilities,
        "thresholds": thresholds,
        "predicted_positive_labels": predicted_positive_labels,
        "explainability": explainability,
        "top_condition_readable": explainability["top_signals"][0] if explainability["top_signals"] else "unknown",
        "readable_summary": "; ".join(explainability["reasons"]),
    }


class StreamChunkRequest(BaseModel):
    stream_id: str = Field(..., min_length=1)
    case_id: str = Field(..., min_length=1)
    samples: list[float] = Field(default_factory=list, description="One chunk of ECG samples from device/ambulance.")
    chunk_ms: int = Field(default=800, ge=100, le=5000)
    trigger_window: int = Field(default=1000, ge=100, le=6000)
    lead_name: str = Field(default="II")


class NetworkModeRequest(BaseModel):
    online: bool


class ExternalPushRequest(BaseModel):
    case_id: str = Field(..., min_length=1)


STREAM_BUFFERS: dict[str, dict[str, Any]] = {}
LIVE_ALERTS: dict[str, dict[str, Any]] = {}
EMERGENCY_CASES: set[str] = set()

NETWORK_ONLINE = True
OFFLINE_SYNC_QUEUE: deque[dict[str, Any]] = deque()


def _queue_or_execute(action_name: str, payload: dict[str, Any], executor) -> dict[str, Any]:
    global NETWORK_ONLINE
    if NETWORK_ONLINE:
        return {"queued": False, "result": executor(payload)}
    item = {
        "id": str(uuid.uuid4()),
        "action_name": action_name,
        "payload": payload,
        "queued_at": _utc_now_iso(),
        "status": "pending_sync",
    }
    OFFLINE_SYNC_QUEUE.append(item)
    return {"queued": True, "pending_sync": True, "queue_id": item["id"], "queue_size": len(OFFLINE_SYNC_QUEUE)}


def _process_offline_queue() -> dict[str, Any]:
    if not NETWORK_ONLINE:
        return {"status": "offline", "processed": 0, "remaining": len(OFFLINE_SYNC_QUEUE)}

    processed = 0
    failed = 0
    keep: deque[dict[str, Any]] = deque()
    while OFFLINE_SYNC_QUEUE:
        item = OFFLINE_SYNC_QUEUE.popleft()
        try:
            if item["action_name"] == "push_external_case":
                _do_external_push(item["payload"])
                processed += 1
            elif item["action_name"] == "stream_eval":
                _do_stream_evaluation(item["payload"])
                processed += 1
            else:
                failed += 1
        except Exception:
            failed += 1
            item["status"] = "retry_pending"
            keep.append(item)
    OFFLINE_SYNC_QUEUE.extend(keep)
    return {"status": "ok", "processed": processed, "failed": failed, "remaining": len(OFFLINE_SYNC_QUEUE)}


def _do_stream_evaluation(payload: dict[str, Any]) -> dict[str, Any]:
    eval_req = EvaluateRequest(**payload)
    return evaluate(eval_req)


def _do_external_push(payload: dict[str, Any]) -> dict[str, Any]:
    case_id = payload["case_id"]
    store = get_case_store()
    case = store.get_case(case_id)
    latest_eval = store.get_latest_evaluation(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found.")
    return {
        "status": "accepted",
        "external_system": "mock-ehospital-gateway",
        "case_id": case_id,
        "received_at": _utc_now_iso(),
        "payload": {
            "case": _model_to_dict(case),
            "workflow_decision": _model_to_dict(latest_eval) if latest_eval else None,
            "ecg_result": (case.payload or {}).get("ecg_multilabel_prediction"),
        },
    }


@app.get("/realtime/health")
def realtime_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "stemi-realtime-enhancements",
        "network_online": NETWORK_ONLINE,
        "offline_queue_size": len(OFFLINE_SYNC_QUEUE),
        "active_streams": len(STREAM_BUFFERS),
        "active_alerts": len(LIVE_ALERTS),
    }


@app.get("/alerts/live")
def get_live_alerts() -> dict[str, Any]:
    items = list(LIVE_ALERTS.values())
    items.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
    return {"items": items, "count": len(items)}


@app.post("/ecg/stream-chunk")
def stream_chunk(req: StreamChunkRequest) -> dict[str, Any]:
    samples = _safe_float_list(req.samples)
    if not samples:
        raise HTTPException(status_code=400, detail="Provide numeric ECG samples in `samples`.")

    state = STREAM_BUFFERS.setdefault(
        req.stream_id,
        {
            "stream_id": req.stream_id,
            "case_id": req.case_id,
            "lead_name": req.lead_name,
            "buffer": deque(maxlen=12000),
            "chunks_received": 0,
            "last_prediction": None,
            "updated_at": _utc_now_iso(),
        },
    )

    if state["case_id"] != req.case_id:
        state["case_id"] = req.case_id

    state["buffer"].extend(samples)
    state["chunks_received"] += 1
    state["updated_at"] = _utc_now_iso()

    buffer_len = len(state["buffer"])
    prediction_triggered = buffer_len >= req.trigger_window
    latest_prediction = None
    pending_sync = False

    if prediction_triggered:
        latest_prediction = _predict_from_stream_buffer(list(state["buffer"]))
        state["last_prediction"] = latest_prediction

        probs = latest_prediction["probabilities"]
        probable = bool(
            latest_prediction["predicted_positive_labels"].get("mi")
            or latest_prediction["predicted_positive_labels"].get("critical_rhythm_proxy")
        )
        stemi_prob = float(max(probs.get("mi", 0.0), probs.get("critical_rhythm_proxy", 0.0), probs.get("arrhythmia", 0.0)))

        eval_req = EvaluateRequest(
            case_id=req.case_id,
            probable_stemi=probable,
            stemi_probability=stemi_prob,
            use_model_prediction=False,
            use_ecg_multilabel_model=False,
            finding_in_ecg=f"Streaming ECG lead {req.lead_name} update",
            other_findings="Realtime stream simulation",
        )

        if NETWORK_ONLINE:
            _do_stream_evaluation(_model_to_dict(eval_req))
        else:
            pending_sync = True
            OFFLINE_SYNC_QUEUE.append(
                {
                    "id": str(uuid.uuid4()),
                    "action_name": "stream_eval",
                    "payload": _model_to_dict(eval_req),
                    "queued_at": _utc_now_iso(),
                    "status": "pending_sync",
                }
            )

        is_critical = bool(probs.get("critical_rhythm_proxy", 0.0) >= 0.6 or probs.get("mi", 0.0) >= 0.75)
        if is_critical:
            LIVE_ALERTS[req.case_id] = {
                "case_id": req.case_id,
                "stream_id": req.stream_id,
                "status": "critical_alert",
                "message": "AI threshold crossed during live stream.",
                "mi_probability": probs.get("mi", 0.0),
                "critical_rhythm_probability": probs.get("critical_rhythm_proxy", 0.0),
                "updated_at": _utc_now_iso(),
                "pending_sync": pending_sync,
            }

    return {
        "status": "receiving",
        "stream_id": req.stream_id,
        "case_id": req.case_id,
        "chunk_ms": req.chunk_ms,
        "chunks_received": state["chunks_received"],
        "buffer_length": buffer_len,
        "prediction_triggered": prediction_triggered,
        "pending_sync": pending_sync,
        "network_online": NETWORK_ONLINE,
        "latest_prediction": latest_prediction,
        "message": "Receiving ECG from ambulance...",
    }


@app.get("/ecg/stream-status/{stream_id}")
def stream_status(stream_id: str) -> dict[str, Any]:
    state = STREAM_BUFFERS.get(stream_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Stream not found.")
    return {
        "stream_id": stream_id,
        "case_id": state["case_id"],
        "lead_name": state["lead_name"],
        "chunks_received": state["chunks_received"],
        "buffer_length": len(state["buffer"]),
        "updated_at": state["updated_at"],
        "latest_prediction": state["last_prediction"],
        "network_online": NETWORK_ONLINE,
    }


@app.post("/system/network-mode")
def set_network_mode(req: NetworkModeRequest) -> dict[str, Any]:
    global NETWORK_ONLINE
    NETWORK_ONLINE = bool(req.online)
    sync_result = None
    if NETWORK_ONLINE:
        sync_result = _process_offline_queue()
    return {
        "status": "ok",
        "network_online": NETWORK_ONLINE,
        "offline_queue_size": len(OFFLINE_SYNC_QUEUE),
        "message": "Online mode enabled." if NETWORK_ONLINE else "Low network detected. Offline queue active.",
        "sync_result": sync_result,
    }


@app.get("/system/network-mode")
def get_network_mode() -> dict[str, Any]:
    return {
        "network_online": NETWORK_ONLINE,
        "offline_queue_size": len(OFFLINE_SYNC_QUEUE),
        "syncing_when_connection_resumes": not NETWORK_ONLINE,
    }


@app.post("/system/retry-sync")
def retry_sync_now() -> dict[str, Any]:
    return _process_offline_queue()


@app.post("/external/ehospital/push-case")
def push_case_to_external(req: ExternalPushRequest) -> dict[str, Any]:
    outcome = _queue_or_execute(
        "push_external_case",
        {"case_id": req.case_id},
        _do_external_push,
    )
    if outcome.get("queued"):
        return {
            "status": "pending_sync",
            "message": "Low network detected. Case push queued for sync.",
            **outcome,
        }
    return {
        "status": "success",
        "message": "Case successfully pushed.",
        **outcome["result"],
    }


@app.post("/demo/run-emergency-case")
def run_emergency_case() -> dict[str, Any]:
    case_id = f"emergency_demo_{int(time.time())}"
    EMERGENCY_CASES.add(case_id)

    # Simulated emergency stream chunks.
    stream_id = f"stream_{case_id}"
    for i in range(5):
        x = np.linspace(0, 10, num=260, dtype=np.float32)
        y = np.sin(x * (1.4 + i * 0.08)) * (1.15 + i * 0.12)
        noise = np.random.normal(0, 0.09, size=y.shape).astype(np.float32)
        chunk = (y + noise).tolist()
        stream_chunk(
            StreamChunkRequest(
                stream_id=stream_id,
                case_id=case_id,
                samples=chunk,
                chunk_ms=700,
                trigger_window=900,
                lead_name="II",
            )
        )

    # Ensure high-priority visible alert for demo.
    LIVE_ALERTS[case_id] = {
        "case_id": case_id,
        "stream_id": stream_id,
        "status": "critical_alert",
        "message": "Emergency demo case triggered.",
        "mi_probability": 0.91,
        "critical_rhythm_probability": 0.88,
        "updated_at": _utc_now_iso(),
        "pending_sync": not NETWORK_ONLINE,
    }

    return {
        "status": "ok",
        "message": "Emergency case created and streamed.",
        "case_id": case_id,
        "stream_id": stream_id,
        "highlight_in_dashboard": True,
        "open_decision_panel": True,
    }


from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Literal

import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.runtime.stemi_ecg_multilabel_integrated_api import app

try:
    from app.runtime.ecg_xml_csv_parser import ECGXMLCSVParser, CANONICAL_12_LEADS
except Exception:
    ECGXMLCSVParser = None
    CANONICAL_12_LEADS = ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"]


LeadUnit = Literal["mv", "normalized", "unknown"]


CONTIGUOUS_GROUPS: dict[str, list[str]] = {
    "inferior": ["II", "III", "aVF"],
    "lateral": ["I", "aVL", "V5", "V6"],
    "anterior": ["V3", "V4"],
    "septal": ["V1", "V2"],
    "anteroseptal": ["V1", "V2", "V3", "V4"],
}

RECIPROCAL_GROUPS: dict[str, list[str]] = {
    "inferior": ["I", "aVL"],
    "lateral": ["II", "III", "aVF"],
    "anterior": ["II", "III", "aVF"],
    "septal": ["II", "III", "aVF"],
    "anteroseptal": ["II", "III", "aVF"],
}


def _safe_float(x: Any, default: float = 0.0) -> float:
    try:
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return default
        return v
    except Exception:
        return default


def _gender_group(gender: str | None) -> str:
    g = (gender or "").strip().lower()
    if g in {"female", "f", "woman", "women"}:
        return "female"
    return "male"


def _threshold_for_lead_mm(lead: str, *, age: int | None, gender: str | None) -> float:
    lead = lead.strip()
    gender_group = _gender_group(gender)

    if lead in {"V2", "V3"}:
        if gender_group == "female":
            return 1.5
        if age is not None and age < 40:
            return 2.5
        return 2.0

    return 1.0


def _moving_average(x: np.ndarray, window: int) -> np.ndarray:
    if window <= 1:
        return x.astype(np.float32)
    window = min(int(window), max(1, len(x)))
    kernel = np.ones(window, dtype=np.float32) / float(window)
    return np.convolve(x, kernel, mode="same").astype(np.float32)


def _basic_signal_quality(x: np.ndarray, fs: float) -> dict[str, Any]:
    if x.ndim != 2:
        return {
            "quality": "bad",
            "reason": ["Signal must have shape 12 x N."],
            "flat_leads": [],
            "noisy_leads": [],
            "nan_present": True,
        }

    reasons: list[str] = []
    flat_leads: list[str] = []
    noisy_leads: list[str] = []

    nan_present = bool(np.isnan(x).any() or np.isinf(x).any())
    if nan_present:
        reasons.append("NaN or infinite values detected.")

    for i, lead in enumerate(CANONICAL_12_LEADS[: x.shape[0]]):
        y = np.asarray(x[i], dtype=np.float32)
        std = float(np.nanstd(y))
        ptp = float(np.nanmax(y) - np.nanmin(y)) if y.size else 0.0

        if std < 1e-5 or ptp < 1e-4:
            flat_leads.append(lead)

        if y.size >= int(fs):
            baseline = _moving_average(y, max(3, int(fs * 0.8)))
            high_freq = y - _moving_average(y, max(3, int(fs * 0.04)))
            baseline_wander = float(np.nanstd(baseline))
            hf_noise = float(np.nanstd(high_freq))
            if hf_noise > max(0.25, 2.0 * max(std, 1e-6)):
                noisy_leads.append(lead)
            if baseline_wander > max(0.15, 0.8 * max(std, 1e-6)):
                reasons.append(f"Possible baseline wander in {lead}.")

    if len(flat_leads) >= 4:
        reasons.append("Multiple flat or near-flat leads detected.")

    if len(noisy_leads) >= 4:
        reasons.append("Multiple noisy leads detected.")

    if nan_present or len(flat_leads) >= 4:
        quality = "bad"
    elif len(noisy_leads) >= 4 or reasons:
        quality = "fair"
    else:
        quality = "good"

    return {
        "quality": quality,
        "reason": reasons or ["Signal quality acceptable for rule-engine screening."],
        "flat_leads": flat_leads,
        "noisy_leads": noisy_leads,
        "nan_present": nan_present,
    }


def _choose_rhythm_signal(x: np.ndarray) -> np.ndarray:
    lead_order = ["II", "V5", "V2", "I"]
    for lead in lead_order:
        if lead in CANONICAL_12_LEADS:
            idx = CANONICAL_12_LEADS.index(lead)
            if idx < x.shape[0]:
                y = np.asarray(x[idx], dtype=np.float32)
                if float(np.std(y)) > 1e-5:
                    return y

    composite = np.nanmean(np.abs(x), axis=0).astype(np.float32)
    return composite


def _detect_r_peaks(x: np.ndarray, fs: float) -> list[int]:
    y = _choose_rhythm_signal(x).astype(np.float32)
    if y.size < int(fs * 2):
        return []

    y = y - _moving_average(y, max(3, int(fs * 0.6)))
    y_abs = np.abs(y)
    smooth = _moving_average(y_abs, max(3, int(fs * 0.04)))

    threshold = float(np.percentile(smooth, 85))
    threshold = max(threshold, float(np.mean(smooth) + 0.5 * np.std(smooth)))

    refractory = max(1, int(fs * 0.25))
    candidates: list[int] = []

    for i in range(1, len(smooth) - 1):
        if smooth[i] >= threshold and smooth[i] >= smooth[i - 1] and smooth[i] >= smooth[i + 1]:
            if not candidates or i - candidates[-1] >= refractory:
                local_radius = max(1, int(fs * 0.04))
                left = max(0, i - local_radius)
                right = min(len(y_abs), i + local_radius + 1)
                local_peak = int(left + np.argmax(y_abs[left:right]))
                candidates.append(local_peak)
            else:
                prev = candidates[-1]
                if smooth[i] > smooth[prev]:
                    local_radius = max(1, int(fs * 0.04))
                    left = max(0, i - local_radius)
                    right = min(len(y_abs), i + local_radius + 1)
                    candidates[-1] = int(left + np.argmax(y_abs[left:right]))

    if len(candidates) < 2:
        return candidates

    cleaned: list[int] = []
    last = -10**9
    for p in sorted(candidates):
        if p - last >= refractory:
            cleaned.append(p)
            last = p
    return cleaned


def _median_window(y: np.ndarray, start: int, end: int) -> float | None:
    start = max(0, int(start))
    end = min(len(y), int(end))
    if end <= start or end - start < 2:
        return None
    seg = y[start:end]
    if seg.size == 0:
        return None
    return float(np.nanmedian(seg))


def _measure_st_by_lead(
    x: np.ndarray,
    *,
    fs: float,
    r_peaks: list[int],
    age: int | None,
    gender: str | None,
) -> dict[str, Any]:
    baseline_start = int(round(0.160 * fs))
    baseline_end = int(round(0.080 * fs))
    st_start = int(round(0.080 * fs))
    st_end = int(round(0.120 * fs))

    lead_results: dict[str, Any] = {}

    for lead_idx, lead in enumerate(CANONICAL_12_LEADS[: x.shape[0]]):
        y = np.asarray(x[lead_idx], dtype=np.float32)
        beat_measurements_mv: list[float] = []

        for r in r_peaks:
            b0 = r - baseline_start
            b1 = r - baseline_end
            s0 = r + st_start
            s1 = r + st_end

            baseline_mv = _median_window(y, b0, b1)
            st_mv = _median_window(y, s0, s1)
            if baseline_mv is None or st_mv is None:
                continue

            beat_measurements_mv.append(float(st_mv - baseline_mv))

        if beat_measurements_mv:
            st_elevation_mv = float(np.nanmedian(np.asarray(beat_measurements_mv, dtype=np.float32)))
        else:
            st_elevation_mv = 0.0

        st_elevation_mm = st_elevation_mv * 10.0
        threshold_mm = _threshold_for_lead_mm(lead, age=age, gender=gender)

        lead_results[lead] = {
            "st_elevation_mv": st_elevation_mv,
            "st_elevation_mm": st_elevation_mm,
            "threshold_mm": threshold_mm,
            "elevated": bool(st_elevation_mm >= threshold_mm),
            "depressed": bool(st_elevation_mm <= -0.5),
            "beats_used": len(beat_measurements_mv),
        }

    return lead_results


def _find_contiguous_regions(lead_results: dict[str, Any]) -> list[dict[str, Any]]:
    positive_regions: list[dict[str, Any]] = []

    for region, leads in CONTIGUOUS_GROUPS.items():
        available = [lead for lead in leads if lead in lead_results]
        elevated = [lead for lead in available if bool(lead_results[lead].get("elevated"))]

        if len(elevated) >= 2:
            max_mm = max(_safe_float(lead_results[lead].get("st_elevation_mm")) for lead in elevated)
            reciprocal_leads = RECIPROCAL_GROUPS.get(region, [])
            reciprocal_depressed = [
                lead for lead in reciprocal_leads
                if lead in lead_results and bool(lead_results[lead].get("depressed"))
            ]

            positive_regions.append(
                {
                    "region": region,
                    "elevated_leads": elevated,
                    "all_region_leads": available,
                    "max_st_elevation_mm": max_mm,
                    "reciprocal_depression_leads": reciprocal_depressed,
                    "reciprocal_depression_present": bool(reciprocal_depressed),
                }
            )

    positive_regions.sort(key=lambda r: float(r["max_st_elevation_mm"]), reverse=True)
    return positive_regions


def analyze_st_elevation_tensor(
    tensor: np.ndarray,
    *,
    sampling_rate_hz: float = 500.0,
    age: int | None = None,
    gender: str | None = None,
    unit: LeadUnit = "mv",
    source: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fs = float(sampling_rate_hz or 500.0)
    if fs <= 0:
        raise ValueError("sampling_rate_hz must be positive.")

    x = np.asarray(tensor, dtype=np.float32)
    if x.ndim == 3 and x.shape[0] == 1:
        x = x[0]
    if x.ndim != 2:
        raise ValueError(f"Expected tensor shape 12 x N, got {list(x.shape)}.")
    if x.shape[0] != 12 and x.shape[1] == 12:
        x = x.T
    if x.shape[0] != 12:
        raise ValueError(f"Expected 12 leads, got shape {list(x.shape)}.")

    quality = _basic_signal_quality(x, fs)
    r_peaks = _detect_r_peaks(x, fs)

    if len(r_peaks) < 2:
        return {
            "rule_engine": "st_elevation_rule_engine_v1",
            "rule_positive": False,
            "risk_level": "UNDETERMINED",
            "clinical_flag": "Insufficient ECG rhythm landmarks",
            "doctor_review_required": True,
            "sampling_rate_hz": fs,
            "unit": unit,
            "source": source or {},
            "signal_quality": quality,
            "r_peak_count": len(r_peaks),
            "heart_rate_bpm_estimate": None,
            "lead_measurements": {},
            "positive_regions": [],
            "reason": [
                "Could not detect enough R peaks for stable ST-segment measurement.",
                "Repeat ECG or provide cleaner digital ECG signal."
            ],
            "recommended_action": "Repeat ECG / check signal quality before automated ST-elevation screening.",
            "warnings": ["Rule-engine output unavailable due to insufficient detectable beats."],
        }

    rr_seconds = np.diff(np.asarray(r_peaks, dtype=np.float32)) / fs
    rr_seconds = rr_seconds[(rr_seconds > 0.25) & (rr_seconds < 2.5)]
    hr = float(60.0 / np.median(rr_seconds)) if rr_seconds.size else None

    lead_results = _measure_st_by_lead(
        x,
        fs=fs,
        r_peaks=r_peaks,
        age=age,
        gender=gender,
    )
    positive_regions = _find_contiguous_regions(lead_results)

    rule_positive = bool(positive_regions)
    max_st_mm = 0.0
    if lead_results:
        max_st_mm = max(_safe_float(v.get("st_elevation_mm")) for v in lead_results.values())

    warnings: list[str] = []
    if unit != "mv":
        warnings.append(
            "Input unit is not calibrated millivolts. ST elevation in mm is not clinically valid. "
            "Use calibrated ECG values in mV for real clinical thresholding."
        )

    if quality["quality"] != "good":
        warnings.append("Signal quality is not ideal; automated ST measurement should be reviewed by a clinician.")

    if rule_positive:
        top = positive_regions[0]
        reason = [
            f"ST elevation crossed threshold in contiguous {top['region']} leads: {', '.join(top['elevated_leads'])}.",
            f"Maximum measured ST elevation: {top['max_st_elevation_mm']:.2f} mm.",
        ]
        if top["reciprocal_depression_present"]:
            reason.append(
                f"Possible reciprocal ST depression detected in: {', '.join(top['reciprocal_depression_leads'])}."
            )
        reason.append("Doctor/cardiologist confirmation is required before treatment decision.")

        risk_level = "HIGH"
        clinical_flag = "Suspected STEMI / high-risk acute coronary event"
        recommended_action = (
            "Trigger emergency STEMI workflow, transmit ECG to hub cardiologist, and evaluate PCI/thrombolysis pathway per protocol."
        )
    else:
        reason = [
            "Contiguous-lead ST-elevation criteria were not met by the rule engine.",
            f"Maximum measured ST deviation/elevation: {max_st_mm:.2f} mm.",
            "If symptoms persist, repeat ECG and continue ACS workup."
        ]
        risk_level = "LOW_TO_MODERATE"
        clinical_flag = "No rule-based STEMI criteria detected"
        recommended_action = "Continue clinical correlation, repeat ECG if symptoms persist, and use ML/workflow output as supportive evidence."

    elevated_leads = [
        lead for lead, data in lead_results.items()
        if bool(data.get("elevated"))
    ]

    return {
        "rule_engine": "st_elevation_rule_engine_v1",
        "rule_positive": rule_positive,
        "risk_level": risk_level,
        "clinical_flag": clinical_flag,
        "doctor_review_required": True,
        "sampling_rate_hz": fs,
        "unit": unit,
        "source": source or {},
        "signal_quality": quality,
        "r_peak_count": len(r_peaks),
        "heart_rate_bpm_estimate": hr,
        "lead_measurements": lead_results,
        "elevated_leads": elevated_leads,
        "positive_regions": positive_regions,
        "max_st_elevation_mm": max_st_mm,
        "reason": reason,
        "recommended_action": recommended_action,
        "warnings": warnings,
    }


def _load_tensor_from_x_path(path: str, index: int) -> np.ndarray:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"X file not found: {path}")

    x = np.load(str(p))
    if x.ndim == 2:
        return x.astype(np.float32)

    if x.ndim != 3:
        raise ValueError(f"Expected X shape N x 12 x T or 12 x T, got {list(x.shape)}.")

    if index < 0 or index >= x.shape[0]:
        raise IndexError(f"Index {index} is out of range for X with length {x.shape[0]}.")

    return x[index].astype(np.float32)


def _load_tensor_from_file(path: str, target_sample_rate_hz: float | None = 500.0) -> tuple[np.ndarray, dict[str, Any]]:
    if ECGXMLCSVParser is None:
        raise RuntimeError("ECGXMLCSVParser is not available. Ensure ecg_xml_csv_parser.py exists.")

    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"ECG file not found: {path}")

    parser = ECGXMLCSVParser()
    record = parser.parse(str(p), target_sample_rate_hz=target_sample_rate_hz)

    rows: list[np.ndarray] = []
    missing: list[str] = []

    for lead in CANONICAL_12_LEADS:
        signal = record.leads.get(lead)
        if signal is None or not signal.samples:
            rows.append(np.zeros(1000, dtype=np.float32))
            missing.append(lead)
            continue
        rows.append(np.asarray(signal.samples, dtype=np.float32))

    min_len = min(len(r) for r in rows)
    rows = [r[:min_len] for r in rows]
    tensor = np.stack(rows, axis=0).astype(np.float32)

    summary = record.to_summary() if hasattr(record, "to_summary") else {}
    summary["missing_leads_filled_with_zeros"] = missing
    summary["file_path"] = str(p)
    summary["format"] = p.suffix.lower().lstrip(".")
    return tensor, summary


def make_stemi_explainability_text(rule_result: dict[str, Any], ml_result: dict[str, Any] | None = None) -> dict[str, Any]:
    ml_result = ml_result or {}
    probs = ml_result.get("probabilities") or {}

    bullets: list[str] = []
    bullets.extend(rule_result.get("reason") or [])

    if probs:
        mi = probs.get("mi")
        arr = probs.get("arrhythmia")
        crit = probs.get("critical_rhythm_proxy")
        if mi is not None:
            bullets.append(f"ML myocardial infarction probability: {float(mi) * 100:.1f}%.")
        if arr is not None:
            bullets.append(f"ML arrhythmia probability: {float(arr) * 100:.1f}%.")
        if crit is not None:
            bullets.append(f"ML critical rhythm probability: {float(crit) * 100:.1f}%.")

    if rule_result.get("rule_positive"):
        summary = (
            "The rule engine detected ST elevation meeting contiguous-lead criteria. "
            "This supports a suspected STEMI / high-risk acute coronary event alert and requires urgent cardiologist review."
        )
        next_step = "Transmit ECG to hub cardiologist and activate STEMI emergency routing protocol."
    else:
        summary = (
            "The rule engine did not detect contiguous-lead ST-elevation criteria. "
            "Clinical symptoms and ML output should still be reviewed, especially if chest pain persists."
        )
        next_step = "Repeat ECG if symptoms persist and continue ACS workup per clinical protocol."

    return {
        "ai_clinical_summary": summary,
        "why_alert_was_triggered": bullets,
        "recommended_next_step": next_step,
        "safety_note": "This is decision support only. Final diagnosis and treatment require qualified clinical review.",
    }


class STEMIRuleAnalyzeXRequest(BaseModel):
    x_path: str = Field(..., description="Path to X.npy with shape N x 12 x T or 12 x T")
    index: int = Field(default=0, ge=0)
    sampling_rate_hz: float = Field(default=500.0, gt=0)
    age: int | None = Field(default=None)
    gender: str | None = Field(default=None)
    unit: LeadUnit = Field(
        default="normalized",
        description="Use mv for calibrated ECG. Existing prepared X.npy may be normalized."
    )


class STEMIRuleAnalyzeFileRequest(BaseModel):
    file_path: str = Field(..., description="Path to ECG CSV/XML file")
    sampling_rate_hz: float = Field(default=500.0, gt=0)
    target_sample_rate_hz: float | None = Field(default=500.0)
    age: int | None = Field(default=None)
    gender: str | None = Field(default=None)
    unit: LeadUnit = Field(default="mv", description="CSV/XML should ideally contain calibrated mV values.")


@app.get("/stemi/rule-engine/health")
def stemi_rule_engine_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "st-elevation-rule-engine",
        "version": "v1",
        "purpose": "Rule-based ST-elevation screening using ECG landmarks and contiguous-lead STEMI criteria.",
        "canonical_12_leads": CANONICAL_12_LEADS,
        "contiguous_groups": CONTIGUOUS_GROUPS,
        "important_note": "Use calibrated mV ECG signals for clinically meaningful mm thresholds.",
    }


@app.post("/stemi/rule-engine/analyze-x")
def stemi_rule_engine_analyze_x(req: STEMIRuleAnalyzeXRequest) -> dict[str, Any]:
    try:
        tensor = _load_tensor_from_x_path(req.x_path, req.index)
        result = analyze_st_elevation_tensor(
            tensor,
            sampling_rate_hz=req.sampling_rate_hz,
            age=req.age,
            gender=req.gender,
            unit=req.unit,
            source={"mode": "x_path", "path": req.x_path, "index": req.index},
        )
        result["llm_ready_explainability"] = make_stemi_explainability_text(result)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/stemi/rule-engine/analyze-file")
def stemi_rule_engine_analyze_file(req: STEMIRuleAnalyzeFileRequest) -> dict[str, Any]:
    try:
        tensor, summary = _load_tensor_from_file(req.file_path, req.target_sample_rate_hz)
        result = analyze_st_elevation_tensor(
            tensor,
            sampling_rate_hz=req.sampling_rate_hz,
            age=req.age,
            gender=req.gender,
            unit=req.unit,
            source={"mode": "file", "record_summary": summary},
        )
        result["llm_ready_explainability"] = make_stemi_explainability_text(result)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    print("=" * 100)
    print("ST-ELEVATION RULE ENGINE")
    print("Routes:")
    print("  GET  /stemi/rule-engine/health")
    print("  POST /stemi/rule-engine/analyze-x")
    print("  POST /stemi/rule-engine/analyze-file")
    print("=" * 100)
    uvicorn.run(app, host="127.0.0.1", port=8070)

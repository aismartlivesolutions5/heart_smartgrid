from __future__ import annotations

import json
import os
import re
from typing import Any

try:
    from groq import Groq  # type: ignore
except Exception:
    Groq = None

def _get_groq_model() -> str:
    return os.environ.get("GROQ_EXPLAIN_MODEL", "llama-3.3-70b-versatile")


def _clamp_text(s: str, max_len: int = 220) -> str:
    s = " ".join(str(s or "").split())
    if len(s) <= max_len:
        return s
    return s[: max_len - 3].rstrip() + "..."


def _safe_float(v: Any) -> float:
    try:
        return float(v)
    except Exception:
        return 0.0


def _sanitize_context(ctx: dict[str, Any]) -> dict[str, Any]:
    # Guardrail: keep only non-identifying clinical/system fields.
    allowed_keys = {
        "age",
        "gender",
        "pulse_bpm",
        "systolic_bp",
        "diastolic_bp",
        "spo2",
        "chest_pain",
        "dyspnea_class",
        "syncope",
        "decision_source",
        "effective_probable_stemi",
        "effective_stemi_probability",
        "journey_stage",
    }
    out: dict[str, Any] = {}
    for k, v in (ctx or {}).items():
        if k not in allowed_keys:
            continue
        if isinstance(v, str):
            cleaned = re.sub(r"\b[\w\.-]+@[\w\.-]+\.\w+\b", "[redacted_email]", v)
            cleaned = re.sub(r"\b\d{8,}\b", "[redacted_id]", cleaned)
            out[k] = _clamp_text(cleaned, 80)
        else:
            out[k] = v
    return out


def _top_signals(probabilities: dict[str, float], n: int = 2) -> list[str]:
    ranked = sorted(probabilities.items(), key=lambda x: _safe_float(x[1]), reverse=True)
    return [k for k, _ in ranked[:n]]


def _rule_based_explainability(
    probabilities: dict[str, float],
    predicted_positive_labels: dict[str, bool] | None = None,
    workflow_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    predicted_positive_labels = predicted_positive_labels or {}
    mi = _safe_float(probabilities.get("mi"))
    arr = _safe_float(probabilities.get("arrhythmia"))
    crit = _safe_float(probabilities.get("critical_rhythm_proxy"))
    hf = _safe_float(probabilities.get("heart_failure_pattern_proxy"))
    normal = _safe_float(probabilities.get("normal"))

    reasons: list[str] = []
    if mi >= 0.5 or predicted_positive_labels.get("mi"):
        reasons.append("ST-elevation-like myocardial infarction pattern probability is high.")
    if arr >= 0.5 or predicted_positive_labels.get("arrhythmia"):
        reasons.append("Irregular rhythm likelihood is elevated.")
    if crit >= 0.5 or predicted_positive_labels.get("critical_rhythm_proxy"):
        reasons.append("Critical rhythm proxy crossed emergency threshold.")
    if hf >= 0.5 or predicted_positive_labels.get("heart_failure_pattern_proxy"):
        reasons.append("Heart-failure-related ECG morphology probability is elevated.")
    if not reasons and normal >= 0.5:
        reasons.append("Normal pattern probability is dominant compared to abnormal classes.")
    if not reasons:
        reasons.append("Mixed ECG profile; no single dominant class exceeded threshold strongly.")

    steps: list[str] = []
    if crit >= 0.6 or mi >= 0.75:
        steps.extend(
            [
                "Escalate immediately to hub cardiologist for urgent review.",
                "Prepare reperfusion pathway and continuous monitoring.",
            ]
        )
    elif mi >= 0.5 or arr >= 0.5:
        steps.extend(
            [
                "Repeat ECG quickly and correlate with symptoms and vitals.",
                "Keep patient under continuous observation while workflow review proceeds.",
            ]
        )
    else:
        steps.append("Continue protocol-based monitoring and clinical reassessment.")

    top = _top_signals(probabilities, 2)
    confidence = max([_safe_float(v) for v in probabilities.values()] + [0.0])
    if confidence >= 0.85:
        conf_note = "High model confidence in top ECG pattern."
    elif confidence >= 0.6:
        conf_note = "Moderate model confidence; correlate with clinical context."
    else:
        conf_note = "Low model confidence; rely more on repeat ECG and clinical judgment."

    summary = " ".join(reasons[:2])
    return {
        "source": "rule_based",
        "clinical_summary": _clamp_text(summary, 220),
        "reasons": reasons[:4],
        "top_signals": top,
        "recommended_next_steps": steps[:3],
        "confidence_note": conf_note,
    }


def _coerce_llm_json(raw_text: str) -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except Exception:
        pass
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {}


def _validate_llm_output(candidate: dict[str, Any], fallback: dict[str, Any]) -> dict[str, Any]:
    # Guardrail: strict shape, bounded sizes, plain clinical language.
    def _list_text(v: Any, max_items: int) -> list[str]:
        if not isinstance(v, list):
            return []
        out: list[str] = []
        for item in v[:max_items]:
            s = _clamp_text(str(item), 180)
            if s:
                out.append(s)
        return out

    out = {
        "source": "groq_llm",
        "clinical_summary": _clamp_text(str(candidate.get("clinical_summary", "")), 220),
        "reasons": _list_text(candidate.get("reasons"), 4),
        "top_signals": _list_text(candidate.get("top_signals"), 2),
        "recommended_next_steps": _list_text(candidate.get("recommended_next_steps"), 3),
        "confidence_note": _clamp_text(str(candidate.get("confidence_note", "")), 180),
    }

    # Guardrail: never let explainability be empty.
    if not out["reasons"]:
        out["reasons"] = fallback["reasons"]
    if not out["top_signals"]:
        out["top_signals"] = fallback["top_signals"]
    if not out["clinical_summary"]:
        out["clinical_summary"] = fallback["clinical_summary"]
    if not out["recommended_next_steps"]:
        out["recommended_next_steps"] = fallback["recommended_next_steps"]
    if not out["confidence_note"]:
        out["confidence_note"] = fallback["confidence_note"]
    return out


def _build_prompt_payload(
    probabilities: dict[str, float],
    predicted_positive_labels: dict[str, bool],
    workflow_context: dict[str, Any] | None,
) -> dict[str, Any]:
    ctx = _sanitize_context(workflow_context or {})
    return {
        "probabilities": {k: round(_safe_float(v), 4) for k, v in probabilities.items()},
        "predicted_positive_labels": {k: bool(v) for k, v in predicted_positive_labels.items()},
        "workflow_context": ctx,
    }


def _call_groq_explainer(prompt_payload: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return {}, "missing_groq_api_key"
    if Groq is None:
        return {}, "groq_sdk_not_installed"

    system_msg = (
        "You are a cardiology AI explanation assistant. "
        "Return ONLY strict JSON. "
        "Do not include patient identifiers. "
        "Do not alter diagnosis labels or probabilities. "
        "Explain model output in concise clinical terms and suggest safe next steps."
    )
    user_msg = (
        "Generate explainability JSON with keys: "
        "clinical_summary (string), "
        "reasons (array of 2-4 strings), "
        "top_signals (array of exactly 2 label names), "
        "recommended_next_steps (array of 1-3 strings), "
        "confidence_note (string). "
        "Input: " + json.dumps(prompt_payload, ensure_ascii=True)
    )

    try:
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model=_get_groq_model(),
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.1,
            max_tokens=300,
        )
        content = ((response.choices[0].message.content) if response and response.choices else "") or ""
        parsed = _coerce_llm_json(content)
        if not parsed:
            return {}, "groq_empty_or_unparseable_content"
        return parsed, None
    except Exception as e:
        return {}, f"groq_sdk_error:{_clamp_text(str(e), 180)}"


def build_explainability(
    probabilities: dict[str, float],
    predicted_positive_labels: dict[str, bool] | None = None,
    workflow_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    predicted_positive_labels = predicted_positive_labels or {}
    fallback = _rule_based_explainability(
        probabilities=probabilities,
        predicted_positive_labels=predicted_positive_labels,
        workflow_context=workflow_context,
    )

    candidate, llm_error = _call_groq_explainer(
        _build_prompt_payload(
            probabilities=probabilities,
            predicted_positive_labels=predicted_positive_labels,
            workflow_context=workflow_context,
        )
    )
    if not candidate:
        fallback["llm_status"] = "fallback"
        fallback["fallback_reason"] = llm_error or "unknown_llm_failure"
        return fallback
    out = _validate_llm_output(candidate, fallback)
    out["llm_status"] = "success"
    out["fallback_reason"] = None
    return out

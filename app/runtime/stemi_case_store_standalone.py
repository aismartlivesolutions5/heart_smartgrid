from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ============================================================================
# Embedded rules engine so this file runs standalone
# ============================================================================

class DecisionCode(str, Enum):
    REPEAT_ECG_OBSERVE = "repeat_ecg_observe"
    DO_NOT_THROMBOLYSE_SPOKE = "do_not_thrombolyse_at_spoke"
    HUB_REVIEW_REQUIRED = "hub_review_required"
    ELIGIBLE_AFTER_HUB_APPROVAL = "eligible_after_hub_approval"
    TRANSFER_FOR_PRIMARY_PCI = "transfer_for_primary_pci"


class AbsoluteContraindication(str, Enum):
    PREVIOUS_INTRACRANIAL_HEMORRHAGE = "previous_intracranial_hemorrhage"
    STRUCTURAL_CEREBRAL_VASCULAR_LESION = "structural_cerebral_vascular_lesion"
    INTRACRANIAL_NEOPLASM = "intracranial_neoplasm"
    ISCHEMIC_STROKE_WITHIN_3_MONTHS_EXCEPT_ACUTE_4_5H = "ischemic_stroke_within_3_months_except_acute_4_5h"
    SUSPECTED_AORTIC_DISSECTION = "suspected_aortic_dissection"
    ACTIVE_BLEEDING_OR_BLEEDING_DIATHESIS = "active_bleeding_or_bleeding_diathesis"
    SIGNIFICANT_CLOSED_HEAD_OR_FACIAL_TRAUMA_WITHIN_3_MONTHS = "significant_closed_head_or_facial_trauma_within_3_months"
    INTRACRANIAL_OR_INTRASPINAL_SURGERY_WITHIN_2_MONTHS = "intracranial_or_intraspinal_surgery_within_2_months"
    SEVERE_UNCONTROLLED_HYPERTENSION_UNRESPONSIVE_TO_EMERGENCY_THERAPY = "severe_uncontrolled_hypertension_unresponsive_to_emergency_therapy"
    PRIOR_STREPTOKINASE_WITHIN_6_MONTHS = "prior_streptokinase_within_6_months"


class RelativeContraindication(str, Enum):
    PREGNANCY = "pregnancy"
    CURRENT_ANTICOAGULANT_USE = "current_anticoagulant_use"
    RECENT_INTERNAL_BLEEDING = "recent_internal_bleeding"
    PROLONGED_OR_TRAUMATIC_CPR = "prolonged_or_traumatic_cpr"
    MAJOR_SURGERY_OR_TRAUMA_RECENT = "major_surgery_or_trauma_recent"
    PRIOR_ISCHEMIC_STROKE_OLDER_THAN_3_MONTHS = "prior_ischemic_stroke_older_than_3_months"
    UNCONTROLLED_HYPERTENSION_RESPONSIVE_TO_THERAPY = "uncontrolled_hypertension_responsive_to_therapy"
    ADVANCED_LIVER_DISEASE_OR_BLEEDING_RISK = "advanced_liver_disease_or_bleeding_risk"


ABSOLUTE_LABELS = {
    AbsoluteContraindication.PREVIOUS_INTRACRANIAL_HEMORRHAGE: "Any previous intracranial hemorrhage",
    AbsoluteContraindication.STRUCTURAL_CEREBRAL_VASCULAR_LESION: "Known structural cerebral vascular lesion",
    AbsoluteContraindication.INTRACRANIAL_NEOPLASM: "Known malignant intracranial neoplasm",
    AbsoluteContraindication.ISCHEMIC_STROKE_WITHIN_3_MONTHS_EXCEPT_ACUTE_4_5H: "Ischemic stroke within 3 months except acute ischemic stroke within 4.5 hr",
    AbsoluteContraindication.SUSPECTED_AORTIC_DISSECTION: "Suspected aortic dissection",
    AbsoluteContraindication.ACTIVE_BLEEDING_OR_BLEEDING_DIATHESIS: "Active bleeding or bleeding diathesis",
    AbsoluteContraindication.SIGNIFICANT_CLOSED_HEAD_OR_FACIAL_TRAUMA_WITHIN_3_MONTHS: "Significant closed-head or facial trauma within 3 months",
    AbsoluteContraindication.INTRACRANIAL_OR_INTRASPINAL_SURGERY_WITHIN_2_MONTHS: "Intracranial or intraspinal surgery within 2 months",
    AbsoluteContraindication.SEVERE_UNCONTROLLED_HYPERTENSION_UNRESPONSIVE_TO_EMERGENCY_THERAPY: "Severe uncontrolled hypertension (unresponsive to emergency therapy)",
    AbsoluteContraindication.PRIOR_STREPTOKINASE_WITHIN_6_MONTHS: "For streptokinase, previous treatment within the previous 6 months",
}

RELATIVE_LABELS = {
    RelativeContraindication.PREGNANCY: "Pregnancy",
    RelativeContraindication.CURRENT_ANTICOAGULANT_USE: "Current anticoagulant use",
    RelativeContraindication.RECENT_INTERNAL_BLEEDING: "Recent internal bleeding",
    RelativeContraindication.PROLONGED_OR_TRAUMATIC_CPR: "Prolonged or traumatic CPR",
    RelativeContraindication.MAJOR_SURGERY_OR_TRAUMA_RECENT: "Recent major surgery or trauma",
    RelativeContraindication.PRIOR_ISCHEMIC_STROKE_OLDER_THAN_3_MONTHS: "Prior ischemic stroke older than 3 months",
    RelativeContraindication.UNCONTROLLED_HYPERTENSION_RESPONSIVE_TO_THERAPY: "Uncontrolled hypertension responsive to therapy",
    RelativeContraindication.ADVANCED_LIVER_DISEASE_OR_BLEEDING_RISK: "Advanced liver disease / elevated bleeding risk",
}


def _parse_dt(value: Any) -> Optional[datetime]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    raise TypeError(f"Unsupported datetime value: {value!r}")


def _enum_list(values: list[str] | None, enum_cls: type[Enum]) -> list[Enum]:
    out = []
    for v in values or []:
        out.append(enum_cls(v))
    return out


@dataclass(slots=True)
class CaseInput:
    case_id: str
    probable_stemi: bool
    stemi_probability: Optional[float] = None
    symptom_onset_time: Optional[datetime] = None
    ecg_time: Optional[datetime] = None
    stable: Optional[bool] = None
    chest_pain: str | None = None
    dyspnea_class: str | None = None
    syncope: str | None = None
    pulse_bpm: Optional[int] = None
    systolic_bp: Optional[int] = None
    diastolic_bp: Optional[int] = None
    spo2: Optional[int] = None
    ongoing_ischemia: bool = False
    hemodynamic_instability: bool = False
    primary_pci_available_within_target: bool = False
    absolute_contraindications: list[AbsoluteContraindication] = field(default_factory=list)
    relative_contraindications: list[RelativeContraindication] = field(default_factory=list)
    missing_critical_data: list[str] = field(default_factory=list)

    def symptom_to_ecg_minutes(self) -> Optional[int]:
        if self.symptom_onset_time is None or self.ecg_time is None:
            return None
        delta = self.ecg_time - self.symptom_onset_time
        return int(delta.total_seconds() // 60)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "CaseInput":
        return cls(
            case_id=str(payload["case_id"]),
            probable_stemi=bool(payload["probable_stemi"]),
            stemi_probability=payload.get("stemi_probability"),
            symptom_onset_time=_parse_dt(payload.get("symptom_onset_time")),
            ecg_time=_parse_dt(payload.get("ecg_time")),
            stable=payload.get("stable"),
            chest_pain=payload.get("chest_pain"),
            dyspnea_class=payload.get("dyspnea_class"),
            syncope=payload.get("syncope"),
            pulse_bpm=payload.get("pulse_bpm"),
            systolic_bp=payload.get("systolic_bp"),
            diastolic_bp=payload.get("diastolic_bp"),
            spo2=payload.get("spo2"),
            ongoing_ischemia=bool(payload.get("ongoing_ischemia", False)),
            hemodynamic_instability=bool(payload.get("hemodynamic_instability", False)),
            primary_pci_available_within_target=bool(payload.get("primary_pci_available_within_target", False)),
            absolute_contraindications=_enum_list(payload.get("absolute_contraindications"), AbsoluteContraindication),
            relative_contraindications=_enum_list(payload.get("relative_contraindications"), RelativeContraindication),
            missing_critical_data=list(payload.get("missing_critical_data", [])),
        )


@dataclass(slots=True)
class CaseDecision:
    decision_code: str
    headline: str
    reasons: list[str]
    action_items: list[str]
    symptom_to_ecg_minutes: Optional[int]
    has_absolute_ci: bool
    has_relative_ci: bool
    absolute_ci_labels: list[str]
    relative_ci_labels: list[str]
    within_routine_fibrinolysis_window: Optional[bool]


class STEMIWorkflowRules:
    @staticmethod
    def _is_yes(value: str | None) -> bool:
        if value is None:
            return False
        return str(value).strip().lower() in {"yes", "y", "true", "1", "present", "positive"}

    def evaluate(self, case: CaseInput) -> CaseDecision:
        reasons: list[str] = []
        actions: list[str] = []
        abs_labels = [ABSOLUTE_LABELS[x] for x in case.absolute_contraindications]
        rel_labels = [RELATIVE_LABELS[x] for x in case.relative_contraindications]
        has_abs = len(abs_labels) > 0
        has_rel = len(rel_labels) > 0
        sym_to_ecg = case.symptom_to_ecg_minutes()
        within_window = self._within_window(case)
        vital_alerts: list[str] = []
        if case.systolic_bp is not None and int(case.systolic_bp) < 90:
            vital_alerts.append("Systolic BP < 90 mmHg suggests possible shock.")
        if case.spo2 is not None and int(case.spo2) < 90:
            vital_alerts.append("SpO2 < 90% indicates oxygenation risk.")
        if case.pulse_bpm is not None and int(case.pulse_bpm) > 130:
            vital_alerts.append("Pulse > 130 bpm indicates severe tachycardia.")
        if case.pulse_bpm is not None and int(case.pulse_bpm) < 45:
            vital_alerts.append("Pulse < 45 bpm indicates severe bradycardia.")

        symptom_alerts: list[str] = []
        if self._is_yes(case.chest_pain):
            symptom_alerts.append("Chest pain reported.")
        if self._is_yes(case.dyspnea_class):
            symptom_alerts.append("Dyspnea reported.")
        if self._is_yes(case.syncope):
            symptom_alerts.append("Syncope reported.")

        unstable_signal = bool(case.hemodynamic_instability) or bool(vital_alerts)
        high_clinical_concern = unstable_signal or (
            self._is_yes(case.chest_pain) and (self._is_yes(case.dyspnea_class) or self._is_yes(case.syncope))
        )

        if case.missing_critical_data:
            reasons.append("Critical data missing: " + ", ".join(sorted(set(case.missing_critical_data))))
            actions.extend([
                "Repeat / confirm ECG and timestamps",
                "Complete contraindication checklist",
                "Escalate to hub if symptoms remain concerning",
            ])
            return CaseDecision(
                decision_code=DecisionCode.HUB_REVIEW_REQUIRED.value,
                headline="Incomplete data. Hub review required before thrombolysis decision.",
                reasons=reasons,
                action_items=actions,
                symptom_to_ecg_minutes=sym_to_ecg,
                has_absolute_ci=has_abs,
                has_relative_ci=has_rel,
                absolute_ci_labels=abs_labels,
                relative_ci_labels=rel_labels,
                within_routine_fibrinolysis_window=within_window,
            )

        if not case.probable_stemi:
            reasons.append("Case is not classified as probable STEMI.")
            reasons.extend(vital_alerts)
            reasons.extend(symptom_alerts)
            if high_clinical_concern:
                actions.extend(
                    [
                        "Urgent hub cardiologist review due to concerning symptoms/vitals",
                        "Repeat ECG immediately and monitor vitals continuously",
                    ]
                )
                return CaseDecision(
                    decision_code=DecisionCode.HUB_REVIEW_REQUIRED.value,
                    headline="Concerning symptoms/vitals detected. Urgent hub review required.",
                    reasons=reasons,
                    action_items=actions,
                    symptom_to_ecg_minutes=sym_to_ecg,
                    has_absolute_ci=has_abs,
                    has_relative_ci=has_rel,
                    absolute_ci_labels=abs_labels,
                    relative_ci_labels=rel_labels,
                    within_routine_fibrinolysis_window=within_window,
                )
            actions.extend(["Repeat ECG if symptoms persist", "Continue observation and ACS workup"])
            return CaseDecision(
                decision_code=DecisionCode.REPEAT_ECG_OBSERVE.value,
                headline="Repeat ECG / observe",
                reasons=reasons,
                action_items=actions,
                symptom_to_ecg_minutes=sym_to_ecg,
                has_absolute_ci=has_abs,
                has_relative_ci=has_rel,
                absolute_ci_labels=abs_labels,
                relative_ci_labels=rel_labels,
                within_routine_fibrinolysis_window=within_window,
            )

        if has_abs:
            reasons.append("Absolute contraindication present.")
            reasons.extend([f"Absolute CI: {label}" for label in abs_labels])
            actions.extend([
                "Do NOT thrombolyse at spoke",
                "Urgently notify hub / PCI-capable center",
                "Prepare transfer",
            ])
            return CaseDecision(
                decision_code=DecisionCode.DO_NOT_THROMBOLYSE_SPOKE.value,
                headline="Do NOT thrombolyse at spoke",
                reasons=reasons,
                action_items=actions,
                symptom_to_ecg_minutes=sym_to_ecg,
                has_absolute_ci=True,
                has_relative_ci=has_rel,
                absolute_ci_labels=abs_labels,
                relative_ci_labels=rel_labels,
                within_routine_fibrinolysis_window=within_window,
            )

        if within_window is False and not (case.ongoing_ischemia or unstable_signal):
            reasons.append("Outside routine fibrinolysis window and no ongoing instability flag.")
            actions.extend(["Hub review required", "Transfer for higher-level evaluation"])
            return CaseDecision(
                decision_code=DecisionCode.HUB_REVIEW_REQUIRED.value,
                headline="Outside routine fibrinolysis window. Hub review / transfer required.",
                reasons=reasons,
                action_items=actions,
                symptom_to_ecg_minutes=sym_to_ecg,
                has_absolute_ci=has_abs,
                has_relative_ci=has_rel,
                absolute_ci_labels=abs_labels,
                relative_ci_labels=rel_labels,
                within_routine_fibrinolysis_window=within_window,
            )

        if case.primary_pci_available_within_target:
            reasons.append("Primary PCI can be achieved within target time.")
            actions.extend(["Transfer for primary PCI", "Notify receiving cardiac center"])
            return CaseDecision(
                decision_code=DecisionCode.TRANSFER_FOR_PRIMARY_PCI.value,
                headline="Transfer for primary PCI",
                reasons=reasons,
                action_items=actions,
                symptom_to_ecg_minutes=sym_to_ecg,
                has_absolute_ci=has_abs,
                has_relative_ci=has_rel,
                absolute_ci_labels=abs_labels,
                relative_ci_labels=rel_labels,
                within_routine_fibrinolysis_window=within_window,
            )

        if has_rel:
            reasons.append("Relative contraindication present.")
            reasons.extend([f"Relative CI: {label}" for label in rel_labels])
            actions.extend([
                "Mandatory hub cardiologist review",
                "Do not administer thrombolysis until approval is documented",
            ])
            return CaseDecision(
                decision_code=DecisionCode.HUB_REVIEW_REQUIRED.value,
                headline="Relative contraindication present. Hub cardiologist decision mandatory.",
                reasons=reasons,
                action_items=actions,
                symptom_to_ecg_minutes=sym_to_ecg,
                has_absolute_ci=has_abs,
                has_relative_ci=True,
                absolute_ci_labels=abs_labels,
                relative_ci_labels=rel_labels,
                within_routine_fibrinolysis_window=within_window,
            )

        reasons.append("Probable STEMI with no absolute or relative contraindications captured.")
        reasons.extend(vital_alerts)
        reasons.extend(symptom_alerts)
        if within_window is True:
            reasons.append("Within routine fibrinolysis window.")
        elif within_window is None:
            reasons.append("Could not determine fibrinolysis window from timestamps.")
        actions.extend([
            "Send case to hub cardiologist for approval",
            "Proceed only if hub approval is documented",
            "Arrange downstream transfer pathway after lysis decision",
        ])
        return CaseDecision(
            decision_code=DecisionCode.ELIGIBLE_AFTER_HUB_APPROVAL.value,
            headline="Potential thrombolysis candidate, but only after hub cardiologist approval.",
            reasons=reasons,
            action_items=actions,
            symptom_to_ecg_minutes=sym_to_ecg,
            has_absolute_ci=has_abs,
            has_relative_ci=has_rel,
            absolute_ci_labels=abs_labels,
            relative_ci_labels=rel_labels,
            within_routine_fibrinolysis_window=within_window,
        )

    @staticmethod
    def _within_window(case: CaseInput) -> Optional[bool]:
        if case.symptom_onset_time is None or case.ecg_time is None:
            return None
        mins = case.symptom_to_ecg_minutes()
        if mins is None or mins < 0:
            return None
        return mins <= 12 * 60


# ============================================================================
# SQLite storage
# ============================================================================

@dataclass
class StoredCase:
    case_id: str
    probable_stemi: bool
    stemi_probability: float | None
    chest_pain: str | None
    dyspnea_class: str | None
    syncope: str | None
    symptom_onset_time: str | None
    ecg_time: str | None
    pulse_bpm: int | None
    systolic_bp: int | None
    diastolic_bp: int | None
    spo2: int | None
    primary_pci_available_within_target: bool
    absolute_contraindications: list[str]
    relative_contraindications: list[str]
    missing_critical_data: list[str]
    status: str
    created_at: str
    updated_at: str


@dataclass
class StoredEvaluation:
    evaluation_id: int
    case_id: str
    decision_code: str
    headline: str
    reasons: list[str]
    action_items: list[str]
    symptom_to_ecg_minutes: int | None
    has_absolute_ci: bool
    has_relative_ci: bool
    within_routine_fibrinolysis_window: bool | None
    raw_result_json: dict[str, Any]
    created_at: str


class STEMICaseStore:
    def __init__(self, db_path: str | Path = "stemi_cases.sqlite3") -> None:
        self.db_path = str(db_path)
        self.rules = STEMIWorkflowRules()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    case_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS evaluations (
                    evaluation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT NOT NULL,
                    decision_code TEXT NOT NULL,
                    headline TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(case_id) REFERENCES cases(case_id)
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_evaluations_case_id ON evaluations(case_id)")
            conn.commit()

    def create_case(self, case_input: CaseInput, *, status: str = "created") -> None:
        now = utc_now_iso()
        payload_json = self._case_input_to_json(case_input)
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO cases (case_id, payload_json, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (case_input.case_id, payload_json, status, now, now),
            )
            conn.commit()

    def upsert_case(self, case_input: CaseInput, *, status: str = "created") -> None:
        now = utc_now_iso()
        payload_json = self._case_input_to_json(case_input)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cases (case_id, payload_json, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(case_id) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (case_input.case_id, payload_json, status, now, now),
            )
            conn.commit()

    def get_case(self, case_id: str) -> StoredCase | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT case_id, payload_json, status, created_at, updated_at FROM cases WHERE case_id = ?",
                (case_id,),
            ).fetchone()
        if row is None:
            return None
        payload = json.loads(row["payload_json"])
        return StoredCase(
            case_id=row["case_id"],
            probable_stemi=bool(payload["probable_stemi"]),
            stemi_probability=payload.get("stemi_probability"),
            chest_pain=payload.get("chest_pain"),
            dyspnea_class=payload.get("dyspnea_class"),
            syncope=payload.get("syncope"),
            symptom_onset_time=payload.get("symptom_onset_time"),
            ecg_time=payload.get("ecg_time"),
            pulse_bpm=payload.get("pulse_bpm"),
            systolic_bp=payload.get("systolic_bp"),
            diastolic_bp=payload.get("diastolic_bp"),
            spo2=payload.get("spo2"),
            primary_pci_available_within_target=bool(payload["primary_pci_available_within_target"]),
            absolute_contraindications=list(payload.get("absolute_contraindications", [])),
            relative_contraindications=list(payload.get("relative_contraindications", [])),
            missing_critical_data=list(payload.get("missing_critical_data", [])),
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_cases(self, limit: int = 20) -> list[StoredCase]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT case_id, payload_json, status, created_at, updated_at FROM cases ORDER BY created_at DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        out: list[StoredCase] = []
        for row in rows:
            payload = json.loads(row["payload_json"])
            out.append(
                StoredCase(
                    case_id=row["case_id"],
                    probable_stemi=bool(payload["probable_stemi"]),
                    stemi_probability=payload.get("stemi_probability"),
                    chest_pain=payload.get("chest_pain"),
                    dyspnea_class=payload.get("dyspnea_class"),
                    syncope=payload.get("syncope"),
                    symptom_onset_time=payload.get("symptom_onset_time"),
                    ecg_time=payload.get("ecg_time"),
                    pulse_bpm=payload.get("pulse_bpm"),
                    systolic_bp=payload.get("systolic_bp"),
                    diastolic_bp=payload.get("diastolic_bp"),
                    spo2=payload.get("spo2"),
                    primary_pci_available_within_target=bool(payload["primary_pci_available_within_target"]),
                    absolute_contraindications=list(payload.get("absolute_contraindications", [])),
                    relative_contraindications=list(payload.get("relative_contraindications", [])),
                    missing_critical_data=list(payload.get("missing_critical_data", [])),
                    status=row["status"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
            )
        return out

    def save_evaluation(self, case_id: str, result: CaseDecision, *, status: str = "evaluated") -> int:
        now = utc_now_iso()
        result_json_text = json.dumps(asdict(result), ensure_ascii=False)
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO evaluations (case_id, decision_code, headline, result_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (case_id, result.decision_code, result.headline, result_json_text, now),
            )
            conn.execute("UPDATE cases SET status = ?, updated_at = ? WHERE case_id = ?", (status, now, case_id))
            conn.commit()
            return int(cursor.lastrowid)

    def get_latest_evaluation(self, case_id: str) -> StoredEvaluation | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT evaluation_id, case_id, decision_code, headline, result_json, created_at FROM evaluations WHERE case_id = ? ORDER BY evaluation_id DESC LIMIT 1",
                (case_id,),
            ).fetchone()
        if row is None:
            return None
        payload = json.loads(row["result_json"])
        return StoredEvaluation(
            evaluation_id=int(row["evaluation_id"]),
            case_id=row["case_id"],
            decision_code=row["decision_code"],
            headline=row["headline"],
            reasons=list(payload.get("reasons", [])),
            action_items=list(payload.get("action_items", [])),
            symptom_to_ecg_minutes=payload.get("symptom_to_ecg_minutes"),
            has_absolute_ci=bool(payload.get("has_absolute_ci", False)),
            has_relative_ci=bool(payload.get("has_relative_ci", False)),
            within_routine_fibrinolysis_window=payload.get("within_routine_fibrinolysis_window"),
            raw_result_json=payload,
            created_at=row["created_at"],
        )

    def get_case_timeline(self, case_id: str) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        case = self.get_case(case_id)
        if case:
            events.append(
                {
                    "event_type": "case_created",
                    "case_id": case.case_id,
                    "status": case.status,
                    "created_at": case.created_at,
                    "updated_at": case.updated_at,
                }
            )
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT evaluation_id, case_id, decision_code, headline, result_json, created_at FROM evaluations WHERE case_id = ? ORDER BY evaluation_id ASC",
                (case_id,),
            ).fetchall()
        for row in rows:
            result_json = json.loads(row["result_json"])
            events.append(
                {
                    "event_type": "evaluation_saved",
                    "evaluation_id": int(row["evaluation_id"]),
                    "case_id": row["case_id"],
                    "decision_code": row["decision_code"],
                    "headline": row["headline"],
                    "created_at": row["created_at"],
                    "result": result_json,
                }
            )
        return events

    @staticmethod
    def _case_input_to_json(case_input: CaseInput) -> str:
        payload = {
            "case_id": case_input.case_id,
            "probable_stemi": case_input.probable_stemi,
            "stemi_probability": case_input.stemi_probability,
            "chest_pain": case_input.chest_pain,
            "dyspnea_class": case_input.dyspnea_class,
            "syncope": case_input.syncope,
            "symptom_onset_time": case_input.symptom_onset_time.isoformat() if case_input.symptom_onset_time else None,
            "ecg_time": case_input.ecg_time.isoformat() if case_input.ecg_time else None,
            "pulse_bpm": case_input.pulse_bpm,
            "systolic_bp": case_input.systolic_bp,
            "diastolic_bp": case_input.diastolic_bp,
            "spo2": case_input.spo2,
            "ongoing_ischemia": case_input.ongoing_ischemia,
            "hemodynamic_instability": case_input.hemodynamic_instability,
            "primary_pci_available_within_target": case_input.primary_pci_available_within_target,
            "absolute_contraindications": [x.value for x in case_input.absolute_contraindications],
            "relative_contraindications": [x.value for x in case_input.relative_contraindications],
            "missing_critical_data": list(case_input.missing_critical_data or []),
        }
        return json.dumps(payload, ensure_ascii=False)

    def evaluate_and_save(self, case_input: CaseInput) -> dict[str, Any]:
        self.upsert_case(case_input, status="created")
        result = self.rules.evaluate(case_input)
        evaluation_id = self.save_evaluation(case_input.case_id, result, status="evaluated")
        stored_case = self.get_case(case_input.case_id)
        latest_eval = self.get_latest_evaluation(case_input.case_id)
        return {
            "evaluation_id": evaluation_id,
            "case": asdict(stored_case) if stored_case else None,
            "latest_evaluation": asdict(latest_eval) if latest_eval else None,
        }


def build_demo_case() -> CaseInput:
    return CaseInput(
        case_id="sqlite_demo_case",
        probable_stemi=True,
        stemi_probability=0.91,
        symptom_onset_time=datetime.fromisoformat("2026-04-09T09:05:00"),
        ecg_time=datetime.fromisoformat("2026-04-09T09:30:00"),
        pulse_bpm=102,
        systolic_bp=116,
        diastolic_bp=74,
        spo2=97,
        primary_pci_available_within_target=False,
        absolute_contraindications=[],
        relative_contraindications=[RelativeContraindication.CURRENT_ANTICOAGULANT_USE],
        missing_critical_data=[],
    )


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent
    db_path = base_dir / "stemi_cases.sqlite3"

    print("=" * 100)
    print("REAL SQLITE SELF-TEST START")
    print(f"DB PATH: {db_path}")

    store = STEMICaseStore(db_path=db_path)
    demo_case = build_demo_case()
    persisted = store.evaluate_and_save(demo_case)

    print("-" * 100)
    print("PERSISTED CASE SNAPSHOT")
    print(json.dumps(persisted, indent=2, ensure_ascii=False))

    print("-" * 100)
    print("CASE TIMELINE")
    timeline = store.get_case_timeline(demo_case.case_id)
    print(json.dumps(timeline, indent=2, ensure_ascii=False))

    print("=" * 100)
    print("REAL SQLITE SELF-TEST END")

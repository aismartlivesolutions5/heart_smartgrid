from pathlib import Path
import sys
import sqlite3
import json
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

db_path = get_db_path()
con = sqlite3.connect(db_path)
con.row_factory = sqlite3.Row

now = datetime.now(timezone.utc)

DEMO_CASES = [
    {
        "case_id": "DEMO_STEMI_HUB_001",
        "status": "evaluated",
        "patient_name": "Suresh Rao",
        "age": 62,
        "gender": "Male",
        "pulse_bpm": 108,
        "systolic_bp": 132,
        "diastolic_bp": 84,
        "spo2": 96,
        "chest_pain": "Yes",
        "dyspnea_class": "Yes",
        "stage": "awaiting_hub_review",
        "decision_code": "eligible_after_hub_approval",
        "headline": "Potential thrombolysis candidate, pending hub cardiologist approval.",
        "minutes_ago": 5
    },
    {
        "case_id": "DEMO_SPOKE_ACTION_001",
        "status": "hub_review_approved",
        "patient_name": "Lakshmi Devi",
        "age": 55,
        "gender": "Female",
        "pulse_bpm": 96,
        "systolic_bp": 124,
        "diastolic_bp": 78,
        "spo2": 98,
        "chest_pain": "Yes",
        "dyspnea_class": "No",
        "stage": "awaiting_spoke_action",
        "decision_code": "eligible_after_hub_approval",
        "headline": "Hub approved. Spoke team must complete final action.",
        "minutes_ago": 12
    },
    {
        "case_id": "DEMO_COMPLETED_001",
        "status": "final_action_thrombolysis_given",
        "patient_name": "Raju Kumar",
        "age": 58,
        "gender": "Male",
        "pulse_bpm": 106,
        "systolic_bp": 118,
        "diastolic_bp": 76,
        "spo2": 97,
        "chest_pain": "Yes",
        "dyspnea_class": "Yes",
        "stage": "completed_not_closed",
        "decision_code": "eligible_after_hub_approval",
        "headline": "Thrombolysis action completed. Closure pending.",
        "minutes_ago": 22
    },
    {
        "case_id": "DEMO_CLOSED_001",
        "status": "closed",
        "patient_name": "Anita Sharma",
        "age": 49,
        "gender": "Female",
        "pulse_bpm": 88,
        "systolic_bp": 122,
        "diastolic_bp": 80,
        "spo2": 99,
        "chest_pain": "No",
        "dyspnea_class": "No",
        "stage": "closed",
        "decision_code": "repeat_ecg_observe",
        "headline": "Case closed after observation and repeat ECG review.",
        "minutes_ago": 35
    }
]

def table_info(table):
    return con.execute(f"PRAGMA table_info({table})").fetchall()

def has_table(table):
    row = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,)
    ).fetchone()
    return row is not None

def columns(table):
    return [r["name"] for r in table_info(table)]

def default_value(table, col):
    c = col.lower()

    if c == "case_id":
        return "DEMO_UNKNOWN"
    if c == "reviewer_name":
        return "Demo Hub Cardiologist"
    if c == "reviewer_role":
        return "Cardiologist"
    if c in ("reviewer_id", "user_id", "doctor_id"):
        return "demo_user"
    if c in ("hub_decision", "decision", "decision_code", "review_decision"):
        return "approve_thrombolysis"
    if c in ("status", "review_status"):
        return "completed"
    if c in ("notes", "review_notes", "comments"):
        return "Demo workflow seed record"
    if c in ("reviewed_at", "created_at", "updated_at", "performed_at", "closed_at"):
        return datetime.now(timezone.utc).isoformat()
    if c == "action_code":
        return "thrombolysis_given_after_hub_approval"
    if c == "action_label":
        return "Thrombolysis given after hub approval"
    if c == "performed_by":
        return "Demo Spoke Team"
    if c.endswith("_json"):
        return "{}"
    if c.startswith("is_") or c.startswith("has_"):
        return 0

    return "demo"

def insert_dynamic(table, data):
    if not has_table(table):
        print(f"Skipped {table}: table missing")
        return

    info = table_info(table)
    cols = [r["name"] for r in info]
    usable = {k: v for k, v in data.items() if k in cols}

    for r in info:
        col = r["name"]
        required = bool(r["notnull"])
        pk = bool(r["pk"])
        has_default = r["dflt_value"] is not None

        if required and not pk and not has_default and col not in usable:
            usable[col] = default_value(table, col)

    if not usable:
        print(f"Skipped {table}: no matching columns")
        return

    sql = f"INSERT INTO {table} ({', '.join(usable.keys())}) VALUES ({', '.join(['?'] * len(usable))})"
    con.execute(sql, list(usable.values()))

def delete_case_everywhere(case_id):
    for table in ["final_actions", "hub_reviews", "evaluations", "cases"]:
        if has_table(table):
            try:
                con.execute(f"DELETE FROM {table} WHERE case_id = ?", (case_id,))
            except Exception as e:
                print(f"Delete skipped {table} for {case_id}: {e}")

for c in DEMO_CASES:
    case_id = c["case_id"]
    delete_case_everywhere(case_id)

    updated_at = now - timedelta(minutes=c["minutes_ago"])
    created_at = updated_at - timedelta(minutes=2)

    symptom_onset = updated_at - timedelta(minutes=28)
    ecg_time = updated_at - timedelta(minutes=5)
    incident_time = updated_at - timedelta(minutes=35)

    payload = {
        "case_id": case_id,
        "patient_name": c["patient_name"],
        "age": c["age"],
        "gender": c["gender"],
        "pulse_bpm": c["pulse_bpm"],
        "systolic_bp": c["systolic_bp"],
        "diastolic_bp": c["diastolic_bp"],
        "spo2": c["spo2"],
        "chest_pain": c["chest_pain"],
        "dyspnea_class": c["dyspnea_class"],
        "syncope": "No",
        "symptom_onset_time": symptom_onset.strftime("%Y-%m-%dT%H:%M"),
        "ecg_time": ecg_time.strftime("%Y-%m-%dT%H:%M"),
        "incident_time": incident_time.strftime("%Y-%m-%dT%H:%M"),
        "primary_pci_available_within_target": False,
        "absolute_contraindications": [],
        "relative_contraindications": [],
        "missing_critical_data": [],
        "finding_in_ecg": "Demo ST-elevation pattern for workflow display",
        "other_findings": "Seeded dashboard patient until live real data is available",
        "decision_source": "demo_seed_data",
        "effective_probable_stemi": c["decision_code"] == "eligible_after_hub_approval",
        "effective_stemi_probability": 0.91 if c["decision_code"] == "eligible_after_hub_approval" else 0.42
    }

    insert_dynamic("cases", {
        "case_id": case_id,
        "status": c["status"],
        "created_at": created_at.isoformat(),
        "updated_at": updated_at.isoformat(),
        "payload_json": json.dumps(payload)
    })

    result = {
        "decision_code": c["decision_code"],
        "headline": c["headline"],
        "reasons": [
            "Seeded demo case for dashboard visibility.",
            "Patient vitals and timing metadata are available for workflow validation."
        ],
        "action_items": [
            "Review patient details",
            "Proceed based on workflow stage",
            "Replace seeded data with live data when available"
        ],
        "symptom_to_ecg_minutes": 23,
        "has_absolute_ci": False,
        "has_relative_ci": False,
        "absolute_ci_labels": [],
        "relative_ci_labels": [],
        "within_routine_fibrinolysis_window": True
    }

    insert_dynamic("evaluations", {
        "case_id": case_id,
        "decision_code": c["decision_code"],
        "headline": c["headline"],
        "result_json": json.dumps(result),
        "result": json.dumps(result),
        "created_at": updated_at.isoformat()
    })

    if c["stage"] in ("awaiting_spoke_action", "completed_not_closed", "closed"):
        insert_dynamic("hub_reviews", {
            "case_id": case_id,
            "reviewer_name": "Demo Hub Cardiologist",
            "reviewer_role": "Cardiologist",
            "reviewer_id": "demo_hub_user",
            "hub_decision": "approve_thrombolysis",
            "decision": "approve_thrombolysis",
            "decision_code": "approve_thrombolysis",
            "review_status": "completed",
            "notes": "Demo hub review approval",
            "review_notes": "Demo hub review approval",
            "reviewed_at": (updated_at + timedelta(minutes=1)).isoformat(),
            "created_at": (updated_at + timedelta(minutes=1)).isoformat(),
            "updated_at": (updated_at + timedelta(minutes=1)).isoformat()
        })

    if c["stage"] in ("completed_not_closed", "closed"):
        insert_dynamic("final_actions", {
            "case_id": case_id,
            "action_code": "thrombolysis_given_after_hub_approval",
            "action_label": "Thrombolysis given after hub approval",
            "performed_by": "Demo Spoke Team",
            "performed_at": (updated_at + timedelta(minutes=2)).isoformat(),
            "notes": "Demo final action",
            "created_at": (updated_at + timedelta(minutes=2)).isoformat(),
            "updated_at": (updated_at + timedelta(minutes=2)).isoformat()
        })

con.commit()
con.close()

print("Demo dashboard cases inserted successfully.")
print("DB path:", db_path)
for c in DEMO_CASES:
    print("-", c["case_id"], "|", c["patient_name"], "|", c["stage"])

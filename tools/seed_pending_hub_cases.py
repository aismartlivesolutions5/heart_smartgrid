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

PENDING_HUB_CASES = [
    {
        "case_id": "PENDING_HUB_001",
        "patient_name": "Suresh Rao",
        "age": 62,
        "gender": "Male",
        "pulse_bpm": 108,
        "systolic_bp": 132,
        "diastolic_bp": 84,
        "spo2": 96,
        "chest_pain": "Yes",
        "dyspnea_class": "Yes",
        "syncope": "No",
        "finding_in_ecg": "Anterior wall ST elevation pattern",
        "other_findings": "Sweating and central chest pain",
        "minutes_ago": 4,
    },
    {
        "case_id": "PENDING_HUB_002",
        "patient_name": "Lakshmi Devi",
        "age": 55,
        "gender": "Female",
        "pulse_bpm": 98,
        "systolic_bp": 126,
        "diastolic_bp": 80,
        "spo2": 97,
        "chest_pain": "Yes",
        "dyspnea_class": "No",
        "syncope": "No",
        "finding_in_ecg": "Inferior wall ST elevation suspected",
        "other_findings": "Nausea with radiating chest discomfort",
        "minutes_ago": 9,
    },
    {
        "case_id": "PENDING_HUB_003",
        "patient_name": "Ravi Kumar",
        "age": 64,
        "gender": "Male",
        "pulse_bpm": 112,
        "systolic_bp": 140,
        "diastolic_bp": 88,
        "spo2": 95,
        "chest_pain": "Yes",
        "dyspnea_class": "Yes",
        "syncope": "No",
        "finding_in_ecg": "ST elevation-like ECG pattern",
        "other_findings": "High-risk STEMI triage case",
        "minutes_ago": 13,
    },
    {
        "case_id": "PENDING_HUB_004",
        "patient_name": "Anita Sharma",
        "age": 49,
        "gender": "Female",
        "pulse_bpm": 92,
        "systolic_bp": 118,
        "diastolic_bp": 76,
        "spo2": 99,
        "chest_pain": "Yes",
        "dyspnea_class": "No",
        "syncope": "No",
        "finding_in_ecg": "Borderline ST elevation requiring hub confirmation",
        "other_findings": "Stable vitals, needs cardiologist review",
        "minutes_ago": 18,
    },
]

def has_table(table):
    row = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,)
    ).fetchone()
    return row is not None

def table_info(table):
    return con.execute(f"PRAGMA table_info({table})").fetchall()

def default_value(col):
    c = col.lower()

    if c == "case_id":
        return "PENDING_UNKNOWN"
    if c in ("decision_code", "decision"):
        return "eligible_after_hub_approval"
    if c == "headline":
        return "Potential thrombolysis candidate after hub approval"
    if c in ("created_at", "updated_at"):
        return datetime.now(timezone.utc).isoformat()
    if c.endswith("_json") or c in ("result", "result_json"):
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
            usable[col] = default_value(col)

    sql = f"INSERT INTO {table} ({', '.join(usable.keys())}) VALUES ({', '.join(['?'] * len(usable))})"
    con.execute(sql, list(usable.values()))

def delete_existing_case(case_id):
    # Important: remove old versions of the same demo case.
    for table in ["final_actions", "hub_reviews", "evaluations", "cases"]:
        if has_table(table):
            try:
                con.execute(f"DELETE FROM {table} WHERE case_id = ?", (case_id,))
            except Exception as e:
                print(f"Delete skipped from {table}: {case_id} -> {e}")

for item in PENDING_HUB_CASES:
    case_id = item["case_id"]
    delete_existing_case(case_id)

    updated_at = now - timedelta(minutes=item["minutes_ago"])
    created_at = updated_at - timedelta(minutes=2)

    symptom_onset = updated_at - timedelta(minutes=35)
    ecg_time = updated_at - timedelta(minutes=8)
    incident_time = updated_at - timedelta(minutes=42)

    payload = {
        "case_id": case_id,
        "patient_name": item["patient_name"],
        "age": item["age"],
        "gender": item["gender"],
        "pulse_bpm": item["pulse_bpm"],
        "systolic_bp": item["systolic_bp"],
        "diastolic_bp": item["diastolic_bp"],
        "spo2": item["spo2"],
        "chest_pain": item["chest_pain"],
        "dyspnea_class": item["dyspnea_class"],
        "syncope": item["syncope"],
        "finding_in_ecg": item["finding_in_ecg"],
        "other_findings": item["other_findings"],
        "symptom_onset_time": symptom_onset.strftime("%Y-%m-%dT%H:%M"),
        "ecg_time": ecg_time.strftime("%Y-%m-%dT%H:%M"),
        "incident_time": incident_time.strftime("%Y-%m-%dT%H:%M"),
        "primary_pci_available_within_target": False,
        "absolute_contraindications": [],
        "relative_contraindications": [],
        "missing_critical_data": [],
        "decision_source": "pending_hub_seed_data",
        "effective_probable_stemi": True,
        "effective_stemi_probability": 0.91,
    }

    result = {
        "decision_code": "eligible_after_hub_approval",
        "headline": "Potential thrombolysis candidate, pending hub cardiologist approval.",
        "reasons": [
            "Probable STEMI pattern requires hub cardiologist confirmation.",
            "No absolute or relative contraindications captured in seeded case.",
            "Case is intentionally kept pending for Hub Review Desk testing."
        ],
        "action_items": [
            "Send to hub cardiologist for approval.",
            "Proceed only after hub review is documented.",
            "Prepare downstream transfer or lysis pathway."
        ],
        "symptom_to_ecg_minutes": 27,
        "has_absolute_ci": False,
        "has_relative_ci": False,
        "absolute_ci_labels": [],
        "relative_ci_labels": [],
        "within_routine_fibrinolysis_window": True,
    }

    insert_dynamic("cases", {
        "case_id": case_id,
        "status": "evaluated",
        "created_at": created_at.isoformat(),
        "updated_at": updated_at.isoformat(),
        "payload_json": json.dumps(payload),
    })

    insert_dynamic("evaluations", {
        "case_id": case_id,
        "decision_code": "eligible_after_hub_approval",
        "headline": "Potential thrombolysis candidate, pending hub cardiologist approval.",
        "result_json": json.dumps(result),
        "result": json.dumps(result),
        "created_at": updated_at.isoformat(),
        "updated_at": updated_at.isoformat(),
    })

con.commit()
con.close()

print("Pending hub-review cases inserted successfully.")
print("DB path:", db_path)
for item in PENDING_HUB_CASES:
    print("-", item["case_id"], "|", item["patient_name"])

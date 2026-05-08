from pathlib import Path
import sys
import sqlite3
import json
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

con = sqlite3.connect(get_db_path())
con.row_factory = sqlite3.Row

now = datetime.now(timezone.utc)

cases = [
    ("PENDING_HUB_001", "Suresh Rao", 62, "Male", 108, 132, 84, 96, "Anterior wall ST elevation suspected", 4),
    ("PENDING_HUB_002", "Lakshmi Devi", 55, "Female", 98, 126, 80, 97, "Inferior wall ST elevation suspected", 9),
    ("PENDING_HUB_003", "Ravi Kumar", 64, "Male", 112, 140, 88, 95, "High-risk STEMI triage ECG pattern", 13),
    ("PENDING_HUB_004", "Anita Sharma", 49, "Female", 92, 118, 76, 99, "Borderline ST elevation requiring hub confirmation", 18),
]

def has_table(table):
    return con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,)
    ).fetchone() is not None

def table_info(table):
    return con.execute(f"PRAGMA table_info({table})").fetchall()

def default_value(col):
    c = col.lower()
    if c == "case_id":
        return "PENDING_UNKNOWN"
    if c in ["decision_code", "decision"]:
        return "eligible_after_hub_approval"
    if c == "headline":
        return "Potential thrombolysis candidate, pending hub cardiologist approval."
    if c in ["created_at", "updated_at"]:
        return datetime.now(timezone.utc).isoformat()
    if c in ["result", "result_json"] or c.endswith("_json"):
        return "{}"
    if c.startswith("is_") or c.startswith("has_"):
        return 0
    return "demo"

def insert_dynamic(table, data):
    if not has_table(table):
        print("Skipped missing table:", table)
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

for case_id, name, age, gender, pulse, sbp, dbp, spo2, ecg_note, mins in cases:
    for table in ["final_actions", "hub_reviews", "evaluations", "cases"]:
        if has_table(table):
            try:
                con.execute(f"DELETE FROM {table} WHERE case_id=?", (case_id,))
            except Exception:
                pass

    updated = now - timedelta(minutes=mins)
    created = updated - timedelta(minutes=2)
    symptom = updated - timedelta(minutes=35)
    ecg_time = updated - timedelta(minutes=8)
    incident = updated - timedelta(minutes=42)

    payload = {
        "case_id": case_id,
        "patient_name": name,
        "age": age,
        "gender": gender,
        "pulse_bpm": pulse,
        "systolic_bp": sbp,
        "diastolic_bp": dbp,
        "spo2": spo2,
        "chest_pain": "Yes",
        "dyspnea_class": "Yes",
        "syncope": "No",
        "finding_in_ecg": ecg_note,
        "other_findings": "Seeded pending case for Hub Review Desk",
        "symptom_onset_time": symptom.strftime("%Y-%m-%dT%H:%M"),
        "ecg_time": ecg_time.strftime("%Y-%m-%dT%H:%M"),
        "incident_time": incident.strftime("%Y-%m-%dT%H:%M"),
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
            "No contraindications captured in seeded case.",
            "Case intentionally kept pending for Hub Review Desk testing."
        ],
        "action_items": [
            "Send to hub cardiologist for approval.",
            "Proceed only after hub review is documented.",
            "Prepare downstream transfer or lysis pathway."
        ],
        "symptom_to_ecg_minutes": 27,
        "within_routine_fibrinolysis_window": True,
        "has_absolute_ci": False,
        "has_relative_ci": False,
    }

    insert_dynamic("cases", {
        "case_id": case_id,
        "status": "evaluated",
        "created_at": created.isoformat(),
        "updated_at": updated.isoformat(),
        "payload_json": json.dumps(payload),
    })

    insert_dynamic("evaluations", {
        "case_id": case_id,
        "decision_code": "eligible_after_hub_approval",
        "headline": "Potential thrombolysis candidate, pending hub cardiologist approval.",
        "result_json": json.dumps(result),
        "result": json.dumps(result),
        "created_at": updated.isoformat(),
        "updated_at": updated.isoformat(),
    })

con.commit()
con.close()

print("Inserted pending hub cases:")
for x in cases:
    print("-", x[0], "|", x[1])

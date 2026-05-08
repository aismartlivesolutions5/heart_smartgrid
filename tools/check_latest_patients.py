from pathlib import Path
import sys
import sqlite3
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

con = sqlite3.connect(get_db_path())
con.row_factory = sqlite3.Row

rows = con.execute("""
SELECT case_id, status, created_at, updated_at, payload_json
FROM cases
ORDER BY updated_at DESC
LIMIT 8
""").fetchall()

for r in rows:
    payload = json.loads(r["payload_json"] or "{}")
    print({
        "case_id": r["case_id"],
        "status": r["status"],
        "patient_name": payload.get("patient_name"),
        "age": payload.get("age"),
        "gender": payload.get("gender"),
        "pulse": payload.get("pulse_bpm"),
        "spo2": payload.get("spo2"),
        "updated_at": r["updated_at"]
    })

con.close()

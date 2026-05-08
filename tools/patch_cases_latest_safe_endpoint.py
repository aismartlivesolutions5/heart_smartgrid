from pathlib import Path

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

endpoint = r'''
# ---------------------------------------------------------------------
# Latest patient cases endpoint
# Non-conflicting path. Do NOT use /cases/latest because /cases/{case_id}
# can capture "latest" as a case_id depending on route order.
# ---------------------------------------------------------------------
@app.get("/cases-latest")
def latest_patient_cases_safe(limit: int = 20):
    import sqlite3
    import json
    from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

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
'''

if '@app.get("/cases-latest")' not in text:
    text += "\n\n" + endpoint + "\n"
    p.write_text(text, encoding="utf-8")
    print("Added /cases-latest endpoint.")
else:
    print("/cases-latest already exists.")

from pathlib import Path
import re

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

text = re.sub(
    r"# ===== HUB_PENDING_CASES_ENDPOINT_START =====.*?# ===== HUB_PENDING_CASES_ENDPOINT_END =====",
    "",
    text,
    flags=re.S
)

endpoint = r'''
# ===== HUB_PENDING_CASES_ENDPOINT_START =====
@app.get("/hub-pending-cases")
def hub_pending_cases(limit: int = 50):
    import sqlite3
    import json
    from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

    limit = max(1, min(int(limit or 50), 200))

    con = sqlite3.connect(get_db_path())
    con.row_factory = sqlite3.Row

    def has_table(table):
        row = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,)
        ).fetchone()
        return row is not None

    def table_columns(table):
        if not has_table(table):
            return []
        return [r["name"] for r in con.execute(f"PRAGMA table_info({table})").fetchall()]

    def has_hub_review(case_id):
        if not has_table("hub_reviews"):
            return False
        try:
            row = con.execute(
                "SELECT 1 FROM hub_reviews WHERE case_id=? LIMIT 1",
                (case_id,)
            ).fetchone()
            return row is not None
        except Exception:
            return False

    def latest_eval(case_id):
        if not has_table("evaluations"):
            return {}

        cols = table_columns("evaluations")
        order_col = "created_at" if "created_at" in cols else ("id" if "id" in cols else "rowid")

        try:
            r = con.execute(
                f"SELECT * FROM evaluations WHERE case_id=? ORDER BY {order_col} DESC LIMIT 1",
                (case_id,)
            ).fetchone()
        except Exception:
            return {}

        if not r:
            return {}

        d = dict(r)
        result = {}

        for key in ["result_json", "result"]:
            if key in d and d.get(key):
                try:
                    result = json.loads(d.get(key) or "{}")
                    break
                except Exception:
                    pass

        return {
            "decision_code": d.get("decision_code") or result.get("decision_code"),
            "headline": d.get("headline") or result.get("headline"),
            "result": result,
        }

    rows = con.execute("""
        SELECT case_id, status, created_at, updated_at, payload_json
        FROM cases
        ORDER BY updated_at DESC
        LIMIT 500
    """).fetchall()

    items = []

    for r in rows:
        case_id = r["case_id"]
        status = r["status"]

        try:
            payload = json.loads(r["payload_json"] or "{}")
        except Exception:
            payload = {}

        patient_name = str(payload.get("patient_name") or "").strip()

        # Hide garbage emergency demo rows with no real patient name.
        if not patient_name or patient_name.lower() in ["null", "none", "n/a", "na", "unnamed patient"]:
            continue

        pending_status = str(status or "").lower() in [
            "evaluated",
            "pending_hub_review",
            "awaiting_hub_review"
        ]

        # Include explicit seeded pending cases and evaluated cases without a hub review.
        is_pending_hub = (
            case_id.startswith("PENDING_HUB_")
            or case_id.startswith("DEMO_STEMI_HUB_")
            or (pending_status and not has_hub_review(case_id))
        )

        if not is_pending_hub:
            continue

        ev = latest_eval(case_id)

        items.append({
            "case_id": case_id,
            "status": status,
            "journey_stage": "awaiting_hub_review",
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "payload": payload,
            "patient_name": patient_name,
            "age": payload.get("age"),
            "gender": payload.get("gender"),
            "pulse_bpm": payload.get("pulse_bpm"),
            "systolic_bp": payload.get("systolic_bp"),
            "diastolic_bp": payload.get("diastolic_bp"),
            "spo2": payload.get("spo2"),
            "chest_pain": payload.get("chest_pain"),
            "latest_evaluation": ev,
            "latest_decision_code": ev.get("decision_code") or payload.get("decision_code") or "eligible_after_hub_approval",
        })

        if len(items) >= limit:
            break

    con.close()
    return {"count": len(items), "items": items}
# ===== HUB_PENDING_CASES_ENDPOINT_END =====
'''

text += "\n\n" + endpoint + "\n"
p.write_text(text, encoding="utf-8")
print("Added direct /hub-pending-cases endpoint.")

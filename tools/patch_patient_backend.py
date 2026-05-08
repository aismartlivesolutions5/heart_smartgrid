from pathlib import Path
import re

# ---------------------------------------------------------
# 1) Patch stemi_ecg_multilabel_integrated_api.py
# ---------------------------------------------------------
p = Path("app/runtime/stemi_ecg_multilabel_integrated_api.py")
text = p.read_text(encoding="utf-8")

# Add patient_name to EvaluateRequest
if "patient_name: str | None = None" not in text:
    text = text.replace(
        'class EvaluateRequest(BaseModel):\n    case_id: str = Field(..., min_length=1)',
        'class EvaluateRequest(BaseModel):\n    case_id: str = Field(..., min_length=1)\n    patient_name: str | None = None'
    )

# Replace _patch_case_payload(req.case_id, patch) with full request metadata + model patch
old = "_patch_case_payload(req.case_id, patch)"
new = """patient_metadata_patch = req.model_dump()
        patient_metadata_patch.update(patch)
        _patch_case_payload(req.case_id, patient_metadata_patch)"""

if old in text:
    text = text.replace(old, new)

p.write_text(text, encoding="utf-8")
print("Patched patient_name support in integrated API.")


# ---------------------------------------------------------
# 2) Patch stemi_case_journey_api.py
# Queue items should include payload + latest evaluation.
# ---------------------------------------------------------
p = Path("app/runtime/stemi_case_journey_api.py")
text = p.read_text(encoding="utf-8")

old_block = '''out.append(
                {
                    "case_id": journey["case"]["case_id"],
                    "status": journey["case"]["status"],
                    "journey_stage": journey["journey_stage"],
                    "created_at": journey["case"]["created_at"],
                    "updated_at": journey["case"]["updated_at"],
                    "latest_decision_code": None
                    if journey["latest_evaluation"] is None
                    else journey["latest_evaluation"]["decision_code"],
                }
            )'''

new_block = '''out.append(
                {
                    "case_id": journey["case"]["case_id"],
                    "status": journey["case"]["status"],
                    "journey_stage": journey["journey_stage"],
                    "created_at": journey["case"]["created_at"],
                    "updated_at": journey["case"]["updated_at"],
                    "payload": journey["case"].get("payload", {}),
                    "latest_evaluation": journey.get("latest_evaluation"),
                    "latest_decision_code": None
                    if journey["latest_evaluation"] is None
                    else journey["latest_evaluation"]["decision_code"],
                }
            )'''

if old_block in text:
    text = text.replace(old_block, new_block)
else:
    print("Journey queue block not found exactly. Skipping exact replacement.")

p.write_text(text, encoding="utf-8")
print("Patched queue items to include patient payload.")


# ---------------------------------------------------------
# 3) Patch stemi_hub_review_api.py
# Pending hub cases should include c.payload_json.
# ---------------------------------------------------------
p = Path("app/runtime/stemi_hub_review_api.py")
text = p.read_text(encoding="utf-8")

# Add c.payload_json in SELECT
if "c.payload_json," not in text:
    text = text.replace(
        """SELECT
                    c.case_id,
                    c.status,""",
        """SELECT
                    c.case_id,
                    c.payload_json,
                    c.status,"""
    )

# Add payload to pending case item
if '"payload": json.loads(row["payload_json"]),' not in text:
    text = text.replace(
        '''{
                    "case_id": row["case_id"],
                    "status": row["status"],''',
        '''{
                    "case_id": row["case_id"],
                    "payload": json.loads(row["payload_json"]),
                    "status": row["status"],'''
    )

p.write_text(text, encoding="utf-8")
print("Patched hub pending cases to include patient payload.")

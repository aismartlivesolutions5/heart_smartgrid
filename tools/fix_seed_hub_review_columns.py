from pathlib import Path

p = Path("tools/seed_demo_dashboard_cases.py")
text = p.read_text(encoding="utf-8")

text = text.replace(
    '"reviewed_by": "Demo Hub Cardiologist",',
    '"reviewed_by": "Demo Hub Cardiologist",\n            "reviewer_name": "Demo Hub Cardiologist",'
)

text = text.replace(
    '"hub_decision": "approve_thrombolysis",',
    '"hub_decision": "approve_thrombolysis",\n            "decision_code": "approve_thrombolysis",'
)

p.write_text(text, encoding="utf-8")
print("Patched hub_reviews seed columns: reviewer_name + decision_code")

from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_api.py")
text = p.read_text(encoding="utf-8")

old = '''def get_journey_store() -> CaseJourneyStore:
    return CaseJourneyStore(db_path=get_db_path())
'''

new = '''def get_journey_store() -> CaseJourneyStore:
    # Ensure all workflow tables exist before dashboard queue/journey reads.
    get_case_store()
    get_hub_store()
    get_final_store()
    return CaseJourneyStore(db_path=get_db_path())
'''

if old in text:
    text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print("Patched get_journey_store()")
else:
    print("Exact get_journey_store() block not found. Showing matching lines:")
    for i, line in enumerate(text.splitlines(), start=1):
        if "def get_journey_store" in line or "CaseJourneyStore" in line:
            print(i, line)

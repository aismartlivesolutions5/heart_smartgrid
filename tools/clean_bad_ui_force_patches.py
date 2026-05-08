from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

patterns = [
    r"<script>\s*/\*\s*PATIENT_NAME_FORCE_PATCH_START\s*\*/.*?/\*\s*PATIENT_NAME_FORCE_PATCH_END\s*\*/\s*</script>",
    r"<script>\s*/\*\s*FINAL_PATIENT_DASHBOARD_FORCE_PATCH_START\s*\*/.*?/\*\s*FINAL_PATIENT_DASHBOARD_FORCE_PATCH_END\s*\*/\s*</script>",
    r"<script>\s*\(function\(\)\{\s*function safeEsc\(s\).*?renderPatientDisplayCardV2.*?</script>",
    r"<script>\s*\(function\(\)\{\s*function htmlEsc\(s\).*?renderPatientCardNameFirst.*?</script>",
]

removed = 0
for pat in patterns:
    new_text, n = re.subn(pat, "", text, flags=re.S)
    text = new_text
    removed += n

p.write_text(text, encoding="utf-8")
print("Removed old force UI patches:", removed)

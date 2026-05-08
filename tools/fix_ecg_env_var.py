from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_api.py")
text = p.read_text(encoding="utf-8")

text = text.replace(
    'os.environ.get("ECG_MULTILABEL_MODEL_PATH", str(DEFAULT_ECG_MULTILABEL_MODEL_PATH))',
    'os.environ.get("ECG_CNN_MODEL_PATH", str(DEFAULT_ECG_MULTILABEL_MODEL_PATH))'
)

p.write_text(text, encoding="utf-8")
print("Updated ECG model env var name to ECG_CNN_MODEL_PATH")

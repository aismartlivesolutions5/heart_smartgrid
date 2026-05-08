from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_api.py")
text = p.read_text(encoding="utf-8")

# Ensure config import includes ECG_CNN_MODEL_PATH
if "ECG_CNN_MODEL_PATH" not in text:
    if "from app.core.config import" in text:
        text = re.sub(
            r"from app\.core\.config import ([^\n]+)",
            lambda m: "from app.core.config import " + m.group(1).strip() + ", ECG_CNN_MODEL_PATH",
            text,
            count=1
        )
    else:
        lines = text.splitlines()
        insert_at = 0
        for i, line in enumerate(lines):
            if line.startswith("import ") or line.startswith("from "):
                insert_at = i + 1
        lines.insert(insert_at, "from app.core.config import ECG_CNN_MODEL_PATH")
        text = "\n".join(lines) + "\n"

# Replace old model path with config path
text = re.sub(
    r'DEFAULT_ECG_MULTILABEL_MODEL_PATH\s*=\s*BASE_DIR\s*/\s*"ecg_multilabel_cnn_exact_locked_artifacts"\s*/\s*"ecg_multilabel_cnn_fixed\.pt"',
    "DEFAULT_ECG_MULTILABEL_MODEL_PATH = ECG_CNN_MODEL_PATH",
    text
)

p.write_text(text, encoding="utf-8")
print("Fixed DEFAULT_ECG_MULTILABEL_MODEL_PATH")

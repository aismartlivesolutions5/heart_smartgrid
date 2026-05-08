from pathlib import Path
import re

# ----------------------------
# 1) Fix ecg_multilabel_analysis_api.py
# ----------------------------
p = Path("app/runtime/ecg_multilabel_analysis_api.py")
text = p.read_text(encoding="utf-8")

if "from app.core.config import ECG_CNN_MODEL_PATH, ECG_DEMO_X_PATH" not in text:
    lines = text.splitlines()
    insert_at = 0
    for i, line in enumerate(lines):
        if line.startswith("import ") or line.startswith("from "):
            insert_at = i + 1
    lines.insert(insert_at, "from app.core.config import ECG_CNN_MODEL_PATH, ECG_DEMO_X_PATH")
    text = "\n".join(lines) + "\n"

text = re.sub(
    r'default_model\s*=\s*Path\(r?"C:\\Users\\bevar\\hack\\ecg_multilabel_cnn_exact_locked_artifacts\\ecg_multilabel_cnn_fixed\.pt"\)',
    "default_model = ECG_CNN_MODEL_PATH",
    text,
)

text = re.sub(
    r'default_x\s*=\s*Path\(r?"C:\\Users\\bevar\\hack\\ptbxl_multilabel_prepared_exact_locked\\X\.npy"\)',
    "default_x = ECG_DEMO_X_PATH",
    text,
)

p.write_text(text, encoding="utf-8")
print("Fixed:", p)


# ----------------------------
# 2) Fix stemi_ecg_multilabel_integrated_api.py
# ----------------------------
p = Path("app/runtime/stemi_ecg_multilabel_integrated_api.py")
text = p.read_text(encoding="utf-8")

if "from app.core.config import ECG_DEMO_X_PATH" not in text:
    lines = text.splitlines()
    insert_at = 0
    for i, line in enumerate(lines):
        if line.startswith("import ") or line.startswith("from "):
            insert_at = i + 1
    lines.insert(insert_at, "from app.core.config import ECG_DEMO_X_PATH")
    text = "\n".join(lines) + "\n"

text = re.sub(
    r'default_x\s*=\s*BASE_DIR\s*/\s*"ptbxl_multilabel_prepared_exact_locked"\s*/\s*"X\.npy"',
    "default_x = ECG_DEMO_X_PATH",
    text,
)

p.write_text(text, encoding="utf-8")
print("Fixed:", p)


# ----------------------------
# 3) Fix UI path in stemi_ecg_multilabel_integrated_ui_fixed.py
# ----------------------------
p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

old_pattern = r'<div class="col"><label>ECG X\.npy path</label><input id="ecg_x_path"\s*value="C:\\Users\\bevar\\hack\\ptbxl_multilabel_prepared_exact_locked\\X\.npy"\s*/></div>'

new_html = '''<div class="col">
  <label>ECG Demo Source</label>
  <input id="ecg_x_path" value="./data/sample/demo_X.npy" readonly />
</div>'''

text = re.sub(old_pattern, new_html, text)

p.write_text(text, encoding="utf-8")
print("Fixed:", p)

from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# --------------------------------------------------
# 1) Remove default patient name
# --------------------------------------------------
text = re.sub(
    r'<input id="patient_name"\s+value="[^"]*"\s+placeholder="[^"]*"\s*/>',
    '<input id="patient_name" value="" placeholder="Enter patient name" />',
    text
)

# Extra safety: if patient_name input is formatted differently
text = re.sub(
    r'(<input id="patient_name"[^>]*?)value="[^"]*"',
    r'\1value=""',
    text
)

# --------------------------------------------------
# 2) Rename ECG source label
# --------------------------------------------------
text = text.replace("ECG Demo Source", "ECG Source")

# --------------------------------------------------
# 3) Replace Demo ECG Case dropdown with simple sample index input
# --------------------------------------------------
select_pattern = r'''<div class="col">\s*
  <label>Demo ECG Case</label>\s*
  <select id="ecg_index">.*?</select>\s*
</div>'''

sample_index_input = '''<div class="col">
  <label>ECG Sample Index</label>
  <input id="ecg_index" type="number" value="0" min="0" />
</div>'''

text = re.sub(select_pattern, sample_index_input, text, flags=re.S)

# If label survived elsewhere, clean it
text = text.replace("Demo ECG Case", "ECG Sample Index")
text = text.replace("Demo Case 1 - High-risk sample", "0")
text = text.replace("Demo Case 2 - Compare sample", "1")
text = text.replace("Demo Case 3 - Compare sample", "2")

# --------------------------------------------------
# 4) Make ECG source display less demo-like
# --------------------------------------------------
text = text.replace(
    '<input id="ecg_x_path" value="./data/sample/demo_X.npy" readonly />',
    '<input id="ecg_x_path" value="./data/sample/demo_X.npy" readonly />'
)

# --------------------------------------------------
# 5) Optional: make heading less model/debug heavy
# --------------------------------------------------
text = text.replace("<h3>ECG Multi-label model</h3>", "<h3>ECG Input and AI Support</h3>")
text = text.replace("Use exact-locked ECG model branch", "Use ECG AI support model")
text = text.replace("Let ECG influence final workflow decision", "Use ECG result in workflow decision")

p.write_text(text, encoding="utf-8")
print("Removed default patient name and demo ECG case text.")

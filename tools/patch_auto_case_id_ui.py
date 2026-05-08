from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# --------------------------------------------------
# 1) Replace Case ID input with readonly auto-generated field + button
# --------------------------------------------------
case_col_pattern = r'<div class="col"><label>Case ID</label><input id="case_id"[^>]* /></div>'

case_col_new = '''<div class="col">
  <label>Case ID</label>
  <div style="display:flex; gap:8px; align-items:center;">
    <input id="case_id" value="" placeholder="Auto-generated" readonly />
    <button type="button" class="small-btn" onclick="generateAndSetCaseId(true)">New ID</button>
  </div>
</div>'''

text = re.sub(case_col_pattern, case_col_new, text)

# --------------------------------------------------
# 2) Add JS functions for auto case ID generation
# --------------------------------------------------
case_id_js = r'''
function pad2(n){
  return String(n).padStart(2, "0");
}

function buildAutoCaseId(){
  const d = new Date();
  const stamp =
    d.getFullYear().toString() +
    pad2(d.getMonth() + 1) +
    pad2(d.getDate()) + "_" +
    pad2(d.getHours()) +
    pad2(d.getMinutes()) +
    pad2(d.getSeconds());

  const rand = Math.random().toString(36).slice(2, 6).toUpperCase();
  return `STEMI_${stamp}_${rand}`;
}

function generateAndSetCaseId(force=false){
  const el = document.getElementById("case_id");
  if(!el) return "";
  const current = (el.value || "").trim();
  if(force || !current){
    el.value = buildAutoCaseId();
  }
  return el.value;
}
'''

if "function buildAutoCaseId" not in text:
    text = text.replace("function buildPayload(){", case_id_js + "\nfunction buildPayload(){", 1)

# --------------------------------------------------
# 3) Make buildPayload use generated case ID
# --------------------------------------------------
text = text.replace(
    'case_id:textOrNull("case_id"),',
    'case_id:generateAndSetCaseId(false),'
)

# --------------------------------------------------
# 4) Auto-generate ID when page loads
# --------------------------------------------------
if "generateAndSetCaseId(false);" not in text:
    text = text.replace(
        "</script>",
        "\ntry { generateAndSetCaseId(false); } catch(e) {}\n</script>",
        1
    )

p.write_text(text, encoding="utf-8")
print("Patched UI: case ID now auto-generates and is readonly.")

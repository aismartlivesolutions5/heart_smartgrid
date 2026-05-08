from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# ---------------------------------------------------
# 1) Add patient-card CSS if missing
# ---------------------------------------------------
css = r"""
    .patient-card{
      border:1px solid rgba(255,255,255,.12);
      border-radius:16px;
      padding:12px;
      margin:10px 0;
      background:rgba(255,255,255,.045);
    }
    .patient-card .case-line{
      display:flex;
      justify-content:space-between;
      gap:12px;
      align-items:flex-start;
      margin-bottom:8px;
      flex-wrap:wrap;
    }
    .patient-card .case-id{
      font-weight:900;
      color:#fff1eb;
      font-size:15px;
    }
    .patient-card .case-time{
      font-size:12px;
      color:#aeb6c8;
    }
    .patient-grid{
      display:grid;
      grid-template-columns:repeat(4,minmax(0,1fr));
      gap:8px;
      margin-top:8px;
    }
    .patient-field{
      background:rgba(0,0,0,.16);
      border:1px solid rgba(255,255,255,.08);
      border-radius:12px;
      padding:8px;
    }
    .patient-field .k{
      font-size:11px;
      color:#aeb6c8;
      margin-bottom:4px;
    }
    .patient-field .v{
      font-size:13px;
      color:#fff;
      font-weight:700;
    }
    .time-tools{
      display:flex;
      justify-content:space-between;
      align-items:center;
      gap:10px;
      flex-wrap:wrap;
    }
    .small-btn{
      width:auto;
      padding:7px 10px;
      border-radius:10px;
      font-size:12px;
    }
"""
if ".patient-card" not in text:
    text = text.replace("</style>", css + "\n  </style>", 1)

# ---------------------------------------------------
# 2) Add "Use current time" button in Timing section
# ---------------------------------------------------
old_h3 = "<h3>Timing and ECG notes</h3>"
new_h3 = '''<div class="time-tools">
          <h3>Timing and ECG notes</h3>
          <button type="button" class="small-btn" onclick="autoFillClinicalTimes(true)">Use current time</button>
        </div>'''
text = text.replace(old_h3, new_h3, 1)

# ---------------------------------------------------
# 3) Remove old fixed dates, make them auto-filled by JS
# ---------------------------------------------------
text = text.replace('value="2026-04-09T09:05:00"', 'value="" placeholder="Auto-filled"')
text = text.replace('value="2026-04-09T09:28:00"', 'value="" placeholder="Auto-filled"')
text = text.replace('value="2026-04-09T09:00:00"', 'value="" placeholder="Auto-filled"')

# ---------------------------------------------------
# 4) Insert auto-time JS before buildPayload()
# ---------------------------------------------------
auto_time_js = r'''
function toDatetimeLocalValue(d){
  const pad = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function setValueIfPresent(id, value, force=false){
  const el = document.getElementById(id);
  if(!el) return;
  if(force || !(el.value || "").trim()){
    el.value = value;
  }
}

function autoFillClinicalTimes(force=false){
  const now = new Date();

  // Demo-safe defaults:
  // incident = 30 min before ECG, symptom onset = 25 min before ECG, ECG time = now.
  // User can still edit these fields manually.
  const incident = new Date(now.getTime() - 30 * 60 * 1000);
  const onset = new Date(now.getTime() - 25 * 60 * 1000);

  setValueIfPresent("incident_time", toDatetimeLocalValue(incident), force);
  setValueIfPresent("symptom_onset_time", toDatetimeLocalValue(onset), force);
  setValueIfPresent("ecg_time", toDatetimeLocalValue(now), force);
}
'''

if "function autoFillClinicalTimes" not in text:
    text = text.replace("function buildPayload(){", auto_time_js + "\nfunction buildPayload(){", 1)

# ---------------------------------------------------
# 5) Auto-fill times on page load
# ---------------------------------------------------
if "autoFillClinicalTimes(false);" not in text:
    text = text.replace(
        "</script>",
        "\ntry { autoFillClinicalTimes(false); } catch(e) {}\n</script>",
        1
    )

# ---------------------------------------------------
# 6) Replace dashboard renderQueue() with patient-detail cards
# ---------------------------------------------------
new_render_queue = r'''
function getNested(obj, paths, fallback="N/A"){
  for(const path of paths){
    try{
      let cur = obj;
      for(const part of path.split(".")){
        if(cur === null || cur === undefined) break;
        cur = cur[part];
      }
      if(cur !== null && cur !== undefined && String(cur).trim() !== ""){
        return cur;
      }
    }catch(e){}
  }
  return fallback;
}

function formatPatientTime(value){
  if(!value || value === "N/A") return "Time not available";
  try{
    const d = new Date(value);
    if(!isNaN(d.getTime())) return d.toLocaleString();
  }catch(e){}
  return String(value);
}

function renderPatientCaseCard(item){
  const caseObj = item.case || item.case_data || item;
  const evalObj = item.latest_evaluation || item.evaluation || {};

  const caseId = getNested(item, ["case.case_id", "case_id", "id"], "N/A");
  const createdAt = getNested(item, [
    "case.created_at",
    "created_at",
    "latest_evaluation.created_at",
    "latest_evaluation.evaluated_at",
    "updated_at"
  ], "N/A");

  const age = getNested(item, ["case.age", "age", "case.age_years", "age_years"], "N/A");
  const gender = getNested(item, ["case.gender", "gender", "case.gender_clean"], "N/A");
  const pulse = getNested(item, ["case.pulse_bpm", "pulse_bpm", "case.pulse", "pulse"], "N/A");
  const spo2 = getNested(item, ["case.spo2", "spo2"], "N/A");
  const sbp = getNested(item, ["case.systolic_bp", "systolic_bp", "case.systole", "systole"], "N/A");
  const dbp = getNested(item, ["case.diastolic_bp", "diastolic_bp", "case.diastole", "diastole"], "N/A");
  const chestPain = getNested(item, ["case.chest_pain", "chest_pain"], "N/A");
  const decision = getNested(item, ["latest_evaluation.decision_code", "decision_code"], "N/A");
  const stage = getNested(item, ["journey_stage", "stage"], "N/A");

  return `
    <div class="patient-card">
      <div class="case-line">
        <div>
          <div class="case-id">Case ID: ${esc(caseId)}</div>
          <div class="case-time">Created / updated: ${esc(formatPatientTime(createdAt))}</div>
        </div>
        <div class="chips">
          ${chip("Stage: " + titleize(stage), "blue")}
          ${chip("Decision: " + titleize(decision), "warn")}
        </div>
      </div>

      <div class="patient-grid">
        <div class="patient-field"><div class="k">Age</div><div class="v">${esc(age)}</div></div>
        <div class="patient-field"><div class="k">Gender</div><div class="v">${esc(gender)}</div></div>
        <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
        <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
        <div class="patient-field"><div class="k">BP</div><div class="v">${esc(sbp)}/${esc(dbp)}</div></div>
        <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${esc(chestPain)}</div></div>
        <div class="patient-field"><div class="k">ECG Time</div><div class="v">${esc(formatPatientTime(getNested(item, ["case.ecg_time", "ecg_time"], "N/A")))}</div></div>
        <div class="patient-field"><div class="k">Onset Time</div><div class="v">${esc(formatPatientTime(getNested(item, ["case.symptom_onset_time", "symptom_onset_time"], "N/A")))}</div></div>
      </div>
    </div>
  `;
}

function renderQueue(containerId, payload){
  const el = document.getElementById(containerId);
  if(!el) return;

  const items = Array.isArray(payload)
    ? payload
    : (payload.items || payload.cases || payload.data || []);

  if(!items.length){
    el.innerHTML = `<div class="small">No cases found in this queue.</div>`;
    return;
  }

  el.innerHTML = items.map(renderPatientCaseCard).join("");
}
'''

# Replace existing renderQueue block in dashboard section, if present.
pattern = r"function renderQueue\(containerId, payload\)\{.*?\n\}\nasync function fetchStage"
if re.search(pattern, text, flags=re.S):
    text = re.sub(pattern, new_render_queue + "\nasync function fetchStage", text, flags=re.S)
else:
    # fallback: insert before fetchStage if renderQueue block shape is different
    if "function renderPatientCaseCard" not in text:
        text = text.replace("async function fetchStage", new_render_queue + "\nasync function fetchStage", 1)

p.write_text(text, encoding="utf-8")
print("Patched auto-time detection and dashboard patient detail cards.")

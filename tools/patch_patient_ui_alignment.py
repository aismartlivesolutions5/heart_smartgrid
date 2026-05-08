from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# ---------------------------------------------------------
# 1) Add / improve CSS for alignment and patient cards
# ---------------------------------------------------------
css = r"""
    .patient-card{
      border:1px solid rgba(255,255,255,.12);
      border-radius:18px;
      padding:14px;
      margin:12px 0;
      background:linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
      box-shadow:0 10px 28px rgba(0,0,0,.22);
    }
    .patient-card.critical{
      border-color:rgba(255,99,99,.65);
      background:linear-gradient(180deg, rgba(255,80,80,.14), rgba(255,255,255,.025));
    }
    .case-line{
      display:flex;
      justify-content:space-between;
      gap:12px;
      align-items:flex-start;
      flex-wrap:wrap;
      margin-bottom:10px;
    }
    .patient-name{
      font-size:18px;
      font-weight:900;
      color:#fff1eb;
      line-height:1.2;
    }
    .case-id-line{
      font-size:12px;
      color:#aeb6c8;
      margin-top:4px;
      word-break:break-word;
    }
    .case-time{
      font-size:12px;
      color:#aeb6c8;
      margin-top:2px;
    }
    .patient-grid{
      display:grid;
      grid-template-columns:repeat(4,minmax(0,1fr));
      gap:8px;
      margin-top:10px;
    }
    .patient-field{
      background:rgba(0,0,0,.18);
      border:1px solid rgba(255,255,255,.08);
      border-radius:13px;
      padding:9px;
      min-height:48px;
    }
    .patient-field .k{
      font-size:11px;
      color:#aeb6c8;
      margin-bottom:4px;
    }
    .patient-field .v{
      font-size:13px;
      color:#fff;
      font-weight:800;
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
    .queue-clean{
      max-height:520px;
      overflow:auto;
      padding-right:6px;
    }
    @media(max-width:1100px){
      .patient-grid{ grid-template-columns:repeat(2,minmax(0,1fr)); }
    }
    @media(max-width:720px){
      .patient-grid{ grid-template-columns:1fr; }
    }
"""

if ".patient-name" not in text:
    text = text.replace("</style>", css + "\n  </style>", 1)

# ---------------------------------------------------------
# 2) Add Patient Name field in Spoke form
# ---------------------------------------------------------
old_row = '''<div class="row">
        <div class="col"><label>Case ID</label><input id="case_id" value="ecg_multilabel_integrated_demo_case" /></div>
        <div class="col"><label>Age</label><input id="age" type="number" value="58" /></div>
        <div class="col"><label>Gender</label><select id="gender"><option>Male</option><option>Female</option><option>Other</option></select></div>
      </div>'''

new_row = '''<div class="row">
        <div class="col"><label>Patient Name</label><input id="patient_name" value="Ravi Kumar" placeholder="Enter patient name" /></div>
        <div class="col"><label>Case ID</label><input id="case_id" value="ecg_multilabel_integrated_demo_case" /></div>
        <div class="col"><label>Age</label><input id="age" type="number" value="58" /></div>
        <div class="col"><label>Gender</label><select id="gender"><option>Male</option><option>Female</option><option>Other</option></select></div>
      </div>'''

if old_row in text:
    text = text.replace(old_row, new_row)
else:
    print("Patient row exact block not found. It may already be modified.")

# ---------------------------------------------------------
# 3) Build payload should include patient_name
# ---------------------------------------------------------
if "patient_name:textOrNull(\"patient_name\")" not in text:
    text = text.replace(
        "case_id:textOrNull(\"case_id\"),",
        "case_id:textOrNull(\"case_id\"),\n    patient_name:textOrNull(\"patient_name\"),",
        1
    )

# ---------------------------------------------------------
# 4) Auto-fill clinical times if not already present
# ---------------------------------------------------------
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
  const incident = new Date(now.getTime() - 30 * 60 * 1000);
  const onset = new Date(now.getTime() - 25 * 60 * 1000);

  setValueIfPresent("incident_time", toDatetimeLocalValue(incident), force);
  setValueIfPresent("symptom_onset_time", toDatetimeLocalValue(onset), force);
  setValueIfPresent("ecg_time", toDatetimeLocalValue(now), force);
}
'''

if "function autoFillClinicalTimes" not in text:
    text = text.replace("function buildPayload(){", auto_time_js + "\nfunction buildPayload(){", 1)

# Replace fixed old date values if still present
text = text.replace('value="2026-04-09T09:05:00"', 'value="" placeholder="Auto-filled"')
text = text.replace('value="2026-04-09T09:28:00"', 'value="" placeholder="Auto-filled"')
text = text.replace('value="2026-04-09T09:00:00"', 'value="" placeholder="Auto-filled"')

# Add button near Timing heading
if 'onclick="autoFillClinicalTimes(true)"' not in text:
    text = text.replace(
        "<h3>Timing and ECG notes</h3>",
        '''<div class="time-tools">
          <h3>Timing and ECG notes</h3>
          <button type="button" class="small-btn" onclick="autoFillClinicalTimes(true)">Use current time</button>
        </div>''',
        1
    )

# Auto-run on page load
if "autoFillClinicalTimes(false);" not in text:
    text = text.replace(
        "</script>",
        "\ntry { autoFillClinicalTimes(false); } catch(e) {}\n</script>",
        1
    )

# ---------------------------------------------------------
# 5) Shared patient-card JS helpers
# ---------------------------------------------------------
helpers = r'''
function pickValue(obj, paths, fallback="N/A"){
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

function fmtTime(value){
  if(!value || value === "N/A") return "N/A";
  try{
    const d = new Date(value);
    if(!isNaN(d.getTime())) return d.toLocaleString();
  }catch(e){}
  return String(value);
}

function patientPayload(item){
  return item.payload || item.case_payload || (item.case && item.case.payload) || {};
}

function renderPatientMiniCard(item, extraClass=""){
  const payload = patientPayload(item);
  const cid = pickValue(item, ["case_id", "case.case_id"], "N/A");
  const name = pickValue(item, ["patient_name", "payload.patient_name", "case.payload.patient_name"], "Unknown Patient");
  const age = pickValue(item, ["age", "payload.age", "case.payload.age"], "N/A");
  const gender = pickValue(item, ["gender", "payload.gender", "case.payload.gender"], "N/A");
  const pulse = pickValue(item, ["pulse_bpm", "payload.pulse_bpm", "case.payload.pulse_bpm"], "N/A");
  const spo2 = pickValue(item, ["spo2", "payload.spo2", "case.payload.spo2"], "N/A");
  const sbp = pickValue(item, ["systolic_bp", "payload.systolic_bp", "case.payload.systolic_bp"], "N/A");
  const dbp = pickValue(item, ["diastolic_bp", "payload.diastolic_bp", "case.payload.diastolic_bp"], "N/A");
  const chestPain = pickValue(item, ["chest_pain", "payload.chest_pain", "case.payload.chest_pain"], "N/A");
  const onset = pickValue(item, ["symptom_onset_time", "payload.symptom_onset_time", "case.payload.symptom_onset_time"], "N/A");
  const ecgTime = pickValue(item, ["ecg_time", "payload.ecg_time", "case.payload.ecg_time"], "N/A");
  const created = pickValue(item, ["created_at", "case.created_at"], "N/A");
  const updated = pickValue(item, ["updated_at", "case.updated_at"], "N/A");
  const stage = pickValue(item, ["journey_stage"], "N/A");
  const decision = pickValue(item, ["latest_decision_code", "decision_code", "latest_evaluation.decision_code"], "N/A");

  return `
    <div class="patient-card ${extraClass}">
      <div class="case-line">
        <div>
          <div class="patient-name">${esc(name)}</div>
          <div class="case-id-line">Case ID: ${esc(cid)}</div>
          <div class="case-time">Created: ${esc(fmtTime(created))} | Updated: ${esc(fmtTime(updated))}</div>
        </div>
        <div class="chips">
          ${chip("Stage: " + titleize(stage), "blue")}
          ${chip("Decision: " + titleize(decision), "warn")}
        </div>
      </div>
      <div class="patient-grid">
        <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${esc(age)} / ${esc(gender)}</div></div>
        <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
        <div class="patient-field"><div class="k">BP</div><div class="v">${esc(sbp)}/${esc(dbp)}</div></div>
        <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
        <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${esc(chestPain)}</div></div>
        <div class="patient-field"><div class="k">Symptom Onset</div><div class="v">${esc(fmtTime(onset))}</div></div>
        <div class="patient-field"><div class="k">ECG Time</div><div class="v">${esc(fmtTime(ecgTime))}</div></div>
        <div class="patient-field"><div class="k">Review</div><div class="v">${esc(titleize(stage))}</div></div>
      </div>
    </div>
  `;
}
'''

if "function renderPatientMiniCard" not in text:
    # Put helpers before first renderPending if present, else before dashboard renderQueue
    if "function renderPending(items)" in text:
        text = text.replace("function renderPending(items)", helpers + "\nfunction renderPending(items)", 1)
    else:
        text = text.replace("function renderQueue(containerId, payload)", helpers + "\nfunction renderQueue(containerId, payload)", 1)

# ---------------------------------------------------------
# 6) Replace Hub/Hospital pending case renderer
# ---------------------------------------------------------
pending_pattern = r"function renderPending\(items\)\{.*?\n\}\nfunction renderReviewCard"
pending_replacement = r'''function renderPending(items){
  const out = document.getElementById("pendingOut");
  const q = (document.getElementById("pendingFilter").value || "").toLowerCase().trim();

  const filtered = q ? items.filter(x => {
    const payload = patientPayload(x);
    return String(x.case_id || "").toLowerCase().includes(q)
      || String(payload.patient_name || "").toLowerCase().includes(q)
      || String(payload.gender || "").toLowerCase().includes(q);
  }) : items;

  if(!filtered.length){
    out.innerHTML = '<div class="small">No matching pending hub cases.</div>';
    return;
  }

  out.innerHTML = `<div class="queue-clean">` + filtered.map(x => {
    const card = renderPatientMiniCard(x, "critical");
    return card.replace("</div>\n  `", "");
  }).join("") + `</div>`;
}
function renderReviewCard'''

if re.search(pending_pattern, text, flags=re.S):
    text = re.sub(pending_pattern, pending_replacement, text, flags=re.S)

# ---------------------------------------------------------
# 7) Replace Dashboard renderQueue()
# ---------------------------------------------------------
queue_pattern = r"function renderQueue\(containerId, payload\)\{.*?\n\}\nasync function fetchStage"
queue_replacement = r'''function renderQueue(containerId, payload){
  const items = payload.items || [];
  const el = document.getElementById(containerId);
  if(!el){
    return;
  }

  if(!items.length){
    el.innerHTML = '<div class="empty small">No cases in this queue.</div>';
    return;
  }

  el.innerHTML = `<div class="queue-clean">` + items.map(x => {
    const cid = x.case_id || "";
    const isCritical = !!liveAlertMap[cid];
    const isLatest = latestCriticalCaseId && latestCriticalCaseId === cid;
    const card = renderPatientMiniCard(x, (isCritical || isLatest) ? "critical" : "");
    return card + `<a class="openLink" href="/ui/spoke?case_id=${encodeURIComponent(cid)}">Open in decision panel</a>`;
  }).join("") + `</div>`;
}
async function fetchStage'''

if re.search(queue_pattern, text, flags=re.S):
    text = re.sub(queue_pattern, queue_replacement, text, flags=re.S)

p.write_text(text, encoding="utf-8")
print("Patched UI for patient name, auto time, dashboard/hospital patient cards, and alignment.")

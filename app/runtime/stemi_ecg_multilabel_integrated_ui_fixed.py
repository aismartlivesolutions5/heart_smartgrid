from __future__ import annotations

from fastapi.responses import HTMLResponse

from app.runtime.stemi_ecg_multilabel_integrated_api import app

SPOKE_HTML = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>STEMI Spoke Desk</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <!-- System font stack for modern, clean look -->
  <style>
    :root{
      --bg:#121212; --bg2:#1a1a1a; --card:#1f1f1f; --card-soft:#181818;
      --stroke:#343434; --text:#f5f4ef; --muted:#a8adbb; --ok:#78d7b0;
      --warn:#f7c66f; --bad:#ff9e9e; --accent:#ff8f6b; --accent2:#f7c66f;
      --heading:#ffe1d6; --subheading:#c6ccd9;
      --font-display:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;
      --font-body:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;
      --font-mono:Consolas,monospace;
      --shadow:0 16px 38px rgba(0,0,0,.28);
    }
    *{box-sizing:border-box}
    body{
      margin:0;color:var(--text);font-family:var(--font-body);
      font-size:16px;
      background:
        radial-gradient(1000px 460px at 50% -12%, rgba(255,143,107,.14), transparent 62%),
        radial-gradient(700px 420px at 98% 0%, rgba(247,198,111,.08), transparent 64%),
        linear-gradient(155deg,var(--bg) 0%,var(--bg2) 100%);
      min-height:100vh;
    }
    .wrap{max-width:1540px;margin:0 auto;padding:18px}
    .glass{
      border:1px solid var(--stroke);border-radius:18px;background:linear-gradient(170deg,rgba(31,31,31,.98),rgba(24,24,24,.94));
      box-shadow:var(--shadow);backdrop-filter:blur(4px);
    }
    .nav{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
    .nav a{
      text-decoration:none;color:var(--text);font-weight:700;font-size:13px;letter-spacing:.02em;
      border:1px solid var(--stroke);background:#1b1b1b;
      padding:9px 13px;border-radius:999px;transition:transform .16s ease, border-color .16s ease;font-family:var(--font-body);
    }
    .nav a:hover{transform:translateY(-1px);border-color:var(--accent)}
    .hero{padding:18px 20px;display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:14px}
    .title{font-family:var(--font-display);font-size:2rem;line-height:1.1;margin:0;font-weight:800;color:var(--heading)}
    .subtitle{color:var(--subheading);margin-top:8px;font-size:1rem}
    .meta{display:flex;gap:8px;flex-wrap:wrap}
    .pill{border:1px solid var(--stroke);padding:7px 10px;border-radius:999px;font-size:12px;background:#181818;color:var(--muted)}
    .pill.live{color:#b7d8aa;border-color:#4d7e6a}
    .pill.warn{color:#f7c66f;border-color:#857145}
    .grid{display:grid;grid-template-columns:1.05fr .95fr;gap:14px}
    .card{padding:16px}
    h2,h3{margin:0 0 10px}
    h2{font-size:1.25rem;font-family:var(--font-display);font-weight:800;color:var(--heading)}
    h3{font-size:1.1rem;color:var(--subheading);font-family:var(--font-display);font-weight:700}
    .small{font-size:12px;color:var(--subheading)}
    .row{display:flex;gap:12px;flex-wrap:wrap}
    .col{flex:1;min-width:220px}
    .section{border-top:1px solid rgba(255,255,255,.08);margin-top:12px;padding-top:12px}
    label{display:block;margin-bottom:6px;color:var(--muted);font-size:12px}
    input,textarea,select,button{
      width:100%;border:1px solid var(--stroke);border-radius:12px;background:#1a1a1a;color:var(--text);
      padding:10px 11px;font-size:13px;font-family:inherit;
    }
    textarea{resize:vertical;min-height:74px}
    button{
      cursor:pointer;font-weight:700;
      background:linear-gradient(120deg,rgba(167,139,250,.34),rgba(244,114,182,.2));
      transition:transform .14s ease, filter .14s ease;
    }
    button:hover{transform:translateY(-1px);filter:brightness(1.05)}
    .dangerBtn{background:linear-gradient(120deg,rgba(255,140,146,.22),rgba(248,205,114,.18))}
    .inline{display:flex;align-items:center;gap:10px}
    .inline input[type="checkbox"]{width:auto;transform:scale(1.12)}
    .statusline{margin-top:10px;font-size:13px}
    .good{color:var(--ok)} .warn{color:var(--warn)} .badtext{color:var(--bad)} .muted{color:var(--muted)}
    .summaryBox{
      border:1px solid var(--stroke);background:var(--card-soft);border-radius:14px;padding:12px;margin-top:10px;
      box-shadow:inset 0 0 0 1px rgba(255,255,255,.02);
    }
    .headline{font-size:1.5rem;font-weight:800;font-family:var(--font-display);color:var(--heading)}
    .subheadline{margin-top:5px;font-size:1rem;color:var(--subheading)}
    .chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
    .chip{display:inline-block;padding:5px 9px;border-radius:999px;border:1px solid var(--stroke);background:#171717;font-size:12px}
    .chip.ok{color:var(--ok);border-color:#4d7e6a}
    .chip.warn{color:var(--warn);border-color:#857145}
    .chip.bad{color:var(--bad);border-color:#7e343a}
    .chip.blue{color:var(--accent);border-color:#855341}
    .caseMono{font-family:var(--font-mono);font-weight:700;letter-spacing:.2px}
    .metaMono{font-family:var(--font-mono);font-size:12px;color:#d4ccc0}
    .list{margin:8px 0 0 0;padding-left:20px}
    .list li{margin:6px 0}
    .kv{display:grid;grid-template-columns:190px 1fr;gap:8px 11px}
    .kv div:nth-child(odd){color:var(--muted)}
    table{width:100%;border-collapse:collapse}
    th,td{padding:8px;border-bottom:1px solid rgba(255,255,255,.08);text-align:left;font-size:12px;vertical-align:top}
    th{color:var(--muted);font-weight:700}
    .toast{
      position:fixed;right:18px;top:18px;padding:11px 14px;border-radius:12px;opacity:0;pointer-events:none;
      transform:translateY(-8px);transition:all .2s ease;background:#2a2418;border:1px solid var(--stroke);font-size:13px;z-index:1000;
    }
    .toast.show{opacity:1;transform:translateY(0)}
    .dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--warn);margin-right:6px}
    .dot.live{background:var(--ok);box-shadow:0 0 0 0 rgba(118,227,179,.7);animation:pulse 1.8s infinite}
    @keyframes pulse{0%{box-shadow:0 0 0 0 rgba(118,227,179,.6)}70%{box-shadow:0 0 0 8px rgba(118,227,179,0)}100%{box-shadow:0 0 0 0 rgba(118,227,179,0)}}
    @media(max-width:1100px){.grid{grid-template-columns:1fr}.kv{grid-template-columns:1fr}}
    @media(max-width:760px){.wrap{padding:10px}.hero{padding:14px}.card{padding:12px}}
  
    .summary-cards{
      display:grid;
      grid-template-columns:repeat(3,minmax(0,1fr));
      gap:10px;
      margin:12px 0;
    }
    .summary-card{
      border:1px solid rgba(255,255,255,.12);
      border-radius:16px;
      padding:12px;
      background:rgba(255,255,255,.04);
    }
    .summary-card .label{
      font-size:12px;
      color:#aeb6c8;
      margin-bottom:6px;
    }
    .summary-card .value{
      font-size:1.25rem;
      font-weight:800;
      color:#fff1eb;
      line-height:1.2;
    }
    .chart-box{
      margin-top:12px;
      border:1px solid rgba(255,255,255,.12);
      border-radius:16px;
      padding:10px;
      background:rgba(0,0,0,.18);
    }
    details.clinical-details{
      margin-top:12px;
      border:1px solid rgba(255,255,255,.12);
      border-radius:14px;
      padding:10px 12px;
      background:rgba(255,255,255,.035);
    }
    details.clinical-details summary{
      cursor:pointer;
      font-weight:800;
      color:#ffe1d8;
    }
    .mini-table-wrap{
      max-height:220px;
      overflow:auto;
      margin-top:10px;
    }

  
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
      font-size:1.25rem;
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

  </style>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js">
try { autoFillClinicalTimes(false); } catch(e) {}

try { generateAndSetCaseId(false); } catch(e) {}
</script>
</head>
<body>
<div class="wrap">
  <div class="nav">
    <a href="/ui/spoke">Spoke Desk</a>
    <a href="/ui/hub">Hub Review</a>
    <a href="/ui/dashboard">Dashboard</a>
    <a href="/ui/hospital">Hospital Preparedness</a>
    <a href="/ui/upload">ECG Upload Desk</a>
  </div>
  <div class="hero glass">
    <div>
      <h1 class="title">STEMI Spoke Desk</h1>
      <div class="subtitle">Interactive case evaluation with ECG fusion, live case timeline polling, and final action capture.</div>
    </div>
    <div class="meta">
      <div class="pill live"><span id="liveDot" class="dot"></span><span id="liveLabel">Live mode off</span></div>
      <div class="pill">Last sync: <span id="lastSync">Never</span></div>
      <div class="pill warn">Next auto refresh: <span id="refreshEta">-</span></div>
    </div>
  </div>

  <div class="grid">
    <div class="card glass">
      <h2>Case Evaluation</h2>
      <div class="row">
        <div class="col"><label>Patient Name</label><input id="patient_name" value="" placeholder="Enter patient name" /></div>
        <div class="col">
  <label>Case ID</label>
  <div style="display:flex; gap:8px; align-items:center;">
    <input id="case_id" value="" placeholder="Auto-generated" readonly />
    <button type="button" class="small-btn" onclick="generateAndSetCaseId(true)">New ID</button>
  </div>
</div>
        <div class="col"><label>Age</label><input id="age" type="number" value="58" /></div>
        <div class="col"><label>Gender</label><select id="gender"><option>Male</option><option>Female</option><option>Other</option></select></div>
      </div>
      <div class="section">
        <h3>ECG Input and AI Support</h3>
        <div class="row">
          <div class="col"><label>Use ECG multi-label model</label><div class="inline"><input id="use_ecg_multilabel_model" type="checkbox" checked /><span class="small">Use ECG AI support model</span></div></div>
          <div class="col"><label>Fuse ECG with workflow</label><div class="inline"><input id="fuse_ecg_with_workflow" type="checkbox" checked /><span class="small">Use ECG result in workflow decision</span></div></div>
          <div class="col">
  <label>ECG Source</label>
  <input id="ecg_x_path" value="./data/sample/demo_X.npy" readonly />
</div>
          <div class="col">
  <label>ECG Sample Index</label>
  <input id="ecg_index" type="number" value="0" min="0" />
</div>
        </div>
      </div>
      <div class="section">
        <h3>Vitals and symptoms</h3>
        <div class="row">
          <div class="col"><label>Pulse BPM</label><input id="pulse_bpm" type="number" value="106" /></div>
          <div class="col"><label>Systolic BP</label><input id="systolic_bp" type="number" value="118" /></div>
          <div class="col"><label>Diastolic BP</label><input id="diastolic_bp" type="number" value="76" /></div>
          <div class="col"><label>SpO2</label><input id="spo2" type="number" value="97" /></div>
        </div>
        <div class="row">
          <div class="col"><label>Chest pain</label><select id="chest_pain"><option>Yes</option><option>No</option></select></div>
          <div class="col"><label>Dyspnea</label><select id="dyspnea_class"><option>Yes</option><option>No</option></select></div>
          <div class="col"><label>Syncope</label><select id="syncope"><option>No</option><option>Yes</option></select></div>
          <div class="col"><label>PCI available within target</label><select id="primary_pci_available_within_target"><option value="false">No</option><option value="true">Yes</option></select></div>
        </div>
        <div class="row"><div class="col"><label>Chest pain description</label><textarea id="chest_pain_type">central chest pain radiating to left arm</textarea></div></div>
      </div>
      <div class="section">
        <div class="time-tools">
          <h3>Timing and ECG notes</h3>
          <button type="button" class="small-btn" onclick="autoFillClinicalTimes(true)">Use current time</button>
        </div>
        <div class="row">
          <div class="col"><label>Symptom onset time</label><input id="symptom_onset_time" value="" placeholder="Auto-filled" /></div>
          <div class="col"><label>ECG time</label><input id="ecg_time" value="" placeholder="Auto-filled" /></div>
          <div class="col"><label>Incident time</label><input id="incident_time" value="" placeholder="Auto-filled" /></div>
        </div>
        <div class="row">
          <div class="col"><label>ECG findings (optional text)</label><textarea id="finding_in_ecg">Anterior wall ST elevation with q wave changes</textarea></div>
          <div class="col"><label>Other findings</label><textarea id="other_findings">Sinus tachycardia</textarea></div>
        </div>
      </div>
      <div class="section">
        <h3>Workflow safety</h3>
        <div class="row">
          <div class="col"><label>Absolute contraindications (comma-separated)</label><textarea id="absolute_contraindications"></textarea></div>
          <div class="col"><label>Relative contraindications (comma-separated)</label><textarea id="relative_contraindications"></textarea></div>
          <div class="col"><label>Missing critical data (comma-separated)</label><textarea id="missing_critical_data"></textarea></div>
        </div>
      </div>
      <div class="section">
        <div class="row">
          <div class="col" style="max-width:220px;"><label>Actions</label><button onclick="evaluateCase()">Evaluate Case</button></div>
          <div class="col" style="max-width:220px;"><label>&nbsp;</label><button onclick="loadJourney()">Load Journey</button></div>
          <div class="col" style="max-width:220px;"><label>&nbsp;</label><button onclick="loadTimeline()">Load Timeline</button></div>
          <div class="col" style="max-width:220px;"><label>Realtime panel updates</label><div class="inline"><input id="liveMode" type="checkbox" /><span class="small">Auto-poll case details</span></div></div>
        </div>
        <div id="status" class="statusline muted">Waiting.</div>
      </div>
      <div class="section">
        <h2>Final Clinical Action</h2>
        <div class="row">
          <div class="col"><label>Action code</label><select id="action_code"><option>thrombolysis_given_after_hub_approval</option><option>thrombolysis_not_given</option><option>transfer_initiated</option><option>repeat_ecg_done</option><option>observation_continued</option><option>case_closed</option></select></div>
          <div class="col"><label>Action label (optional)</label><input id="action_label" value="" placeholder="Optional custom label" /></div>
        </div>
        <div class="row">
          <div class="col"><label>Performed by</label><input id="performed_by" value="Dr. Suman" /></div>
          <div class="col"><label>Notes</label><textarea id="final_notes">Thrombolysis administered after documented hub approval.</textarea></div>
        </div>
        <div class="row">
          <div class="col" style="max-width:220px;"><button onclick="submitFinalAction()">Submit Final Action</button></div>
          <div class="col" style="max-width:220px;"><button onclick="loadFinalAction()">Load Latest Final Action</button></div>
          <div class="col" style="max-width:220px;"><button class="dangerBtn" onclick="closeCase()">Close Case</button></div>
        </div>
        <div id="finalStatus" class="statusline muted">No final action submitted yet.</div>
      </div>
    </div>

    <div class="card glass">
      <h2>Clinical Summary</h2>
      <div id="summaryMain" class="summaryBox"><div class="headline">No case evaluated yet</div><div class="subheadline">Submit a case to see integrated ECG + workflow reasoning and next steps.</div></div>
      <div class="section"><h3>ECG model summary</h3><div id="ecgSummary" class="summaryBox"><div class="small">Nothing to show yet.</div></div></div>
      <div class="section"><h3>Workflow reasoning</h3><div id="workflowReasoning" class="summaryBox"><div class="small">Nothing to show yet.</div></div></div>
      <div class="section"><h3>Latest final action</h3><div id="finalActionBox" class="summaryBox"><div class="small">Load or submit final action to see it here.</div></div></div>
      <div class="section"><h3>Case journey</h3><div id="journeyBox" class="summaryBox"><div class="small">Load journey after evaluation.</div></div></div>
      <div class="section"><h3>Timeline</h3><div id="timelineBox" class="summaryBox"><div class="small">Load timeline after evaluation.</div></div></div>
    </div>
  </div>
</div>
<div id="toast" class="toast"></div>
<script>
let liveTimer = null;
let etaTimer = null;
let secondsRemaining = 0;
const LIVE_INTERVAL_SECONDS = 12;

function showToast(message){
  const t = document.getElementById("toast");
  t.textContent = message;
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 1900);
}
function updateLastSync(){
  document.getElementById("lastSync").textContent = new Date().toLocaleTimeString();
}
function setStatus(text, klass="muted"){ const el=document.getElementById("status"); el.className="statusline "+klass; el.textContent=text; }
function setFinalStatus(text, klass="muted"){ const el=document.getElementById("finalStatus"); el.className="statusline "+klass; el.textContent=text; }
function parseCsvTextarea(id){ const raw=(document.getElementById(id).value||"").trim(); if(!raw) return []; return raw.split(",").map(x=>x.trim()).filter(Boolean); }
function toBool(value){ if(typeof value==="boolean") return value; return String(value).toLowerCase()==="true"; }
function textOrNull(id){ const v=(document.getElementById(id).value||"").trim(); return v==="" ? null : v; }
function toIntOrNull(id){ const v=(document.getElementById(id).value||"").trim(); if(v==="") return null; const n=parseInt(v,10); return Number.isFinite(n) ? n : null; }
function escapeHtml(s){ return String(s ?? "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m])); }
function chip(label, kind="blue"){ return `<span class="chip ${kind}">${escapeHtml(label)}</span>`; }
function pct(v){ if(v===null || v===undefined || Number.isNaN(Number(v))) return "N/A"; return (Number(v)*100).toFixed(1) + "%"; }
function titleize(s){ return String(s || "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase()); }
function friendlyDecision(code){
  const m={eligible_after_hub_approval:"Potential thrombolysis candidate after hub approval",hub_review_required:"Hub cardiologist review required",do_not_thrombolyse_at_spoke:"Do not thrombolyse at spoke",repeat_ecg_observe:"Repeat ECG and observe",transfer_for_primary_pci:"Transfer for primary PCI"};
  return m[code] || titleize(code);
}
function friendlyEvent(code){ const m={case_created:"Case created",evaluation_saved:"Evaluation saved",hub_review_saved:"Hub review saved",final_action_saved:"Final action saved"}; return m[code] || titleize(code); }
function friendlyStage(stage){ const m={awaiting_hub_review:"Awaiting hub review",awaiting_spoke_action:"Awaiting spoke action",completed_not_closed:"Completed, not closed",closed:"Closed"}; return m[stage] || titleize(stage); }
function friendlyHubDecision(decision){ const m={approve_thrombolysis:"Approve thrombolysis",reject_thrombolysis:"Reject thrombolysis",repeat_ecg:"Repeat ECG",transfer_immediately:"Transfer immediately"}; return m[decision] || titleize(decision); }
function friendlyAction(code){ const m={thrombolysis_given_after_hub_approval:"Thrombolysis given after hub approval",thrombolysis_not_given:"Thrombolysis not given",transfer_initiated:"Transfer initiated",repeat_ecg_done:"Repeat ECG done",observation_continued:"Observation continued",case_closed:"Case closed"}; return m[code] || titleize(code); }

function updateLivePill(enabled){
  document.getElementById("liveLabel").textContent = enabled ? "Live mode on" : "Live mode off";
  const dot = document.getElementById("liveDot");
  dot.classList.toggle("live", enabled);
}
function tickEta(){
  if(secondsRemaining <= 0){ document.getElementById("refreshEta").textContent = "syncing"; return; }
  document.getElementById("refreshEta").textContent = secondsRemaining + "s";
  secondsRemaining -= 1;
}
function startEtaTicker(){
  if(etaTimer){ clearInterval(etaTimer); }
  secondsRemaining = LIVE_INTERVAL_SECONDS;
  tickEta();
  etaTimer = setInterval(tickEta, 1000);
}
function stopEtaTicker(){
  if(etaTimer){ clearInterval(etaTimer); etaTimer = null; }
  document.getElementById("refreshEta").textContent = "-";
}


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

function buildPayload(){
  return {
    case_id:generateAndSetCaseId(false),
    patient_name:textOrNull("patient_name"),
    use_ecg_multilabel_model:document.getElementById("use_ecg_multilabel_model").checked,
    ecg_x_path:textOrNull("ecg_x_path"),
    ecg_index:toIntOrNull("ecg_index") ?? 0,
    fuse_ecg_with_workflow:document.getElementById("fuse_ecg_with_workflow").checked,
    age:toIntOrNull("age"), gender:textOrNull("gender"), pulse_bpm:toIntOrNull("pulse_bpm"),
    systolic_bp:toIntOrNull("systolic_bp"), diastolic_bp:toIntOrNull("diastolic_bp"), spo2:toIntOrNull("spo2"),
    chest_pain:textOrNull("chest_pain"), chest_pain_type:textOrNull("chest_pain_type"), dyspnea_class:textOrNull("dyspnea_class"),
    syncope:textOrNull("syncope"), incident_time:textOrNull("incident_time"), symptom_onset_time:textOrNull("symptom_onset_time"),
    ecg_time:textOrNull("ecg_time"), finding_in_ecg:textOrNull("finding_in_ecg"), other_findings:textOrNull("other_findings"),
    primary_pci_available_within_target:toBool(document.getElementById("primary_pci_available_within_target").value),
    absolute_contraindications:parseCsvTextarea("absolute_contraindications"),
    relative_contraindications:parseCsvTextarea("relative_contraindications"),
    missing_critical_data:parseCsvTextarea("missing_critical_data")
  };
}

function renderMainSummary(resp){
  const evalObj = resp.latest_evaluation || {};
  const headline = evalObj.headline || "Clinical summary unavailable";
  const prob = resp.effective_stemi_probability;
  const probText = prob===null || prob===undefined ? "No final probability available" : `Workflow probability: ${pct(prob)}`;
  document.getElementById("summaryMain").innerHTML = `
    <div class="headline">${escapeHtml(headline)}</div>
    <div class="subheadline">${escapeHtml(probText)}</div>
    <div class="chips">
      ${chip("Decision source: " + titleize(resp.decision_source || "unknown"), "blue")}
      ${chip("Workflow positive: " + (resp.effective_probable_stemi ? "Yes" : "No"), resp.effective_probable_stemi ? "warn" : "blue")}
      ${chip("Workflow decision: " + friendlyDecision(evalObj.decision_code || "unknown"), "warn")}
      ${chip("Symptom to ECG: " + String(evalObj.symptom_to_ecg_minutes ?? "N/A") + " min", "blue")}
      ${chip("Absolute CI: " + (evalObj.has_absolute_ci ? "Yes" : "No"), evalObj.has_absolute_ci ? "bad" : "ok")}
      ${chip("Relative CI: " + (evalObj.has_relative_ci ? "Yes" : "No"), evalObj.has_relative_ci ? "warn" : "ok")}
      ${chip("Within window: " + (evalObj.within_routine_fibrinolysis_window ? "Yes" : "No"), evalObj.within_routine_fibrinolysis_window ? "ok" : "bad")}
    </div>
  `;
}

function renderCnnProbabilityChart(probs, thresholds, preds){
  const chartEl = document.getElementById("cnnProbabilityChart");
  if(!chartEl) return;

  const labels = Object.keys(probs || {});
  if(!labels.length){
    chartEl.innerHTML = `<div class="small">No ECG probability values available.</div>`;
    return;
  }

  const rows = labels.map(label => ({
    label,
    readable: titleize(label),
    value: Number(probs[label] || 0),
    threshold: Number(thresholds[label] ?? 0.5),
    positive: !!preds[label]
  })).sort((a, b) => a.value - b.value);

  const yLabels = rows.map(r => r.readable);
  const values = rows.map(r => r.value);
  const textVals = rows.map(r => (r.value * 100).toFixed(1) + "%");

  if(typeof Plotly === "undefined"){
    chartEl.innerHTML = rows.reverse().map(r => {
      const pctVal = Math.max(0, Math.min(100, r.value * 100));
      return `<div style="margin:10px 0">
        <div class="small">${escapeHtml(r.readable)}: ${escapeHtml((r.value * 100).toFixed(1))}%</div>
        <div style="height:12px;border-radius:999px;background:#222;overflow:hidden">
          <div style="width:${pctVal}%;height:12px;background:#ffd36b"></div>
        </div>
      </div>`;
    }).join("");
    return;
  }

  Plotly.newPlot("cnnProbabilityChart", [{
    type: "bar",
    orientation: "h",
    x: values,
    y: yLabels,
    text: textVals,
    textposition: "auto",
    hovertemplate: "%{y}<br>Probability: %{text}<extra></extra>"
  }], {
    margin: { t: 12, r: 28, b: 42, l: 170 },
    xaxis: {
      range: [0, 1],
      title: "Probability",
      tickformat: ".0%"
    },
    yaxis: {
      automargin: true
    },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { color: "#f5f5f5", size: 12 }
  }, {
    displayModeBar: false,
    responsive: true
  });
}


function renderECGSummary(resp){
  const ecg = resp.ecg_multilabel_prediction;
  if(!ecg){
    document.getElementById("ecgSummary").innerHTML = `<div class="small">No ECG prediction details available.</div>`;
    return;
  }

  const probs = ecg.probabilities || {};
  const preds = ecg.predicted_positive_labels || {};
  const thresholds = ecg.thresholds || {};
  const explain = ecg.explainability || {};
  const reasons = Array.isArray(explain.reasons) ? explain.reasons : [];
  const topSignals = Array.isArray(explain.top_signals) ? explain.top_signals : [];
  const nextSteps = Array.isArray(explain.recommended_next_steps) ? explain.recommended_next_steps : [];
  const confidenceNote = explain.confidence_note || "";
  const llmStatus = explain.llm_status || "unknown";
  const fallbackReason = explain.fallback_reason || "";
  const explainSource = explain.source || "unknown";

  const labels = Object.keys(probs);
  let topLabel = "N/A";
  let topProb = null;
  for(const label of labels){
    const val = Number(probs[label]);
    if(topProb === null || val > topProb){
      topProb = val;
      topLabel = label;
    }
  }

  const positiveLabels = Object.keys(preds).filter(k => preds[k]).map(k => titleize(k));
  const topSignalsText = topSignals.length ? topSignals.map(titleize).join(", ") : "N/A";
  const positiveText = positiveLabels.length ? positiveLabels.join(", ") : "None";

  const probRows = labels.map(label => `
    <tr>
      <td>${escapeHtml(titleize(label))}</td>
      <td>${escapeHtml(pct(probs[label]))}</td>
      <td>${escapeHtml(String(thresholds[label] ?? "N/A"))}</td>
      <td>${preds[label] ? "Positive" : "Negative"}</td>
    </tr>
  `).join("");

  document.getElementById("ecgSummary").innerHTML = `
    <div><strong>${escapeHtml(ecg.top_condition_readable || "ECG summary unavailable")}</strong></div>
    <div style="margin-top:6px">${escapeHtml(ecg.readable_summary || "")}</div>

    <div class="summary-cards">
      <div class="summary-card">
        <div class="label">Top ECG pattern</div>
        <div class="value">${escapeHtml(titleize(topLabel))}</div>
      </div>
      <div class="summary-card">
        <div class="label">Top probability</div>
        <div class="value">${escapeHtml(topProb === null ? "N/A" : pct(topProb))}</div>
      </div>
      <div class="summary-card">
        <div class="label">Positive labels</div>
        <div class="value">${escapeHtml(positiveText)}</div>
      </div>
    </div>

    <div class="chips" style="margin-top:10px">
      ${chip("Severity: " + titleize(ecg.severity_band || "unknown"), ecg.severity_band === "critical_emergency" ? "bad" : "warn")}
      ${chip("Input: " + escapeHtml((ecg.source && ecg.source.mode) || "unknown"), "blue")}
      ${chip("Index: " + escapeHtml(String((ecg.source && ecg.source.index) ?? "N/A")), "blue")}
      ${chip("Top signal: " + topSignalsText, "warn")}
    </div>

    <div class="chart-box">
      <strong>ECG AI Probability Chart</strong>
      <div id="cnnProbabilityChart" style="height:260px;"></div>
    </div>

    <details class="clinical-details">
      <summary>View AI reasoning and detailed probabilities</summary>

      <div style="margin-top:10px">
        <strong>AI Reasoning</strong>
        ${reasons.length ? `<ul class="list">${reasons.map(x=>`<li>${escapeHtml(x)}</li>`).join("")}</ul>` : `<div class="small">No explainability details returned.</div>`}
        ${confidenceNote ? `<div class="small" style="margin-top:8px">Confidence: ${escapeHtml(confidenceNote)}</div>` : ``}
        <div class="small" style="margin-top:8px">Explainability source: ${escapeHtml(explainSource)} (${escapeHtml(llmStatus)})${fallbackReason ? ` | Reason: ${escapeHtml(fallbackReason)}` : ``}</div>
        ${nextSteps.length ? `<div style="margin-top:8px"><strong>Suggested next steps</strong><ul class="list">${nextSteps.map(x=>`<li>${escapeHtml(x)}</li>`).join("")}</ul></div>` : ``}
      </div>

      <div class="mini-table-wrap">
        <table>
          <thead><tr><th>Label</th><th>Probability</th><th>Threshold</th><th>Prediction</th></tr></thead>
          <tbody>${probRows}</tbody>
        </table>
      </div>
    </details>
  `;

  renderCnnProbabilityChart(probs, thresholds, preds);
}

function renderWorkflowReasoning(resp){
  const evalObj = resp.latest_evaluation || {};
  const reasons = evalObj.reasons || [];
  const actions = evalObj.action_items || [];
  let html = `<div><strong>Why the workflow said this</strong></div>`;
  html += reasons.length ? `<ul class="list">${reasons.map(x=>`<li>${escapeHtml(x)}</li>`).join("")}</ul>` : `<div class="small">No reasons returned.</div>`;
  html += `<div style="margin-top:10px"><strong>What to do next</strong></div>`;
  html += actions.length ? `<ul class="list">${actions.map(x=>`<li>${escapeHtml(x)}</li>`).join("")}</ul>` : `<div class="small">No next-step items returned.</div>`;
  document.getElementById("workflowReasoning").innerHTML = html;
}
function renderFinalAction(payload){
  const action = payload.final_action || payload;
  document.getElementById("finalActionBox").innerHTML = `
    <div><strong>${escapeHtml(friendlyAction(action.action_code || ""))}</strong></div>
    <div class="kv" style="margin-top:12px">
      <div>Case ID</div><div>${escapeHtml(action.case_id || "N/A")}</div>
      <div>Action label</div><div>${escapeHtml(action.action_label || friendlyAction(action.action_code || ""))}</div>
      <div>Performed by</div><div>${escapeHtml(action.performed_by || "N/A")}</div>
      <div>Performed at</div><div>${escapeHtml(action.performed_at || "N/A")}</div>
      <div>Notes</div><div>${escapeHtml(action.notes || "No notes added")}</div>
    </div>
  `;
}
function renderJourney(journey){
  const latestHub = journey.latest_hub_review;
  const latestFinal = journey.latest_final_action;
  const latestDecision = journey.latest_evaluation && journey.latest_evaluation.decision_code ? friendlyDecision(journey.latest_evaluation.decision_code) : "Not available";
  let html = `<div class="kv"><div>Journey stage</div><div>${escapeHtml(friendlyStage(journey.journey_stage))}</div><div>Case status</div><div>${escapeHtml((journey.case && journey.case.status) || "Not available")}</div><div>Latest decision</div><div>${escapeHtml(latestDecision)}</div></div>`;
  if(latestHub){
    html += `<div class="section"><strong>Latest hub review</strong><div class="kv" style="margin-top:8px"><div>Reviewer</div><div>${escapeHtml((latestHub.reviewer_name || "") + (latestHub.reviewer_role ? " ("+latestHub.reviewer_role+")" : ""))}</div><div>Decision</div><div>${escapeHtml(friendlyHubDecision(latestHub.decision || ""))}</div><div>Remarks</div><div>${escapeHtml(latestHub.remarks || "Not available")}</div></div></div>`;
  }
  if(latestFinal){
    html += `<div class="section"><strong>Latest final action</strong><div class="kv" style="margin-top:8px"><div>Action</div><div>${escapeHtml(friendlyAction(latestFinal.action_code || ""))}</div><div>Performed by</div><div>${escapeHtml(latestFinal.performed_by || "N/A")}</div><div>Notes</div><div>${escapeHtml(latestFinal.notes || "N/A")}</div></div></div>`;
  }
  document.getElementById("journeyBox").innerHTML = html;
}
function renderTimeline(rows){
  if(!rows || !rows.length){ document.getElementById("timelineBox").innerHTML = `<div class="small">No timeline yet.</div>`; return; }
  let html = `<table><thead><tr><th>Event</th><th>Time</th><th>Summary</th></tr></thead><tbody>`;
  for(const r of rows){
    let summary = "";
    if(r.event_type === "evaluation_saved"){ const code = r.decision_code || (r.result && r.result.decision_code) || ""; summary = friendlyDecision(code); }
    else if(r.event_type === "hub_review_saved"){ summary = friendlyHubDecision(r.decision || ""); }
    else if(r.event_type === "final_action_saved"){ summary = friendlyAction(r.action_code || ""); }
    else { summary = titleize(r.status || ""); }
    html += `<tr><td>${escapeHtml(friendlyEvent(r.event_type || ""))}</td><td>${escapeHtml(r.created_at || r.updated_at || "")}</td><td>${escapeHtml(summary)}</td></tr>`;
  }
  html += `</tbody></table>`;
  document.getElementById("timelineBox").innerHTML = html;
}

async function evaluateCase(){
  const payload = buildPayload();
  if(!payload.case_id){ setStatus("Case ID is required.", "badtext"); return; }
  setStatus("Evaluating case...", "warn");
  try{
    const resp = await fetch("/evaluate", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(payload)});
    const json = await resp.json();
    if(!resp.ok){
      document.getElementById("summaryMain").innerHTML = `<div class="headline">Evaluation failed</div><div class="subheadline">${escapeHtml(json.detail || JSON.stringify(json))}</div>`;
      setStatus("Evaluation failed.", "badtext");
      return;
    }
    renderMainSummary(json);
    renderECGSummary(json);
    renderWorkflowReasoning(json);
    updateLastSync();
    setStatus("Evaluation complete.", "good");
    showToast("Evaluation updated");
  }catch(e){
    document.getElementById("summaryMain").innerHTML = `<div class="headline">Evaluation failed</div><div class="subheadline">${escapeHtml(String(e))}</div>`;
    setStatus("Evaluation failed.", "badtext");
  }
}
async function loadJourney(){
  const caseId = textOrNull("case_id");
  if(!caseId){ setStatus("Case ID is required.", "badtext"); return; }
  try{
    const resp = await fetch("/cases/" + encodeURIComponent(caseId) + "/journey");
    const json = await resp.json();
    if(!resp.ok){ document.getElementById("journeyBox").innerHTML = `<div class="small">${escapeHtml(json.detail || "Journey not found.")}</div>`; return; }
    renderJourney(json);
    updateLastSync();
  }catch(e){
    document.getElementById("journeyBox").innerHTML = `<div class="small">${escapeHtml(String(e))}</div>`;
  }
}
async function loadTimeline(){
  const caseId = textOrNull("case_id");
  if(!caseId){ setStatus("Case ID is required.", "badtext"); return; }
  try{
    const resp = await fetch("/cases/" + encodeURIComponent(caseId) + "/full-timeline");
    const json = await resp.json();
    if(!resp.ok){ document.getElementById("timelineBox").innerHTML = `<div class="small">${escapeHtml(json.detail || "Timeline not found.")}</div>`; return; }
    renderTimeline(json.timeline || []);
    updateLastSync();
  }catch(e){
    document.getElementById("timelineBox").innerHTML = `<div class="small">${escapeHtml(String(e))}</div>`;
  }
}
async function submitFinalAction(){
  const caseId = textOrNull("case_id");
  if(!caseId){ setFinalStatus("Case ID is required.", "badtext"); return; }
  const payload = {action_code:textOrNull("action_code"), action_label:textOrNull("action_label"), performed_by:textOrNull("performed_by"), notes:textOrNull("final_notes") || ""};
  setFinalStatus("Submitting final action...", "warn");
  try{
    const resp = await fetch("/cases/" + encodeURIComponent(caseId) + "/final-action", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(payload)});
    const json = await resp.json();
    if(!resp.ok){ document.getElementById("finalActionBox").innerHTML = `<div class="small">${escapeHtml(json.detail || "Final action submission failed.")}</div>`; setFinalStatus("Final action submission failed.", "badtext"); return; }
    renderFinalAction(json);
    setFinalStatus("Final action saved.", "good");
    updateLastSync();
    showToast("Final action saved");
    await loadJourney();
    await loadTimeline();
  }catch(e){
    document.getElementById("finalActionBox").innerHTML = `<div class="small">${escapeHtml(String(e))}</div>`;
    setFinalStatus("Final action submission failed.", "badtext");
  }
}
async function loadFinalAction(){
  const caseId = textOrNull("case_id");
  if(!caseId){ setFinalStatus("Case ID is required.", "badtext"); return; }
  try{
    const resp = await fetch("/cases/" + encodeURIComponent(caseId) + "/final-action");
    const json = await resp.json();
    if(!resp.ok){ document.getElementById("finalActionBox").innerHTML = `<div class="small">${escapeHtml(json.detail || "Final action not found.")}</div>`; setFinalStatus("Latest final action load failed.", "badtext"); return; }
    renderFinalAction(json);
    setFinalStatus("Latest final action loaded.", "good");
    updateLastSync();
  }catch(e){
    document.getElementById("finalActionBox").innerHTML = `<div class="small">${escapeHtml(String(e))}</div>`;
    setFinalStatus("Latest final action load failed.", "badtext");
  }
}
async function closeCase(){
  const caseId = textOrNull("case_id");
  if(!caseId){ setFinalStatus("Case ID is required.", "badtext"); return; }
  const payload = {action_code:"case_closed", action_label:"Case closed", performed_by:textOrNull("performed_by") || "System User", notes:"Case administratively closed after clinical workflow completion."};
  setFinalStatus("Closing case...", "warn");
  try{
    const resp = await fetch("/cases/" + encodeURIComponent(caseId) + "/final-action", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(payload)});
    const json = await resp.json();
    if(!resp.ok){ document.getElementById("finalActionBox").innerHTML = `<div class="small">${escapeHtml(json.detail || "Case closure failed.")}</div>`; setFinalStatus("Case closure failed.", "badtext"); return; }
    renderFinalAction(json);
    setFinalStatus("Case closed.", "good");
    updateLastSync();
    showToast("Case closed");
    await loadJourney();
    await loadTimeline();
  }catch(e){
    document.getElementById("finalActionBox").innerHTML = `<div class="small">${escapeHtml(String(e))}</div>`;
    setFinalStatus("Case closure failed.", "badtext");
  }
}
async function pollLiveCase(){
  if(!document.getElementById("liveMode").checked){ return; }
  await loadJourney();
  await loadTimeline();
  await loadFinalAction();
  secondsRemaining = LIVE_INTERVAL_SECONDS;
}
function applyLiveMode(){
  const on = document.getElementById("liveMode").checked;
  updateLivePill(on);
  if(liveTimer){ clearInterval(liveTimer); liveTimer = null; }
  if(on){
    startEtaTicker();
    pollLiveCase();
    liveTimer = setInterval(pollLiveCase, LIVE_INTERVAL_SECONDS * 1000);
    showToast("Live case polling enabled");
  }else{
    stopEtaTicker();
    showToast("Live case polling paused");
  }
}
document.getElementById("liveMode").addEventListener("change", applyLiveMode);
const initialCaseId = new URLSearchParams(window.location.search).get("case_id");
if(initialCaseId){
  document.getElementById("case_id").value = initialCaseId;
  setStatus("Loaded case from dashboard alert.", "good");
  loadJourney();
  loadTimeline();
}
updateLivePill(false);
</script>

<script>
(function(){
  function bootDashboard(){
    try {
      if (window.location.pathname !== "/ui/dashboard") return;

      let tries = 0;
      const timer = setInterval(function(){
        tries += 1;

        if (typeof loadAll === "function") {
          console.log("Dashboard boot: calling loadAll()");
          loadAll();
          clearInterval(timer);
          return;
        }

        if (tries >= 20) {
          console.error("Dashboard boot failed: loadAll() not found");
          clearInterval(timer);
        }
      }, 300);
    } catch(e) {
      console.error("Dashboard boot error:", e);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootDashboard);
  } else {
    bootDashboard();
  }
})();
</script>














<script>
/* SAFE_PATIENT_CARD_PATCH_START */
(function(){
  function esc(s){
    return String(s ?? "").replace(/[&<>"']/g, function(m){
      return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m];
    });
  }

  function title(s){
    return String(s || "N/A").replace(/_/g, " ").replace(/\b\w/g, function(c){ return c.toUpperCase(); });
  }

  function payloadOf(item){
    return item && (item.payload || item.case_payload || (item.case && item.case.payload)) || {};
  }

  function get(item, keys, fallback){
    const p = payloadOf(item);
    for(const key of keys){
      if(item && item[key] !== undefined && item[key] !== null && String(item[key]).trim() !== "") return item[key];
      if(p && p[key] !== undefined && p[key] !== null && String(p[key]).trim() !== "") return p[key];
      if(item && item.case && item.case[key] !== undefined && item.case[key] !== null && String(item.case[key]).trim() !== "") return item.case[key];
      if(item && item.latest_evaluation && item.latest_evaluation[key] !== undefined && item.latest_evaluation[key] !== null && String(item.latest_evaluation[key]).trim() !== "") return item.latest_evaluation[key];
    }
    return fallback ?? "N/A";
  }

  function fmtTime(v){
    if(!v || v === "N/A") return "N/A";
    try{
      const d = new Date(v);
      if(!isNaN(d.getTime())) return d.toLocaleString();
    }catch(e){}
    return String(v);
  }

  function patientCard(item){
    const caseId = get(item, ["case_id"], "N/A");
    const patientName = get(item, ["patient_name"], "");
    const name = patientName && patientName !== "N/A" ? patientName : "Unnamed Patient";

    const age = get(item, ["age"], "N/A");
    const gender = get(item, ["gender"], "N/A");
    const pulse = get(item, ["pulse_bpm"], "N/A");
    const spo2 = get(item, ["spo2"], "N/A");
    const sbp = get(item, ["systolic_bp"], "N/A");
    const dbp = get(item, ["diastolic_bp"], "N/A");
    const chestPain = get(item, ["chest_pain"], "N/A");
    const status = get(item, ["status"], "N/A");
    const stage = get(item, ["journey_stage", "stage"], status);
    const decision = get(item, ["latest_decision_code", "decision_code"], "N/A");
    const updated = get(item, ["updated_at"], "N/A");

    return `
      <div data-safe-patient-card="1" style="
        border:1px solid rgba(255,255,255,.12);
        border-radius:18px;
        padding:14px;
        margin:12px 0;
        background:linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
        box-shadow:0 10px 28px rgba(0,0,0,.22);
      ">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap;">
          <div>
            <div style="font-size:20px;font-weight:900;color:#fff1eb;line-height:1.2;">${esc(name)}</div>
            <div style="font-size:12px;color:#aeb6c8;margin-top:4px;">Case ID: ${esc(caseId)}</div>
            <div style="font-size:12px;color:#aeb6c8;">Updated: ${esc(fmtTime(updated))}</div>
          </div>
          <div class="chips">
            <span class="chip blue">Status: ${esc(title(status))}</span>
            <span class="chip warn">Stage: ${esc(title(stage))}</span>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px;">
          <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${esc(age)} / ${esc(gender)}</div></div>
          <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
          <div class="patient-field"><div class="k">BP</div><div class="v">${esc(sbp)}/${esc(dbp)}</div></div>
          <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
          <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${esc(chestPain)}</div></div>
          <div class="patient-field"><div class="k">Decision</div><div class="v">${esc(title(decision))}</div></div>
        </div>
      </div>
    `;
  }

  async function fetchLatestCases(){
    try{
      const res = await fetch("/cases-latest?limit=30", {cache:"no-store"});
      if(!res.ok) return [];
      const data = await res.json();
      return data.items || [];
    }catch(e){
      console.error("Could not fetch latest cases", e);
      return [];
    }
  }

  function replaceVisibleCaseCards(items){
    const byCase = {};
    for(const item of items){
      const caseId = get(item, ["case_id"], "");
      if(caseId) byCase[caseId] = item;
    }

    const caseIds = Object.keys(byCase).sort(function(a,b){ return b.length - a.length; });
    if(!caseIds.length) return;

    const divs = Array.from(document.querySelectorAll("div"));

    for(const caseId of caseIds){
      const item = byCase[caseId];

      const matches = divs.filter(function(el){
        if(el.dataset && el.dataset.safePatientCard) return false;

        const txt = (el.innerText || "").trim();
        if(!txt.startsWith(caseId)) return false;
        if(!txt.includes("Updated:")) return false;

        // Avoid selected case panel and huge parent containers.
        if(txt.includes("Selected case command panel")) return false;
        if(txt.length > 1300) return false;

        return true;
      });

      for(const match of matches){
        let card = match;

        for(let i=0; i<4; i++){
          const parent = card.parentElement;
          if(!parent) break;

          const ptxt = (parent.innerText || "").trim();
          if(
            ptxt.includes(caseId) &&
            ptxt.includes("Updated:") &&
            ptxt.length < 1300 &&
            !ptxt.includes("Selected case command panel")
          ){
            card = parent;
          }else{
            break;
          }
        }

        if(card && !(card.dataset && card.dataset.safePatientCard)){
          card.innerHTML = patientCard(item);
          if(card.dataset) card.dataset.safePatientCard = "1";
        }
      }
    }
  }

  async function patchPatientCards(){
    const items = await fetchLatestCases();
    replaceVisibleCaseCards(items);
  }

  function boot(){
    patchPatientCards();
    setTimeout(patchPatientCards, 1000);
    setTimeout(patchPatientCards, 2500);
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", boot);
  }else{
    boot();
  }

  // Re-apply after old auto-refresh repaints list.
  setInterval(patchPatientCards, 5000);
})();
/* SAFE_PATIENT_CARD_PATCH_END */
</script>

</body>
</html>
"""

HUB_HTML = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>STEMI Hub Review</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <!-- System font stack for modern, clean look -->
  <style>
    :root{--bg:#121212;--bg2:#1a1a1a;--card:#1f1f1f;--stroke:#343434;--text:#f5f4ef;--muted:#a8adbb;--ok:#78d7b0;--bad:#ff9e9e;--accent:#ff8f6b;--heading:#ffe1d6;--subheading:#c6ccd9;--shadow:0 16px 34px rgba(0,0,0,.28);--font-display:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;--font-body:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;--font-mono:Consolas,monospace}
    *{box-sizing:border-box}
    body{margin:0;color:var(--text);font-family:var(--font-body);font-size:16px;background:radial-gradient(1000px 460px at 50% -12%, rgba(255,143,107,.14), transparent 62%),linear-gradient(160deg,var(--bg),var(--bg2));min-height:100vh}
    .wrap{max-width:1400px;margin:0 auto;padding:18px}
    .card{border:1px solid var(--stroke);border-radius:18px;background:var(--card);box-shadow:var(--shadow);padding:16px;margin-bottom:14px}
    .nav{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
    .nav a{text-decoration:none;color:var(--text);font-size:13px;font-weight:700;border:1px solid var(--stroke);padding:9px 13px;border-radius:999px;background:#1b1b1b;font-family:var(--font-body)}
    h1,h2{margin:0 0 10px;font-family:var(--font-display);font-weight:800;color:var(--heading)}
    .small{font-size:12px;color:var(--subheading)}
    .hero{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;flex-wrap:wrap}
    .heroTitle{font-family:var(--font-display);font-size:2rem;font-weight:800;color:var(--heading)}
    .pill{display:inline-flex;align-items:center;gap:8px;border:1px solid var(--stroke);border-radius:999px;background:#181818;padding:7px 10px;font-size:12px;color:var(--muted)}
    .liveDot{width:8px;height:8px;border-radius:50%;background:#f7c66f}
    .liveDot.on{background:#76e3b3;box-shadow:0 0 0 0 rgba(118,227,179,.7);animation:pulse 1.8s infinite}
    @keyframes pulse{0%{box-shadow:0 0 0 0 rgba(118,227,179,.6)}70%{box-shadow:0 0 0 8px rgba(118,227,179,0)}100%{box-shadow:0 0 0 0 rgba(118,227,179,0)}}
    .row{display:flex;gap:12px;flex-wrap:wrap}.col{flex:1;min-width:220px}
    label{display:block;margin-bottom:6px;color:var(--muted);font-size:12px}
    input,textarea,select,button{width:100%;border:1px solid var(--stroke);border-radius:12px;background:#1a1a1a;color:var(--text);padding:10px 11px;font-size:13px;font-family:inherit}
    button{cursor:pointer;font-weight:700;background:linear-gradient(120deg,rgba(167,139,250,.34),rgba(244,114,182,.2))}
    .actions{display:flex;gap:12px;flex-wrap:wrap;align-items:flex-end}
    .actions .box{min-width:220px}
    .statusline{margin-top:10px;font-size:13px}.good{color:var(--ok)}.bad{color:var(--bad)}.muted{color:var(--muted)}
    .caseCard,.reviewCard{border:1px solid var(--stroke);border-radius:14px;padding:12px;margin:10px 0;background:#181818}
    .caseCard strong{font-family:var(--font-mono);font-size:18px;letter-spacing:.2px}
    .reviewCard .kv div:nth-child(even){font-family:var(--font-mono);font-size:12px}
    .kv{display:grid;grid-template-columns:170px 1fr;gap:8px 11px}
    .kv div:nth-child(odd){color:var(--muted)}
    @media(max-width:920px){.kv{grid-template-columns:1fr}}
  </style>
</head>
<body>
<div class="wrap">
  <div class="nav"><a href="/ui/spoke">Spoke Desk</a><a href="/ui/hub">Hub Review</a><a href="/ui/dashboard">Dashboard</a><a href="/ui/hospital">Hospital Preparedness</a><a href="/ui/upload">ECG Upload Desk</a></div>
  <div class="card hero">
    <div><div class="heroTitle">Hub Review Desk</div><div class="small">Realtime triage queue for cardiologist review and decisions.</div></div>
    <div>
      <div class="pill"><span id="liveDot" class="liveDot"></span><span id="liveLabel">Live queue off</span></div>
      <div class="pill">Last refresh: <span id="lastRefresh">Never</span></div>
    </div>
  </div>
  <div class="card">
    <h2>Pending cases</h2>
    <div class="actions">
      <div class="box"><button onclick="loadPending()">Refresh pending cases</button></div>
      <div class="box"><label>Live queue updates</label><select id="livePending"><option value="off">Off</option><option value="on">On (8s)</option></select></div>
      <div class="box"><label>Search case ID</label><input id="pendingFilter" placeholder="Type case id filter..." /></div>
    </div>
    <div id="pendingOut"></div>
  </div>
  <div class="card">
    <h2>Submit hub review</h2>
    <div class="row">
      <div class="col">
  <label>Case ID</label>
  <div style="display:flex; gap:8px; align-items:center;">
    <input id="case_id" value="" placeholder="Auto-generated" readonly />
    <button type="button" class="small-btn" onclick="generateAndSetCaseId(true)">New ID</button>
  </div>
</div>
      <div class="col"><label>Reviewer name</label><input id="reviewer_name" value="Dr. Meera Rao" /></div>
      <div class="col"><label>Reviewer role</label><input id="reviewer_role" value="Hub Cardiologist" /></div>
    </div>
    <div class="row">
      <div class="col"><label>Decision</label><select id="decision"><option>approve_thrombolysis</option><option>reject_thrombolysis</option><option>repeat_ecg</option><option>transfer_immediately</option></select></div>
      <div class="col"><label>Approved thrombolysis</label><select id="approved_thrombolysis"><option value="true">Yes</option><option value="false">No</option><option value="">Not specified</option></select></div>
    </div>
    <div class="row"><div class="col"><label>Remarks</label><textarea id="remarks">Proceed as per protocol.</textarea></div></div>
    <div class="row">
      <div class="col" style="max-width:220px"><button onclick="submitReview()">Submit review</button></div>
      <div class="col" style="max-width:220px"><button onclick="loadLatestReview()">Load latest review</button></div>
    </div>
    <div id="hubStatus" class="statusline muted">Waiting.</div>
    <div id="reviewOut" class="reviewCard"><div class="small">No review loaded yet.</div></div>
  </div>
</div>
<script>
let pendingTimer = null;
let lastPendingItems = [];
function esc(s){ return String(s ?? "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m])); }
function maybeBool(v){ if(v==="") return null; return String(v).toLowerCase()==="true"; }
function titleize(s){ return String(s || "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase()); }
function hubDecisionLabel(decision){ const m={approve_thrombolysis:"Approve thrombolysis",reject_thrombolysis:"Reject thrombolysis",repeat_ecg:"Repeat ECG",transfer_immediately:"Transfer immediately",eligible_after_hub_approval:"Eligible after hub approval",hub_review_required:"Hub review required",repeat_ecg_observe:"Repeat ECG / observe",do_not_thrombolyse_at_spoke:"Do not thrombolyse at spoke",transfer_for_primary_pci:"Transfer for primary PCI"}; return m[decision] || titleize(decision); }
function setHubStatus(text, kind="muted"){ const el=document.getElementById("hubStatus"); el.className="statusline " + kind; el.textContent=text; }
function useCase(caseId){
  const input = document.getElementById("case_id");
  input.value = caseId;
  input.focus();
  input.scrollIntoView({behavior:"smooth", block:"center"});
  setHubStatus("Selected case: " + caseId, "good");
}
function useCaseFromButton(btn){
  const encoded = btn.getAttribute("data-case") || "";
  const caseId = decodeURIComponent(encoded);
  useCase(caseId);
}
function refreshStamp(){ document.getElementById("lastRefresh").textContent = new Date().toLocaleTimeString(); }
function updateLiveBadge(on){
  document.getElementById("liveLabel").textContent = on ? "Live queue on" : "Live queue off";
  document.getElementById("liveDot").classList.toggle("on", on);
}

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

function renderPending(items){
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
    return card.replace("</div>
  `", "");
  }).join("") + `</div>`;
}
function renderReviewCard(payload){
  const review = payload.hub_review || payload;
  const approved = review.approved_thrombolysis === null || review.approved_thrombolysis === undefined ? "Not specified" : (review.approved_thrombolysis ? "Yes" : "No");
  document.getElementById("reviewOut").innerHTML = `
    <div><strong>${esc(review.reviewer_name || "Reviewer not available")}</strong>${review.reviewer_role ? ` <span class="small">(${esc(review.reviewer_role)})</span>` : ""}</div>
    <div style="margin-top:8px;font-size:20px;font-weight:700">${esc(hubDecisionLabel(review.decision || ""))}</div>
    <div class="kv" style="margin-top:12px">
      <div>Case ID</div><div>${esc(review.case_id || "N/A")}</div>
      <div>Approved thrombolysis</div><div>${esc(approved)}</div>
      <div>Reviewed at</div><div>${esc(review.reviewed_at || "N/A")}</div>
      <div>Remarks</div><div>${esc(review.remarks || "No remarks added")}</div>
    </div>
  `;
}
async function loadPending(){
  const r = await fetch("/hub/pending-cases");
  const j = await r.json();
  lastPendingItems = j.items || [];
  renderPending(lastPendingItems);
  refreshStamp();
}
async function submitReview(){
  const caseId = document.getElementById("case_id").value.trim();
  const payload = {reviewer_name:document.getElementById("reviewer_name").value.trim(),reviewer_role:document.getElementById("reviewer_role").value.trim(),decision:document.getElementById("decision").value,remarks:document.getElementById("remarks").value,approved_thrombolysis:maybeBool(document.getElementById("approved_thrombolysis").value)};
  setHubStatus("Submitting review...", "muted");
  const r = await fetch("/hub/cases/" + encodeURIComponent(caseId) + "/review", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
  const j = await r.json();
  if(!r.ok){ document.getElementById("reviewOut").innerHTML = `<div class="small">${esc(j.detail || "Review submission failed.")}</div>`; setHubStatus("Review submission failed.", "bad"); return; }
  renderReviewCard(j);
  setHubStatus("Review submitted.", "good");
  await loadPending();
}
async function loadLatestReview(){
  const caseId = document.getElementById("case_id").value.trim();
  setHubStatus("Loading latest review...", "muted");
  const r = await fetch("/hub/cases/" + encodeURIComponent(caseId) + "/review");
  const j = await r.json();
  if(!r.ok){ document.getElementById("reviewOut").innerHTML = `<div class="small">${esc(j.detail || "Review not found.")}</div>`; setHubStatus("Latest review load failed.", "bad"); return; }
  renderReviewCard(j);
  setHubStatus("Latest review loaded.", "good");
}
function applyLiveQueueMode(){
  const on = document.getElementById("livePending").value === "on";
  updateLiveBadge(on);
  if(pendingTimer){ clearInterval(pendingTimer); pendingTimer = null; }
  if(on){ pendingTimer = setInterval(loadPending, 8000); }
}
document.getElementById("livePending").addEventListener("change", applyLiveQueueMode);
document.getElementById("pendingFilter").addEventListener("input", () => renderPending(lastPendingItems));
applyLiveQueueMode();
loadPending();
</script>







<script>
/* SAFE_PATIENT_CARD_PATCH_START */
(function(){
  function esc(s){
    return String(s ?? "").replace(/[&<>"']/g, function(m){
      return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m];
    });
  }

  function title(s){
    return String(s || "N/A").replace(/_/g, " ").replace(/\b\w/g, function(c){ return c.toUpperCase(); });
  }

  function payloadOf(item){
    return item && (item.payload || item.case_payload || (item.case && item.case.payload)) || {};
  }

  function get(item, keys, fallback){
    const p = payloadOf(item);
    for(const key of keys){
      if(item && item[key] !== undefined && item[key] !== null && String(item[key]).trim() !== "") return item[key];
      if(p && p[key] !== undefined && p[key] !== null && String(p[key]).trim() !== "") return p[key];
      if(item && item.case && item.case[key] !== undefined && item.case[key] !== null && String(item.case[key]).trim() !== "") return item.case[key];
      if(item && item.latest_evaluation && item.latest_evaluation[key] !== undefined && item.latest_evaluation[key] !== null && String(item.latest_evaluation[key]).trim() !== "") return item.latest_evaluation[key];
    }
    return fallback ?? "N/A";
  }

  function fmtTime(v){
    if(!v || v === "N/A") return "N/A";
    try{
      const d = new Date(v);
      if(!isNaN(d.getTime())) return d.toLocaleString();
    }catch(e){}
    return String(v);
  }

  function patientCard(item){
    const caseId = get(item, ["case_id"], "N/A");
    const patientName = get(item, ["patient_name"], "");
    const name = patientName && patientName !== "N/A" ? patientName : "Unnamed Patient";

    const age = get(item, ["age"], "N/A");
    const gender = get(item, ["gender"], "N/A");
    const pulse = get(item, ["pulse_bpm"], "N/A");
    const spo2 = get(item, ["spo2"], "N/A");
    const sbp = get(item, ["systolic_bp"], "N/A");
    const dbp = get(item, ["diastolic_bp"], "N/A");
    const chestPain = get(item, ["chest_pain"], "N/A");
    const status = get(item, ["status"], "N/A");
    const stage = get(item, ["journey_stage", "stage"], status);
    const decision = get(item, ["latest_decision_code", "decision_code"], "N/A");
    const updated = get(item, ["updated_at"], "N/A");

    return `
      <div data-safe-patient-card="1" style="
        border:1px solid rgba(255,255,255,.12);
        border-radius:18px;
        padding:14px;
        margin:12px 0;
        background:linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
        box-shadow:0 10px 28px rgba(0,0,0,.22);
      ">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap;">
          <div>
            <div style="font-size:20px;font-weight:900;color:#fff1eb;line-height:1.2;">${esc(name)}</div>
            <div style="font-size:12px;color:#aeb6c8;margin-top:4px;">Case ID: ${esc(caseId)}</div>
            <div style="font-size:12px;color:#aeb6c8;">Updated: ${esc(fmtTime(updated))}</div>
          </div>
          <div class="chips">
            <span class="chip blue">Status: ${esc(title(status))}</span>
            <span class="chip warn">Stage: ${esc(title(stage))}</span>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px;">
          <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${esc(age)} / ${esc(gender)}</div></div>
          <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
          <div class="patient-field"><div class="k">BP</div><div class="v">${esc(sbp)}/${esc(dbp)}</div></div>
          <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
          <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${esc(chestPain)}</div></div>
          <div class="patient-field"><div class="k">Decision</div><div class="v">${esc(title(decision))}</div></div>
        </div>
      </div>
    `;
  }

  async function fetchLatestCases(){
    try{
      const res = await fetch("/cases-latest?limit=30", {cache:"no-store"});
      if(!res.ok) return [];
      const data = await res.json();
      return data.items || [];
    }catch(e){
      console.error("Could not fetch latest cases", e);
      return [];
    }
  }

  function replaceVisibleCaseCards(items){
    const byCase = {};
    for(const item of items){
      const caseId = get(item, ["case_id"], "");
      if(caseId) byCase[caseId] = item;
    }

    const caseIds = Object.keys(byCase).sort(function(a,b){ return b.length - a.length; });
    if(!caseIds.length) return;

    const divs = Array.from(document.querySelectorAll("div"));

    for(const caseId of caseIds){
      const item = byCase[caseId];

      const matches = divs.filter(function(el){
        if(el.dataset && el.dataset.safePatientCard) return false;

        const txt = (el.innerText || "").trim();
        if(!txt.startsWith(caseId)) return false;
        if(!txt.includes("Updated:")) return false;

        // Avoid selected case panel and huge parent containers.
        if(txt.includes("Selected case command panel")) return false;
        if(txt.length > 1300) return false;

        return true;
      });

      for(const match of matches){
        let card = match;

        for(let i=0; i<4; i++){
          const parent = card.parentElement;
          if(!parent) break;

          const ptxt = (parent.innerText || "").trim();
          if(
            ptxt.includes(caseId) &&
            ptxt.includes("Updated:") &&
            ptxt.length < 1300 &&
            !ptxt.includes("Selected case command panel")
          ){
            card = parent;
          }else{
            break;
          }
        }

        if(card && !(card.dataset && card.dataset.safePatientCard)){
          card.innerHTML = patientCard(item);
          if(card.dataset) card.dataset.safePatientCard = "1";
        }
      }
    }
  }

  async function patchPatientCards(){
    const items = await fetchLatestCases();
    replaceVisibleCaseCards(items);
  }

  function boot(){
    patchPatientCards();
    setTimeout(patchPatientCards, 1000);
    setTimeout(patchPatientCards, 2500);
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", boot);
  }else{
    boot();
  }

  // Re-apply after old auto-refresh repaints list.
  setInterval(patchPatientCards, 5000);
})();
/* SAFE_PATIENT_CARD_PATCH_END */
</script>

</body>
</html>
"""

DASHBOARD_HTML = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>STEMI Workflow Dashboard</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <!-- System font stack for modern, clean look -->
  <style>
    :root{
      --bg:#0f1013;--bg2:#171922;--card:#1c1f29;--surface:#151821;--stroke:#2a2f3d;
      --text:#f3f4f7;--muted:#a8adbb;--accent:#ff8f6b;--accent2:#f7c66f;
      --ok:#78d7b0;--hub:#ff8f6b;--spoke:#f7c66f;--done:#78d7b0;--closed:#9fa7ba;--critical:#ff6b6b;
      --heading:#ffe1d6;--subheading:#c6ccd9;
      --font-display:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;
      --font-body:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;
      --font-mono:Consolas,monospace;
      --shadow:0 14px 30px rgba(0,0,0,.3)
    }
    *{box-sizing:border-box}
    body{
      margin:0;color:var(--text);font-family:var(--font-body);
      font-size:16px;
      background:radial-gradient(1100px 460px at 50% -12%, rgba(255,143,107,.14), transparent 62%),linear-gradient(160deg,var(--bg),var(--bg2));
      min-height:100vh
    }
    .wrap{max-width:1460px;margin:0 auto;padding:18px}
    .nav{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
    .nav a{text-decoration:none;color:var(--text);font-size:13px;font-weight:700;border:1px solid var(--stroke);padding:9px 13px;border-radius:999px;background:#161821;font-family:var(--font-body)}
    .hero{border:1px solid var(--stroke);border-radius:18px;background:var(--card);box-shadow:var(--shadow);padding:18px;display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap}
    .hero h1{margin:0;font-family:var(--font-display);font-size:2rem;letter-spacing:.01em;font-weight:800;color:var(--heading)}
    .small{font-size:12px;color:var(--subheading)}
    .pill{display:inline-flex;gap:8px;align-items:center;border:1px solid var(--stroke);border-radius:999px;background:#161821;padding:7px 10px;font-size:12px;color:var(--muted)}
    .pill.critical{color:#ffd1d1;border-color:#7a3a3a;background:rgba(127,34,34,.25)}
    .dot{width:8px;height:8px;border-radius:50%;background:var(--accent2)}
    .dot.live{background:var(--ok);box-shadow:0 0 0 0 rgba(99,217,179,.6);animation:pulse 1.8s infinite}
    .dot.red{background:var(--critical);box-shadow:0 0 0 0 rgba(255,107,107,.65);animation:pulseRed 1.3s infinite}
    @keyframes pulse{0%{box-shadow:0 0 0 0 rgba(99,217,179,.6)}70%{box-shadow:0 0 0 8px rgba(99,217,179,0)}100%{box-shadow:0 0 0 0 rgba(99,217,179,0)}}
    @keyframes pulseRed{0%{box-shadow:0 0 0 0 rgba(255,107,107,.65)}70%{box-shadow:0 0 0 9px rgba(255,107,107,0)}100%{box-shadow:0 0 0 0 rgba(255,107,107,0)}}
    .toolbar{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}
    button,select{border:1px solid var(--stroke);border-radius:12px;background:#161821;color:var(--text);padding:10px 12px;font-size:13px;font-family:var(--font-body)}
    button{cursor:pointer;font-weight:700;background:linear-gradient(120deg,rgba(255,143,107,.32),rgba(247,198,111,.18))}
    .dangerBtn{background:linear-gradient(120deg,rgba(255,107,107,.35),rgba(247,124,124,.16))}
    .legend{margin-top:12px;border:1px solid var(--stroke);border-radius:12px;background:#161821;padding:10px 12px;display:grid;grid-template-columns:repeat(2,minmax(220px,1fr));gap:8px 12px}
    .legendItem{font-size:12px;color:var(--muted)}
    .legendDot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px}
    .metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:14px}
    .metric{border:1px solid var(--stroke);border-radius:14px;background:var(--card);padding:12px}
    .metric .label{font-size:12px;color:var(--muted);font-weight:600}
    .metric .value{font-size:32px;line-height:1;font-weight:800;margin-top:6px;font-family:var(--font-display)}
    .metric.hub{border-left:3px solid var(--hub)}
    .metric.spoke{border-left:3px solid var(--spoke)}
    .metric.done{border-left:3px solid var(--done)}
    .metric.closed{border-left:3px solid var(--closed)}
    .vizCard,.impactCard,.alertCard{margin-top:14px;border:1px solid var(--stroke);border-radius:16px;background:var(--card);box-shadow:var(--shadow);padding:14px}
    .vizHeader{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
    .vizHeader h3{margin:0;font-family:var(--font-display);font-size:22px;color:var(--heading)}
    .vizSub{font-size:12px;color:var(--subheading)}
    .vizBars{margin-top:12px;display:grid;gap:10px}
    .vizRow{display:grid;grid-template-columns:170px 1fr 56px;gap:10px;align-items:center}
    .vizLabel{font-size:12px;color:var(--muted);font-weight:700}
    .vizTrack{height:12px;border-radius:999px;background:#151515;border:1px solid var(--stroke);overflow:hidden}
    .vizFill{height:100%;width:0%;border-radius:999px;transition:width .5s ease}
    .vizFill.hub{background:linear-gradient(90deg,#ff8f6b,#ffb08e)}
    .vizFill.spoke{background:linear-gradient(90deg,#f7c66f,#f9d897)}
    .vizFill.done{background:linear-gradient(90deg,#78d7b0,#99e2c6)}
    .vizFill.closed{background:linear-gradient(90deg,#b8b1a6,#a9a296)}
    .vizValue{font-family:var(--font-mono);font-size:12px;color:#d8d4cb;text-align:right}
    .impactGrid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
    .impactItem{border:1px solid var(--stroke);border-radius:12px;background:var(--surface);padding:10px}
    .impactLabel{font-size:12px;color:var(--muted)}
    .impactValue{font-size:18px;color:var(--heading);font-family:var(--font-display);font-weight:800;margin-top:4px}
    .alertFeed{display:grid;gap:10px}
    .alertRow{border:1px solid #6b3131;border-radius:12px;background:rgba(127,34,34,.22);padding:10px}
    .alertTitle{font-size:13px;font-weight:700;color:#ffd4d4}
    .grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;margin-top:14px}
    .card{border:1px solid var(--stroke);border-radius:18px;background:var(--card);box-shadow:var(--shadow);padding:14px}
    .card h2{margin:0 0 10px;font-size:24px;line-height:1.15;font-family:var(--font-display);font-weight:800;color:var(--heading)}
    .help{font-size:12px;color:var(--subheading);margin-bottom:8px}
    .caseCard{border:1px solid var(--stroke);border-radius:13px;background:var(--surface);padding:11px;margin:10px 0;transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease}
    .caseCard:hover{transform:translateY(-2px)}
    .caseCard.critical{border-color:#8b3434;background:rgba(127,34,34,.13);box-shadow:0 0 0 1px rgba(255,107,107,.15)}
    .caseCard.latest{outline:2px solid #ff7b7b}
    .caseName{font-family:var(--font-mono);font-size:16px;font-weight:700;letter-spacing:.2px}
    .metaLine{font-family:var(--font-mono);font-size:12px;color:#cdc9bf}
    .statusTag{display:inline-block;border-radius:999px;padding:3px 8px;font-size:11px;font-weight:700;border:1px solid}
    .statusTag.hub{color:var(--hub);border-color:#855341;background:rgba(255,143,107,.12)}
    .statusTag.spoke{color:var(--spoke);border-color:#857145;background:rgba(247,198,111,.12)}
    .statusTag.done{color:var(--done);border-color:#4d7e6a;background:rgba(120,215,176,.12)}
    .statusTag.closed{color:var(--closed);border-color:#606774;background:rgba(159,167,186,.12)}
    .empty{padding:10px;border-radius:10px;background:#171717;border:1px dashed #474747}
    .openLink{display:inline-block;margin-top:8px;color:#ffd8ca;text-decoration:none;border:1px solid #5b3a32;border-radius:999px;padding:4px 9px;font-size:11px}
    @media(max-width:1120px){.metrics{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}.impactGrid{grid-template-columns:1fr}}
    @media(max-width:700px){.metrics{grid-template-columns:1fr}.wrap{padding:10px}.legend{grid-template-columns:1fr}.card h2{font-size:24px}}
  </style>
</head>
<body>
<div class="wrap">
  <div class="nav"><a href="/ui/spoke">Spoke Desk</a><a href="/ui/hub">Hub Review</a><a href="/ui/dashboard">Dashboard</a><a href="/ui/hospital">Hospital Preparedness</a><a href="/ui/upload">ECG Upload Desk</a></div>
  <div class="hero">
    <div>
      <h1>Workflow Dashboard</h1>
      <div class="small">Ambulance ECG stream, AI alerts, hub-spoke workflow and decision tracking on one screen.</div>
      <div class="toolbar">
        <button onclick="loadAll()">Refresh all queues</button>
        <select id="liveMode"><option value="off">Live mode off</option><option value="on">Live mode on (10s)</option></select>
        <button class="dangerBtn" onclick="runEmergencyCase()">Run Emergency Case</button>
        <select id="networkMode" onchange="onNetworkModeChanged()"><option value="online">Online Mode</option><option value="offline">Offline Mode</option></select>
        <button onclick="retrySync()">Retry sync</button>
      </div>
      <div class="legend">
        <div class="legendItem"><span class="legendDot" style="background:var(--hub)"></span><strong>Needs hub review:</strong> waiting for cardiologist decision.</div>
        <div class="legendItem"><span class="legendDot" style="background:var(--spoke)"></span><strong>Needs spoke action:</strong> hub reviewed, spoke team must act.</div>
        <div class="legendItem"><span class="legendDot" style="background:var(--done)"></span><strong>Completed not closed:</strong> treatment done, closure pending.</div>
        <div class="legendItem"><span class="legendDot" style="background:var(--closed)"></span><strong>Closed:</strong> workflow finished and case closed.</div>
      </div>
    </div>
    <div>
      <div class="pill"><span id="liveDot" class="dot"></span><span id="liveLabel">Live updates paused</span></div>
      <div class="pill">Last refresh: <span id="lastRefresh">Never</span></div>
      <div class="pill">Next refresh: <span id="eta">-</span></div>
      <div id="networkBadge" class="pill">Network status loading...</div>
      <div id="syncBadge" class="pill">Pending sync: 0</div>
    </div>
  </div>
  <div class="metrics">
    <div class="metric hub"><div class="label">Needs Hub Review</div><div class="value" id="m1">0</div></div>
    <div class="metric spoke"><div class="label">Needs Spoke Action</div><div class="value" id="m2">0</div></div>
    <div class="metric done"><div class="label">Completed, Not Closed</div><div class="value" id="m3">0</div></div>
    <div class="metric closed"><div class="label">Closed Cases</div><div class="value" id="m4">0</div></div>
  </div>
  <div class="alertCard">
    <div class="vizHeader"><h3>Live Critical Alerts</h3><div class="vizSub">Auto-updated emergency signal feed from streaming ECG</div></div>
    <div id="alertFeed" class="alertFeed"><div class="small">No critical alerts yet.</div></div>
  </div>
  <div class="impactCard">
    <div class="vizHeader"><h3>Impact</h3><div class="vizSub">Expected operational impact after AI workflow enablement</div></div>
    <div class="impactGrid">
      <div class="impactItem"><div class="impactLabel">Diagnosis Time</div><div class="impactValue">15 min → 3 sec</div></div>
      <div class="impactItem"><div class="impactLabel">Rural Hospital Enablement</div><div class="impactValue">Yes</div></div>
      <div class="impactItem"><div class="impactLabel">Critical Decision Speed</div><div class="impactValue">Faster decisions enabled</div></div>
    </div>
  </div>
  <div class="vizCard">
    <div class="vizHeader">
      <h3>Queue Visualization</h3>
      <div class="vizSub">Live distribution of cases across workflow queues</div>
    </div>
    <div class="vizBars">
      <div class="vizRow"><div class="vizLabel">Needs Hub Review</div><div class="vizTrack"><div id="barHub" class="vizFill hub"></div></div><div id="barHubVal" class="vizValue">0%</div></div>
      <div class="vizRow"><div class="vizLabel">Needs Spoke Action</div><div class="vizTrack"><div id="barSpoke" class="vizFill spoke"></div></div><div id="barSpokeVal" class="vizValue">0%</div></div>
      <div class="vizRow"><div class="vizLabel">Completed, Not Closed</div><div class="vizTrack"><div id="barDone" class="vizFill done"></div></div><div id="barDoneVal" class="vizValue">0%</div></div>
      <div class="vizRow"><div class="vizLabel">Closed Cases</div><div class="vizTrack"><div id="barClosed" class="vizFill closed"></div></div><div id="barClosedVal" class="vizValue">0%</div></div>
    </div>
  </div>
  <div class="grid">
    <div class="card hub"><h2>Needs Hub Review <span class="statusTag hub">Hub Queue</span></h2><div class="help">Cases waiting for specialist review.</div><div id="q1" class="small">Loading...</div></div>
    <div class="card spoke"><h2>Needs Spoke Action <span class="statusTag spoke">Spoke Queue</span></h2><div class="help">Cases where spoke center must take the next step.</div><div id="q2" class="small">Loading...</div></div>
    <div class="card done"><h2>Completed, Not Closed <span class="statusTag done">Pending Closure</span></h2><div class="help">Treatment/workflow is done but case still open.</div><div id="q3" class="small">Loading...</div></div>
    <div class="card closed"><h2>Closed Cases <span class="statusTag closed">Archived</span></h2><div class="help">Cases fully completed and closed.</div><div id="q4" class="small">Loading...</div></div>
  </div>
</div>
<script>
let liveTimer = null;
let etaTimer = null;
let secondsRemaining = 0;
let liveAlerts = [];
let liveAlertMap = {};
let latestCriticalCaseId = null;
const LIVE_SECONDS = 10;
function esc(s){ return String(s ?? "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m])); }
function titleize(s){ return String(s || "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase()); }
function animateCount(id, to){
  const el = document.getElementById(id);
  const from = parseInt(el.textContent || "0", 10) || 0;
  if(from === to){ el.textContent = String(to); return; }
  let start = null;
  function step(ts){
    if(!start){ start = ts; }
    const p = Math.min((ts - start) / 380, 1);
    el.textContent = String(Math.round(from + ((to - from) * p)));
    if(p < 1){ requestAnimationFrame(step); }
  }
  requestAnimationFrame(step);
}
function setBar(fillId, labelId, count, total){
  const pct = total > 0 ? ((count / total) * 100) : 0;
  document.getElementById(fillId).style.width = pct.toFixed(1) + "%";
  document.getElementById(labelId).textContent = pct.toFixed(1) + "%";
}
function renderVisualization(c1, c2, c3, c4){
  const total = c1 + c2 + c3 + c4;
  setBar("barHub", "barHubVal", c1, total);
  setBar("barSpoke", "barSpokeVal", c2, total);
  setBar("barDone", "barDoneVal", c3, total);
  setBar("barClosed", "barClosedVal", c4, total);
}
function stampRefresh(){ document.getElementById("lastRefresh").textContent = new Date().toLocaleTimeString(); }
function tickEta(){
  if(secondsRemaining <= 0){ document.getElementById("eta").textContent = "syncing"; return; }
  document.getElementById("eta").textContent = secondsRemaining + "s";
  secondsRemaining -= 1;
}
function startEta(){ if(etaTimer){ clearInterval(etaTimer); } secondsRemaining = LIVE_SECONDS; tickEta(); etaTimer = setInterval(tickEta, 1000); }
function stopEta(){ if(etaTimer){ clearInterval(etaTimer); etaTimer = null; } document.getElementById("eta").textContent = "-"; }
function updateLiveBadge(on){
  document.getElementById("liveLabel").textContent = on ? "Live updates active" : "Live updates paused";
  document.getElementById("liveDot").classList.toggle("live", on);
}
async function fetchJson(url, options){
  const r = await fetch(url, options);
  const j = await r.json();
  if(!r.ok){ throw new Error(j.detail || ("Request failed: " + url)); }
  return j;
}
function renderAlertFeed(){
  const el = document.getElementById("alertFeed");
  if(!liveAlerts.length){
    el.innerHTML = '<div class="small">No critical alerts yet.</div>';
    return;
  }
  el.innerHTML = liveAlerts.slice(0, 8).map(a => `
    <div class="alertRow">
      <div class="alertTitle"><span class="dot red"></span>${esc(a.message || "Critical alert")} (${esc(a.case_id || "unknown")})</div>
      <div class="small">MI: ${esc(((Number(a.mi_probability || 0)) * 100).toFixed(1))}% | Critical rhythm: ${esc(((Number(a.critical_rhythm_probability || 0)) * 100).toFixed(1))}%</div>
      <div class="small">Updated: ${esc(a.updated_at || "N/A")} | ${a.pending_sync ? "Pending sync" : "Synced"}</div>
    </div>
  `).join("");
}
async function loadLiveAlerts(){
  const j = await fetchJson("/alerts/live");
  liveAlerts = j.items || [];
  liveAlertMap = {};
  for(const a of liveAlerts){ if(a.case_id){ liveAlertMap[a.case_id] = a; } }
  latestCriticalCaseId = liveAlerts.length ? liveAlerts[0].case_id : null;
  renderAlertFeed();
}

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

async function fetchStage(stage){
  return fetchJson("/queues/" + stage).catch(() => ({count:0,items:[]}));
}
function applyNetworkState(state){
  const online = !!state.network_online;
  document.getElementById("networkMode").value = online ? "online" : "offline";
  const nb = document.getElementById("networkBadge");
  const sb = document.getElementById("syncBadge");
  if(online){
    nb.className = "pill";
    nb.innerHTML = '<span class="dot live"></span>Online mode';
  }else{
    nb.className = "pill critical";
    nb.innerHTML = '<span class="dot red"></span>Low network detected';
  }
  const q = Number(state.offline_queue_size || 0);
  sb.textContent = q > 0 ? ("Pending sync: " + q + " (syncing when connection resumes)") : "Pending sync: 0";
}
async function refreshNetworkState(){
  const state = await fetchJson("/system/network-mode").catch(() => ({network_online:true,offline_queue_size:0}));
  applyNetworkState(state);
}
async function onNetworkModeChanged(){
  const online = document.getElementById("networkMode").value === "online";
  const state = await fetchJson("/system/network-mode", {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({online})
  }).catch(() => null);
  if(state){ applyNetworkState(state); }
  await loadAll();
}
async function retrySync(){
  await fetchJson("/system/retry-sync", {method:"POST"}).catch(() => null);
  await refreshNetworkState();
}
async function runEmergencyCase(){
  const r = await fetchJson("/demo/run-emergency-case", {method:"POST"}).catch(() => null);
  if(r && r.case_id){ latestCriticalCaseId = r.case_id; }
  await loadAll();
}

async function loadRecentPatientCases(){
  const el = document.getElementById("recentPatientCases");
  if(!el) return;

  try{
    const payload = await fetchJson("/cases-latest?limit=12");
    const items = payload.items || [];

    if(!items.length){
      el.innerHTML = '<div class="small">No recent patient cases found.</div>';
      return;
    }

    el.innerHTML = items.map(item => {
      if(typeof renderPatientDisplayCard === "function"){
        return renderPatientDisplayCard(item, "");
      }

      const p = item.payload || {};
      const name = p.patient_name || item.patient_name || "Unnamed Patient";
      const age = p.age || item.age || "N/A";
      const gender = p.gender || item.gender || "N/A";
      const pulse = p.pulse_bpm || item.pulse_bpm || "N/A";
      const spo2 = p.spo2 || item.spo2 || "N/A";

      return `
        <div class="patient-card">
          <div class="case-line">
            <div>
              <div class="patient-name">${esc(name)}</div>
              <div class="case-id-line">Case ID: ${esc(item.case_id)}</div>
              <div class="case-time">Updated: ${esc(item.updated_at || "N/A")}</div>
            </div>
            <div class="chips">${chip("Status: " + titleize(item.status || "N/A"), "blue")}</div>
          </div>
          <div class="patient-grid">
            <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${esc(age)} / ${esc(gender)}</div></div>
            <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
            <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
            <div class="patient-field"><div class="k">Status</div><div class="v">${esc(titleize(item.status || "N/A"))}</div></div>
          </div>
        </div>
      `;
    }).join("");
  }catch(e){
    console.error("Recent patient cases load failed:", e);
    el.innerHTML = '<div class="small">Could not load recent patient cases.</div>';
  }
}

async function loadAll(){
  await loadRecentPatientCases();
  const [hub, spoke, done, closed] = await Promise.all([
    fetchStage("awaiting_hub_review"),
    fetchStage("awaiting_spoke_action"),
    fetchStage("completed_not_closed"),
    fetchStage("closed"),
    loadLiveAlerts(),
    refreshNetworkState(),
  ]);
  renderQueue("q1", hub);
  renderQueue("q2", spoke);
  renderQueue("q3", done);
  renderQueue("q4", closed);
  const c1 = Number(hub.count || 0), c2 = Number(spoke.count || 0), c3 = Number(done.count || 0), c4 = Number(closed.count || 0);
  animateCount("m1", c1); animateCount("m2", c2); animateCount("m3", c3); animateCount("m4", c4);
  renderVisualization(c1, c2, c3, c4);
  stampRefresh();
  secondsRemaining = LIVE_SECONDS;
}
function applyLiveMode(){
  const on = document.getElementById("liveMode").value === "on";
  updateLiveBadge(on);
  if(liveTimer){ clearInterval(liveTimer); liveTimer = null; }
  if(on){ startEta(); loadAll(); liveTimer = setInterval(loadAll, LIVE_SECONDS * 1000); } else { stopEta(); }
}
document.getElementById("liveMode").addEventListener("change", applyLiveMode);
applyLiveMode();
loadAll();
</script>







<script>
/* SAFE_PATIENT_CARD_PATCH_START */
(function(){
  function esc(s){
    return String(s ?? "").replace(/[&<>"']/g, function(m){
      return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m];
    });
  }

  function title(s){
    return String(s || "N/A").replace(/_/g, " ").replace(/\b\w/g, function(c){ return c.toUpperCase(); });
  }

  function payloadOf(item){
    return item && (item.payload || item.case_payload || (item.case && item.case.payload)) || {};
  }

  function get(item, keys, fallback){
    const p = payloadOf(item);
    for(const key of keys){
      if(item && item[key] !== undefined && item[key] !== null && String(item[key]).trim() !== "") return item[key];
      if(p && p[key] !== undefined && p[key] !== null && String(p[key]).trim() !== "") return p[key];
      if(item && item.case && item.case[key] !== undefined && item.case[key] !== null && String(item.case[key]).trim() !== "") return item.case[key];
      if(item && item.latest_evaluation && item.latest_evaluation[key] !== undefined && item.latest_evaluation[key] !== null && String(item.latest_evaluation[key]).trim() !== "") return item.latest_evaluation[key];
    }
    return fallback ?? "N/A";
  }

  function fmtTime(v){
    if(!v || v === "N/A") return "N/A";
    try{
      const d = new Date(v);
      if(!isNaN(d.getTime())) return d.toLocaleString();
    }catch(e){}
    return String(v);
  }

  function patientCard(item){
    const caseId = get(item, ["case_id"], "N/A");
    const patientName = get(item, ["patient_name"], "");
    const name = patientName && patientName !== "N/A" ? patientName : "Unnamed Patient";

    const age = get(item, ["age"], "N/A");
    const gender = get(item, ["gender"], "N/A");
    const pulse = get(item, ["pulse_bpm"], "N/A");
    const spo2 = get(item, ["spo2"], "N/A");
    const sbp = get(item, ["systolic_bp"], "N/A");
    const dbp = get(item, ["diastolic_bp"], "N/A");
    const chestPain = get(item, ["chest_pain"], "N/A");
    const status = get(item, ["status"], "N/A");
    const stage = get(item, ["journey_stage", "stage"], status);
    const decision = get(item, ["latest_decision_code", "decision_code"], "N/A");
    const updated = get(item, ["updated_at"], "N/A");

    return `
      <div data-safe-patient-card="1" style="
        border:1px solid rgba(255,255,255,.12);
        border-radius:18px;
        padding:14px;
        margin:12px 0;
        background:linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
        box-shadow:0 10px 28px rgba(0,0,0,.22);
      ">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap;">
          <div>
            <div style="font-size:20px;font-weight:900;color:#fff1eb;line-height:1.2;">${esc(name)}</div>
            <div style="font-size:12px;color:#aeb6c8;margin-top:4px;">Case ID: ${esc(caseId)}</div>
            <div style="font-size:12px;color:#aeb6c8;">Updated: ${esc(fmtTime(updated))}</div>
          </div>
          <div class="chips">
            <span class="chip blue">Status: ${esc(title(status))}</span>
            <span class="chip warn">Stage: ${esc(title(stage))}</span>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px;">
          <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${esc(age)} / ${esc(gender)}</div></div>
          <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
          <div class="patient-field"><div class="k">BP</div><div class="v">${esc(sbp)}/${esc(dbp)}</div></div>
          <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
          <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${esc(chestPain)}</div></div>
          <div class="patient-field"><div class="k">Decision</div><div class="v">${esc(title(decision))}</div></div>
        </div>
      </div>
    `;
  }

  async function fetchLatestCases(){
    try{
      const res = await fetch("/cases-latest?limit=30", {cache:"no-store"});
      if(!res.ok) return [];
      const data = await res.json();
      return data.items || [];
    }catch(e){
      console.error("Could not fetch latest cases", e);
      return [];
    }
  }

  function replaceVisibleCaseCards(items){
    const byCase = {};
    for(const item of items){
      const caseId = get(item, ["case_id"], "");
      if(caseId) byCase[caseId] = item;
    }

    const caseIds = Object.keys(byCase).sort(function(a,b){ return b.length - a.length; });
    if(!caseIds.length) return;

    const divs = Array.from(document.querySelectorAll("div"));

    for(const caseId of caseIds){
      const item = byCase[caseId];

      const matches = divs.filter(function(el){
        if(el.dataset && el.dataset.safePatientCard) return false;

        const txt = (el.innerText || "").trim();
        if(!txt.startsWith(caseId)) return false;
        if(!txt.includes("Updated:")) return false;

        // Avoid selected case panel and huge parent containers.
        if(txt.includes("Selected case command panel")) return false;
        if(txt.length > 1300) return false;

        return true;
      });

      for(const match of matches){
        let card = match;

        for(let i=0; i<4; i++){
          const parent = card.parentElement;
          if(!parent) break;

          const ptxt = (parent.innerText || "").trim();
          if(
            ptxt.includes(caseId) &&
            ptxt.includes("Updated:") &&
            ptxt.length < 1300 &&
            !ptxt.includes("Selected case command panel")
          ){
            card = parent;
          }else{
            break;
          }
        }

        if(card && !(card.dataset && card.dataset.safePatientCard)){
          card.innerHTML = patientCard(item);
          if(card.dataset) card.dataset.safePatientCard = "1";
        }
      }
    }
  }

  async function patchPatientCards(){
    const items = await fetchLatestCases();
    replaceVisibleCaseCards(items);
  }

  function boot(){
    patchPatientCards();
    setTimeout(patchPatientCards, 1000);
    setTimeout(patchPatientCards, 2500);
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", boot);
  }else{
    boot();
  }

  // Re-apply after old auto-refresh repaints list.
  setInterval(patchPatientCards, 5000);
})();
/* SAFE_PATIENT_CARD_PATCH_END */
</script>

</body>
</html>
"""


@app.get("/ui/spoke", response_class=HTMLResponse)
def ui_spoke() -> str:
    return SPOKE_HTML


@app.get("/ui/hub", response_class=HTMLResponse)
def ui_hub() -> str:
    return HUB_HTML


@app.get("/ui/dashboard", response_class=HTMLResponse)
def ui_dashboard() -> str:
    return DASHBOARD_HTML


@app.get("/ui", response_class=HTMLResponse)
def ui_root() -> str:
    return SPOKE_HTML

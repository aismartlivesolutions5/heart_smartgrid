
from __future__ import annotations

from fastapi.responses import HTMLResponse

from app.runtime.stemi_ecg_multilabel_integrated_api import app

HOSPITAL_HTML = r"""
<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Hospital Preparedness Interface</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    :root{
      --bg:#0f1013; --card:#1c1f29; --card2:#1f2230; --stroke:#2a2f3d;
      --text:#f3f4f7; --muted:#a8adbb; --ok:#78d7b0; --warn:#f7c66f; --bad:#ff9e9e; --blue:#ff8f6b;
      --panel:#151821;
    }
    *{box-sizing:border-box}
    body{
      margin:0;font-family:"Outfit","Segoe UI",Arial,sans-serif;color:var(--text);
      background:radial-gradient(1100px 480px at 50% -12%, rgba(255,143,107,.14), transparent 62%),
                 linear-gradient(160deg, var(--bg) 0%, #171922 100%);
    }
    .wrap{max-width:1680px;margin:0 auto;padding:20px}
    .nav{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
    .nav a{color:var(--text);text-decoration:none;border:1px solid var(--stroke);padding:8px 12px;border-radius:999px;background:var(--panel)}
    .hero,.card{background:linear-gradient(180deg,var(--card),var(--card2));border:1px solid var(--stroke);border-radius:18px;padding:16px;box-shadow:0 12px 28px rgba(0,0,0,.22)}
    .hero{margin-bottom:16px}
    .hero h1{margin:0 0 8px;font-size:28px}
    .small{font-size:12px;color:var(--muted)}
    .toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}
    .toolbar button,.toolbar select,.toolbar input,.btn{
      border:1px solid var(--stroke);border-radius:12px;background:var(--panel);color:var(--text);padding:10px 12px;font-size:14px
    }
    .toolbar button,.btn{background:linear-gradient(120deg,rgba(255,143,107,.28),rgba(247,198,111,.16))}
    button,.btn{cursor:pointer}
    .grid{display:grid;grid-template-columns:0.95fr 1.05fr 1.1fr;gap:16px}
    .sectionTitle{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
    .sectionTitle h2,.sectionTitle h3{margin:0}
    .alertList,.caseList{display:flex;flex-direction:column;gap:10px;max-height:730px;overflow:auto;padding-right:4px}
    .alertCard,.caseCard,.miniCard{
      border:1px solid rgba(255,255,255,.08);border-radius:14px;padding:12px;background:var(--panel)
    }
    .alertCard.critical,.caseCard.critical{border-color:#8b3434;background:rgba(127,34,34,.2)}
    .alertCard.active,.caseCard.active{outline:2px solid #ff8f6b}
    .pulseRed{display:inline-block;width:9px;height:9px;border-radius:50%;background:#ff6b6b;box-shadow:0 0 0 0 rgba(255,107,107,.7);animation:pulseRed 1.3s infinite;margin-right:6px}
    @keyframes pulseRed{0%{box-shadow:0 0 0 0 rgba(255,107,107,.65)}70%{box-shadow:0 0 0 9px rgba(255,107,107,0)}100%{box-shadow:0 0 0 0 rgba(255,107,107,0)}}
    .alertTop,.caseTop{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}
    .caseId{font-weight:700}
    .chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
    .chip{display:inline-block;padding:6px 10px;border-radius:999px;border:1px solid var(--stroke);background:#0a1327;font-size:12px}
    .chip.ok{color:var(--ok);border-color:#206e52}
    .chip.warn{color:var(--warn);border-color:#7a5d14}
    .chip.bad{color:var(--bad);border-color:#7d2c2c}
    .chip.blue{color:var(--blue);border-color:#855341}
    .chip.ghost{color:var(--muted);border-color:#4d5362}
    .muted{color:var(--muted)}
    .detailGrid{display:grid;grid-template-columns:1fr;gap:12px}
    .detailRow{display:grid;grid-template-columns:180px 1fr;gap:10px}
    .detailRow div:first-child{color:var(--muted)}
    .panel{border:1px solid rgba(255,255,255,.08);border-radius:14px;padding:12px;background:var(--panel)}
    .actionGrid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
    textarea,input,select{
      width:100%;border:1px solid var(--stroke);border-radius:12px;background:#161821;color:var(--text);padding:10px 12px;font-size:14px
    }
    textarea{min-height:72px;resize:vertical}
    table{width:100%;border-collapse:collapse}
    th,td{border-bottom:1px solid rgba(255,255,255,.08);padding:8px;text-align:left;font-size:13px;vertical-align:top}
    th{color:var(--muted);font-weight:600}
    .statusline{margin-top:8px;font-size:13px}
    .good{color:var(--ok)} .warnText{color:var(--warn)} .badText{color:var(--bad)}
    .telemetry{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
    .telemetry .miniCard strong{display:block;font-size:22px;margin-top:4px}
    @media (max-width:1400px){
      .grid{grid-template-columns:1fr}
      .telemetry{grid-template-columns:repeat(2,1fr)}
    }
  </style>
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

  <div class="hero">
    <h1>Hospital Preparedness Interface</h1>
    <div class="small">Central command view for hospitals and cardiologists showing AI alerts, ECG interpretation, workflow status, case telemetry snapshot, timeline, and triage actions.</div>
    <div class="toolbar">
      <button onclick="refreshAll()">Refresh now</button>
      <button onclick="runEmergencyCase()">Run Emergency Case</button>
      <label class="small">Auto-refresh</label>
      <select id="autoRefresh">
        <option value="off">Off</option>
        <option value="5" selected>Every 5 sec</option>
        <option value="10">Every 10 sec</option>
      </select>
      <label class="small">Network mode</label>
      <select id="networkMode" onchange="setNetworkMode()">
        <option value="online">Online Mode</option>
        <option value="offline">Offline Mode</option>
      </select>
      <button onclick="retrySync()">Retry sync</button>
      <div class="small" id="networkBadge">Network: loading...</div>
      <div class="small" id="syncBadge">Pending sync: 0</div>
      <label class="small">Stage filter</label>
      <select id="stageFilter" onchange="renderCaseList()">
        <option value="all">All active stages</option>
        <option value="awaiting_hub_review">Awaiting hub review</option>
        <option value="awaiting_spoke_action">Awaiting spoke action</option>
        <option value="completed_not_closed">Completed not closed</option>
        <option value="closed">Closed</option>
      </select>
      <label class="small">Sort</label>
      <select id="sortMode" onchange="renderCaseList()">
        <option value="severity">Severity first</option>
        <option value="updated">Latest updated first</option>
      </select>
      <div id="globalStatus" class="statusline muted">Waiting.</div>
    </div>
  </div>

  <div class="grid">
    <div class="card">
      <div class="sectionTitle">
        <h2>Live alert board</h2>
        <div class="small" id="alertCounts">No data yet.</div>
      </div>
      <div id="alertList" class="alertList">
        <div class="alertCard"><div class="small">Loading alerts...</div></div>
      </div>
    </div>

    <div class="card">
      <div class="sectionTitle">
        <h2>Patient / case list</h2>
        <div class="small" id="caseCounts">No data yet.</div>
      </div>
      <div id="caseList" class="caseList">
        <div class="caseCard"><div class="small">Loading cases...</div></div>
      </div>
    </div>

    <div class="card">
      <div class="sectionTitle">
        <h2>Selected case command panel</h2>
        <div class="small" id="selectedCaseHint">No case selected.</div>
      </div>

      <div class="detailGrid">
        <div class="panel">
          <h3 style="margin:0 0 10px">Current alert summary</h3>
          <div id="summaryPanel" class="small">Select a case from the alert board or case list.</div>
        </div>

        <div class="panel">
          <h3 style="margin:0 0 10px">Telemetry snapshot</h3>
          <div id="telemetryPanel" class="telemetry">
            <div class="miniCard"><div class="small">Pulse BPM</div><strong>--</strong></div>
            <div class="miniCard"><div class="small">Systolic BP</div><strong>--</strong></div>
            <div class="miniCard"><div class="small">Diastolic BP</div><strong>--</strong></div>
            <div class="miniCard"><div class="small">SpO2</div><strong>--</strong></div>
          </div>
          <div class="small" style="margin-top:8px">Current system shows the latest saved case vitals snapshot, not a live telemetry stream.</div>
        </div>

        <div class="panel">
          <h3 style="margin:0 0 10px">ECG interpretation</h3>
          <div id="ecgPanel" class="small">No ECG interpretation loaded yet.</div>
        </div>

        <div class="panel">
          <h3 style="margin:0 0 10px">Workflow reasoning</h3>
          <div id="workflowPanel" class="small">No workflow reasoning loaded yet.</div>
        </div>

        <div class="panel">
          <h3 style="margin:0 0 10px">Cardiologist triage actions</h3>
          <div class="detailGrid">
            <div class="detailRow"><div>Selected case</div><div id="selectedCaseId">None</div></div>
            <div class="actionGrid">
              <button class="btn" onclick="quickHubDecision('approve_thrombolysis', true)">Approve thrombolysis</button>
              <button class="btn" onclick="quickHubDecision('reject_thrombolysis', false)">Reject thrombolysis</button>
              <button class="btn" onclick="quickHubDecision('repeat_ecg', null)">Repeat ECG</button>
              <button class="btn" onclick="quickHubDecision('transfer_immediately', null)">Transfer immediately</button>
            </div>
            <button class="btn" onclick="pushSelectedCaseToGovernment()">Send to Government System</button>
            <div class="actionGrid">
              <input id="reviewerName" value="Dr. Meera Rao" placeholder="Reviewer name" />
              <input id="reviewerRole" value="Hub Cardiologist" placeholder="Reviewer role" />
            </div>
            <textarea id="reviewerRemarks">Preparedness dashboard review submitted.</textarea>
            <div id="triageStatus" class="statusline muted">No action submitted yet.</div>
          </div>
        </div>

        <div class="panel">
          <h3 style="margin:0 0 10px">Timeline</h3>
          <div id="timelinePanel" class="small">No timeline loaded yet.</div>
        </div>
      </div>
    </div>
  </div>
</div>

<script>
let allCases = [];
let selectedCaseId = null;
let refreshTimer = null;
let liveAlertsByCase = {};
let latestAlertCaseId = null;

function esc(s){ return String(s ?? "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m])); }
function titleize(s){ return String(s || "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase()); }
function chip(label, kind="blue"){ return `<span class="chip ${kind}">${esc(label)}</span>`; }
function pct(v){ if(v===null || v===undefined || Number.isNaN(Number(v))) return "N/A"; return (Number(v)*100).toFixed(1) + "%"; }

function friendlyDecision(code){
  const m = {
    eligible_after_hub_approval: "Potential thrombolysis candidate after hub approval",
    hub_review_required: "Hub cardiologist review required",
    do_not_thrombolyse_at_spoke: "Do not thrombolyse at spoke",
    repeat_ecg_observe: "Repeat ECG and observe",
    transfer_for_primary_pci: "Transfer for primary PCI"
  };
  return m[code] || titleize(code);
}
function friendlyStage(stage){
  const m = {
    awaiting_hub_review: "Awaiting hub review",
    awaiting_spoke_action: "Awaiting spoke action",
    completed_not_closed: "Completed, not closed",
    closed: "Closed"
  };
  return m[stage] || titleize(stage);
}
function friendlyAction(code){
  const m = {
    thrombolysis_given_after_hub_approval: "Thrombolysis given after hub approval",
    thrombolysis_not_given: "Thrombolysis not given",
    transfer_initiated: "Transfer initiated",
    repeat_ecg_done: "Repeat ECG done",
    observation_continued: "Observation continued",
    case_closed: "Case closed"
  };
  return m[code] || titleize(code);
}
function severityRank(item){
  const summary = item.summary || {};
  const severity = summary.ecg_severity || "";
  if(severity === "critical_emergency") return 1;
  if(severity === "high_mi_risk") return 2;
  if(severity === "significant_rhythm_abnormality") return 3;
  if(severity === "structural_pattern_abnormality") return 4;
  if(item.journey_stage === "awaiting_hub_review") return 5;
  if(item.journey_stage === "awaiting_spoke_action") return 6;
  if(item.journey_stage === "completed_not_closed") return 7;
  return 99;
}
function severityChipKind(item){
  if(liveAlertsByCase[item.case_id]) return "bad";
  const severity = (item.summary || {}).ecg_severity || "";
  if(severity === "critical_emergency") return "bad";
  if(severity === "high_mi_risk") return "warn";
  if(severity === "significant_rhythm_abnormality") return "warn";
  if(severity === "structural_pattern_abnormality") return "blue";
  if(severity === "likely_normal_pattern") return "ok";
  return "ghost";
}
async function loadLiveAlerts(){
  const r = await fetch("/alerts/live");
  const j = await r.json();
  liveAlertsByCase = {};
  latestAlertCaseId = null;
  for(const item of (j.items || [])){
    if(item.case_id){
      liveAlertsByCase[item.case_id] = item;
      if(!latestAlertCaseId){ latestAlertCaseId = item.case_id; }
    }
  }
}
async function refreshNetworkMode(){
  const r = await fetch("/system/network-mode");
  const j = await r.json();
  const online = !!j.network_online;
  document.getElementById("networkMode").value = online ? "online" : "offline";
  document.getElementById("networkBadge").textContent = online ? "Network: online" : "Low network detected";
  document.getElementById("syncBadge").textContent = "Pending sync: " + String(j.offline_queue_size || 0);
}
async function setNetworkMode(){
  const online = document.getElementById("networkMode").value === "online";
  await fetch("/system/network-mode", {
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body: JSON.stringify({online})
  });
  await refreshNetworkMode();
}
async function retrySync(){
  await fetch("/system/retry-sync", {method:"POST"});
  await refreshNetworkMode();
}
async function runEmergencyCase(){
  await fetch("/demo/run-emergency-case", {method:"POST"});
  await refreshAll();
}
function stageChipKind(stage){
  if(stage === "awaiting_hub_review") return "warn";
  if(stage === "awaiting_spoke_action") return "blue";
  if(stage === "completed_not_closed") return "ok";
  if(stage === "closed") return "ghost";
  return "ghost";
}
async function fetchJson(url){
  const r = await fetch(url);
  const j = await r.json();
  if(!r.ok) throw new Error(j.detail || ("Request failed for " + url));
  return j;
}
async function loadQueues(){
  const stages = ["awaiting_hub_review", "awaiting_spoke_action", "completed_not_closed", "closed"];
  const results = await Promise.all(stages.map(stage => fetchJson("/queues/" + stage).catch(() => ({items:[]}))));
  let items = [];
  for(let i=0;i<stages.length;i++){
    for(const item of (results[i].items || [])){
      items.push({...item, journey_stage: item.journey_stage || stages[i]});
    }
  }
  return items;
}
async function enrichCase(item){
  const caseId = item.case_id;
  try{
    const [journey, timeline] = await Promise.all([
      fetchJson("/cases/" + encodeURIComponent(caseId) + "/journey"),
      fetchJson("/cases/" + encodeURIComponent(caseId) + "/full-timeline").catch(() => ({timeline:[]}))
    ]);

    const payload = (journey.case && journey.case.payload) || {};
    const evalObj = journey.latest_evaluation || {};
    const result = evalObj.result || {};
    const ecg = payload.ecg_multilabel_prediction || null;

    return {
      ...item,
      payload,
      journey,
      timeline: timeline.timeline || [],
      summary: {
        headline: evalObj.headline || "No evaluation headline",
        decision_code: evalObj.decision_code || "",
        decision_text: friendlyDecision(evalObj.decision_code || ""),
        effective_probable_stemi: payload.effective_probable_stemi,
        effective_stemi_probability: payload.effective_stemi_probability,
        ecg_readable_summary: ecg ? ecg.readable_summary : "",
        ecg_top_condition: ecg ? (ecg.top_condition_readable || ecg.top_condition || "") : "",
        ecg_severity: ecg ? (ecg.severity_band || "") : "",
        ecg_probabilities: ecg ? (ecg.probabilities || {}) : {},
        ecg_thresholds: ecg ? (ecg.thresholds || {}) : {},
        ecg_predicted_positive_labels: ecg ? (ecg.predicted_positive_labels || {}) : {},
        ecg_explainability: ecg ? (ecg.explainability || {}) : {},
        symptom_to_ecg_minutes: result.symptom_to_ecg_minutes,
        within_window: result.within_routine_fibrinolysis_window,
        has_absolute_ci: result.has_absolute_ci,
        has_relative_ci: result.has_relative_ci,
        reasons: result.reasons || [],
        action_items: result.action_items || []
      }
    };
  }catch(_e){
    return {
      ...item,
      payload: {},
      journey: null,
      timeline: [],
      summary: {
        headline: "Unable to load case details",
        decision_code: "",
        decision_text: "",
        effective_probable_stemi: null,
        effective_stemi_probability: null,
        ecg_readable_summary: "",
        ecg_top_condition: "",
        ecg_severity: "",
        ecg_probabilities: {},
        ecg_thresholds: {},
        ecg_predicted_positive_labels: {},
        ecg_explainability: {},
        symptom_to_ecg_minutes: null,
        within_window: null,
        has_absolute_ci: null,
        has_relative_ci: null,
        reasons: [],
        action_items: []
      }
    };
  }
}
async function refreshAll(){
  setGlobalStatus("Refreshing hospital dashboard...", "warnText");
  try{
    await Promise.all([loadLiveAlerts(), refreshNetworkMode()]);
    const queueItems = await loadQueues();
    allCases = await Promise.all(queueItems.map(enrichCase));
    renderAlertBoard();
    renderCaseList();
    const latestIncoming = latestAlertCaseId ? allCases.find(x => x.case_id === latestAlertCaseId) : null;
    if(latestIncoming){
      renderSelectedCase(latestIncoming);
    }else if(selectedCaseId){
      const found = allCases.find(x => x.case_id === selectedCaseId);
      if(found) renderSelectedCase(found);
    }
    updateCounts();
    setGlobalStatus("Hospital dashboard refreshed.", "good");
  }catch(e){
    setGlobalStatus(String(e), "badText");
  }
}
function setGlobalStatus(text, klass="muted"){
  const el = document.getElementById("globalStatus");
  el.className = "statusline " + klass;
  el.textContent = text;
}
function setTriageStatus(text, klass="muted"){
  const el = document.getElementById("triageStatus");
  el.className = "statusline " + klass;
  el.textContent = text;
}
function getFilteredCases(){
  let cases = [...allCases];
  const stageFilter = document.getElementById("stageFilter").value;
  if(stageFilter !== "all"){
    cases = cases.filter(x => x.journey_stage === stageFilter);
  }
  const sortMode = document.getElementById("sortMode").value;
  if(sortMode === "severity"){
    cases.sort((a,b) => {
      const ra = severityRank(a), rb = severityRank(b);
      if(ra !== rb) return ra - rb;
      return String(b.updated_at || "").localeCompare(String(a.updated_at || ""));
    });
  }else{
    cases.sort((a,b) => String(b.updated_at || "").localeCompare(String(a.updated_at || "")));
  }
  return cases;
}
function updateCounts(){
  const awaitingHub = allCases.filter(x => x.journey_stage === "awaiting_hub_review").length;
  const awaitingSpoke = allCases.filter(x => x.journey_stage === "awaiting_spoke_action").length;
  const completed = allCases.filter(x => x.journey_stage === "completed_not_closed").length;
  const closed = allCases.filter(x => x.journey_stage === "closed").length;
  document.getElementById("alertCounts").textContent = `Hub review: ${awaitingHub} | Spoke action: ${awaitingSpoke} | Completed: ${completed} | Closed: ${closed}`;
  document.getElementById("caseCounts").textContent = `${getFilteredCases().length} cases shown`;
}
function renderAlertBoard(){
  const board = document.getElementById("alertList");
  const urgent = [...allCases]
    .filter(x => x.journey_stage !== "closed")
    .sort((a,b) => severityRank(a) - severityRank(b))
    .slice(0, 20);
  if(!urgent.length){
    board.innerHTML = `<div class="alertCard"><div class="small">No active alerts right now.</div></div>`;
    return;
  }
  board.innerHTML = urgent.map(item => {
    const s = item.summary || {};
    const isCritical = !!liveAlertsByCase[item.case_id];
    const active = selectedCaseId === item.case_id ? " active" : "";
    return `
      <div class="alertCard${active}${isCritical ? " critical" : ""}" onclick="selectCase('${esc(item.case_id)}')">
        <div class="alertTop">
          <div>
            <div class="caseId">${isCritical ? '<span class="pulseRed"></span>' : ''}${esc(item.case_id)}</div>
            <div class="small">${esc(s.headline || "No headline")}</div>
          </div>
          <div>${chip(friendlyStage(item.journey_stage), stageChipKind(item.journey_stage))}</div>
        </div>
        <div class="chips">
          ${chip("Severity: " + titleize(s.ecg_severity || "unknown"), severityChipKind(item))}
          ${chip("Decision: " + (s.decision_text || "N/A"), "blue")}
          ${chip("Probability: " + pct(s.effective_stemi_probability), "ghost")}
        </div>
      </div>
    `;
  }).join("");
}
function renderCaseList(){
  const list = document.getElementById("caseList");
  const cases = getFilteredCases();
  if(!cases.length){
    list.innerHTML = `<div class="caseCard"><div class="small">No cases match the current filter.</div></div>`;
    return;
  }
  list.innerHTML = cases.map(item => {
    const s = item.summary || {};
    const isCritical = !!liveAlertsByCase[item.case_id];
    const active = selectedCaseId === item.case_id ? " active" : "";
    return `
      <div class="caseCard${active}${isCritical ? " critical" : ""}" onclick="selectCase('${esc(item.case_id)}')">
        <div class="caseTop">
          <div>
            <div class="caseId">${isCritical ? '<span class="pulseRed"></span>' : ''}${esc(item.case_id)}</div>
            <div class="small">Updated: ${esc(item.updated_at || "N/A")}</div>
          </div>
          <div>${chip(friendlyStage(item.journey_stage), stageChipKind(item.journey_stage))}</div>
        </div>
        <div class="chips">
          ${chip("Top ECG: " + (s.ecg_top_condition || "N/A"), "blue")}
          ${chip("Severity: " + titleize(s.ecg_severity || "unknown"), severityChipKind(item))}
          ${chip("Workflow: " + (s.effective_probable_stemi ? "Positive" : "Not STEMI-positive"), s.effective_probable_stemi ? "warn" : "ok")}
        </div>
      </div>
    `;
  }).join("");
}
function renderSelectedCase(item){
  selectedCaseId = item.case_id;
  document.getElementById("selectedCaseHint").textContent = `Viewing ${item.case_id}`;
  document.getElementById("selectedCaseId").textContent = item.case_id;
  renderAlertBoard();
  renderCaseList();

  const payload = item.payload || {};
  const summary = item.summary || {};
  const journey = item.journey || {};
  const latestHub = journey.latest_hub_review;
  const latestFinal = journey.latest_final_action;

  document.getElementById("summaryPanel").innerHTML = `
    <div class="detailRow"><div>Headline</div><div>${esc(summary.headline || "N/A")}</div></div>
    <div class="detailRow"><div>Decision</div><div>${esc(summary.decision_text || "N/A")}</div></div>
    <div class="detailRow"><div>Journey stage</div><div>${esc(friendlyStage(item.journey_stage))}</div></div>
    <div class="detailRow"><div>Workflow probability</div><div>${esc(pct(summary.effective_stemi_probability))}</div></div>
    <div class="chips" style="margin-top:8px">
      ${chip("Within window: " + (summary.within_window ? "Yes" : "No"), summary.within_window ? "ok" : "bad")}
      ${chip("Absolute CI: " + (summary.has_absolute_ci ? "Yes" : "No"), summary.has_absolute_ci ? "bad" : "ok")}
      ${chip("Relative CI: " + (summary.has_relative_ci ? "Yes" : "No"), summary.has_relative_ci ? "warn" : "ok")}
      ${chip("Symptom to ECG: " + String(summary.symptom_to_ecg_minutes ?? "N/A") + " min", "ghost")}
    </div>
    ${latestHub ? `<div class="small" style="margin-top:8px">Latest hub review: ${esc(titleize(latestHub.decision || ""))} by ${esc(latestHub.reviewer_name || "N/A")}</div>` : ""}
    ${latestFinal ? `<div class="small" style="margin-top:4px">Latest final action: ${esc(friendlyAction(latestFinal.action_code || ""))}</div>` : ""}
  `;

  const pulse = payload.pulse_bpm ?? payload.pulse ?? "--";
  const sys = payload.systolic_bp ?? payload.bp_sys ?? "--";
  const dia = payload.diastolic_bp ?? payload.bp_dia ?? "--";
  const spo2 = payload.spo2 ?? "--";
  document.getElementById("telemetryPanel").innerHTML = `
    <div class="miniCard"><div class="small">Pulse BPM</div><strong>${esc(pulse)}</strong></div>
    <div class="miniCard"><div class="small">Systolic BP</div><strong>${esc(sys)}</strong></div>
    <div class="miniCard"><div class="small">Diastolic BP</div><strong>${esc(dia)}</strong></div>
    <div class="miniCard"><div class="small">SpO2</div><strong>${esc(spo2)}</strong></div>
  `;

  const probs = summary.ecg_probabilities || {};
  const thrs = summary.ecg_thresholds || {};
  const preds = summary.ecg_predicted_positive_labels || {};
  const explain = summary.ecg_explainability || {};
  const explainReasons = Array.isArray(explain.reasons) ? explain.reasons : [];
  const nextSteps = Array.isArray(explain.recommended_next_steps) ? explain.recommended_next_steps : [];
  const confidenceNote = explain.confidence_note || "";
  const llmStatus = explain.llm_status || "unknown";
  const fallbackReason = explain.fallback_reason || "";
  const explainSource = explain.source || "unknown";
  const rows = Object.keys(probs).map(label => `
    <tr>
      <td>${esc(titleize(label))}</td>
      <td>${esc(pct(probs[label]))}</td>
      <td>${esc(String(thrs[label] ?? "N/A"))}</td>
      <td>${preds[label] ? "Positive" : "Negative"}</td>
    </tr>
  `).join("");
  document.getElementById("ecgPanel").innerHTML = `
    <div><strong>${esc(summary.ecg_top_condition || "ECG summary unavailable")}</strong></div>
    <div style="margin-top:6px">${esc(summary.ecg_readable_summary || "No ECG summary available.")}</div>
    <div class="chips">
      ${chip("Severity: " + titleize(summary.ecg_severity || "unknown"), severityChipKind(item))}
      ${chip("Probable STEMI: " + (summary.effective_probable_stemi ? "Yes" : "No"), summary.effective_probable_stemi ? "warn" : "ok")}
    </div>
    ${explainReasons.length ? `<div style="margin-top:10px"><strong>AI Reasoning</strong><ul>${explainReasons.map(x=>`<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
    ${confidenceNote ? `<div class="small">Confidence: ${esc(confidenceNote)}</div>` : ""}
    <div class="small">Explainability source: ${esc(explainSource)} (${esc(llmStatus)})${fallbackReason ? ` | Reason: ${esc(fallbackReason)}` : ""}</div>
    ${nextSteps.length ? `<div style="margin-top:8px"><strong>Suggested next steps</strong><ul>${nextSteps.map(x=>`<li>${esc(x)}</li>`).join("")}</ul></div>` : ""}
    <table style="margin-top:10px">
      <thead><tr><th>Label</th><th>Probability</th><th>Threshold</th><th>Prediction</th></tr></thead>
      <tbody>${rows || `<tr><td colspan="4">No ECG probability data</td></tr>`}</tbody>
    </table>
  `;

  const workflowReasons = summary.reasons || [];
  const workflowActions = summary.action_items || [];
  document.getElementById("workflowPanel").innerHTML = `
    <div><strong>Why the system said this</strong></div>
    ${workflowReasons.length ? `<ul>${workflowReasons.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>` : `<div class="small">No reasons returned.</div>`}
    <div style="margin-top:10px"><strong>Recommended actions</strong></div>
    ${workflowActions.length ? `<ul>${workflowActions.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>` : `<div class="small">No action items returned.</div>`}
  `;

  const tl = item.timeline || [];
  if(!tl.length){
    document.getElementById("timelinePanel").innerHTML = `<div class="small">No timeline available.</div>`;
  } else {
    document.getElementById("timelinePanel").innerHTML = `
      <table>
        <thead><tr><th>Event</th><th>Time</th><th>Summary</th></tr></thead>
        <tbody>
          ${tl.map(r => {
            let summaryText = "";
            if(r.event_type === "evaluation_saved") summaryText = friendlyDecision(r.decision_code || "");
            else if(r.event_type === "hub_review_saved") summaryText = titleize(r.decision || "");
            else if(r.event_type === "final_action_saved") summaryText = friendlyAction(r.action_code || "");
            else summaryText = titleize(r.status || "");
            return `<tr><td>${esc(titleize(r.event_type || ""))}</td><td>${esc(r.created_at || r.updated_at || "")}</td><td>${esc(summaryText)}</td></tr>`;
          }).join("")}
        </tbody>
      </table>
    `;
  }
}
function selectCase(caseId){
  const found = allCases.find(x => x.case_id === caseId);
  if(found) renderSelectedCase(found);
}
async function quickHubDecision(decision, approved){
  if(!selectedCaseId){
    setTriageStatus("Select a case first.", "badText");
    return;
  }
  const payload = {
    reviewer_name: document.getElementById("reviewerName").value.trim() || "Dr. Meera Rao",
    reviewer_role: document.getElementById("reviewerRole").value.trim() || "Hub Cardiologist",
    decision,
    remarks: document.getElementById("reviewerRemarks").value.trim() || "Preparedness dashboard review submitted."
  };
  if(approved !== null) payload.approved_thrombolysis = approved;
  setTriageStatus("Submitting cardiologist decision...", "warnText");
  try{
    const r = await fetch("/hub/cases/" + encodeURIComponent(selectedCaseId) + "/review", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify(payload)
    });
    const j = await r.json();
    if(!r.ok){
      setTriageStatus(j.detail || "Hub action failed.", "badText");
      return;
    }
    setTriageStatus("Cardiologist action submitted.", "good");
    await refreshAll();
  }catch(e){
    setTriageStatus(String(e), "badText");
  }
}
async function pushSelectedCaseToGovernment(){
  if(!selectedCaseId){
    setTriageStatus("Select a case first.", "badText");
    return;
  }
  setTriageStatus("Pushing case to government system...", "warnText");
  try{
    const r = await fetch("/external/ehospital/push-case", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({case_id: selectedCaseId})
    });
    const j = await r.json();
    if(!r.ok){
      setTriageStatus(j.detail || "External push failed.", "badText");
      return;
    }
    setTriageStatus(j.message || "Case successfully pushed.", j.status === "pending_sync" ? "warnText" : "good");
    await refreshNetworkMode();
  }catch(e){
    setTriageStatus(String(e), "badText");
  }
}
function configureAutoRefresh(){
  if(refreshTimer){ clearInterval(refreshTimer); refreshTimer = null; }
  const val = document.getElementById("autoRefresh").value;
  if(val !== "off"){
    refreshTimer = setInterval(refreshAll, Number(val) * 1000);
  }
}
document.getElementById("autoRefresh").addEventListener("change", configureAutoRefresh);

refreshAll().then(() => {
  const initial = allCases.find(x => x.journey_stage === "awaiting_hub_review") || allCases[0];
  if(initial) renderSelectedCase(initial);
});
configureAutoRefresh();
</script>
</body>
</html>
"""

@app.get("/ui/hospital", response_class=HTMLResponse)
def ui_hospital() -> str:
    return HOSPITAL_HTML

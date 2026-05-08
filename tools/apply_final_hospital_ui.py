from pathlib import Path
import re

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

# Remove previous hospital overrides
text = re.sub(
    r"# ===== HOSPITAL_ROUTE_OVERRIDE_START =====.*?# ===== HOSPITAL_ROUTE_OVERRIDE_END =====",
    "",
    text,
    flags=re.S
)

override = r'''
# ===== HOSPITAL_ROUTE_OVERRIDE_START =====
from fastapi.responses import HTMLResponse as _HospitalHTMLResponse

# Own the existing /ui/hospital URL
app.router.routes[:] = [
    route for route in app.router.routes
    if not (
        getattr(route, "path", None) == "/ui/hospital"
        and "GET" in getattr(route, "methods", set())
    )
]

@app.get("/ui/hospital", response_class=_HospitalHTMLResponse)
def hospital_preparedness_final_ui():
    return """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Hospital Preparedness Interface</title>
  <style>
    :root {
      --bg: #090d16;
      --panel: #151a26;
      --panel-strong: #171c29;
      --panel-2: #0f1420;
      --border: #252c3d;
      --border-bright: #344057;
      --text: #f3f5f9;
      --text-soft: #aab3c5;
      --text-muted: #7f889b;
      --green: #46e6a3;
      --amber: #f2b84b;
      --red: #ff5f6d;
      --blue: #5aa9ff;
      --button: #6b504d;
      --button-hover: #7c5e59;
      --radius-lg: 18px;
      --radius-md: 12px;
      --shadow: 0 16px 40px rgba(0,0,0,0.28);
    }

    * {
      box-sizing: border-box;
    }

    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: "Inter", "Segoe UI", "Roboto", "Helvetica Neue", Arial, sans-serif;
      font-size: 14px;
      line-height: 1.5;
      padding: 26px 30px;
    }

    body::-webkit-scrollbar,
    .scroll-area::-webkit-scrollbar {
      width: 8px;
    }

    body::-webkit-scrollbar-thumb,
    .scroll-area::-webkit-scrollbar-thumb {
      background: #30384d;
      border-radius: 999px;
    }

    body::-webkit-scrollbar-track,
    .scroll-area::-webkit-scrollbar-track {
      background: #0b0f19;
    }

    .top-nav {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 24px;
    }

    .nav-pill {
      background: #101622;
      border: 1px solid #283044;
      color: var(--text);
      border-radius: 999px;
      padding: 9px 15px;
      font-size: 14px;
      font-weight: 650;
      text-decoration: none;
    }

    .nav-pill.active {
      background: #171f30;
      border-color: #3a455f;
      box-shadow: inset 0 0 0 1px rgba(90,169,255,0.08);
    }

    .card {
      background: linear-gradient(180deg, #171c29 0%, #141925 100%);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow);
      padding: 20px;
    }

    .hero {
      margin-bottom: 18px;
    }

    h1 {
      font-size: 30px;
      font-weight: 800;
      letter-spacing: 0.3px;
      margin: 0 0 6px;
    }

    h2 {
      font-size: 24px;
      font-weight: 800;
      letter-spacing: 0.2px;
      margin: 0 0 8px;
    }

    h3 {
      font-size: 18px;
      font-weight: 750;
      margin: 0 0 10px;
    }

    .subtitle {
      color: var(--text-soft);
      font-size: 14px;
      margin-bottom: 18px;
    }

    .controls {
      display: grid;
      grid-template-columns: auto auto 220px 260px 1fr;
      gap: 12px;
      align-items: end;
    }

    .control-group label {
      display: block;
      color: var(--text-muted);
      font-size: 12px;
      font-weight: 700;
      margin-bottom: 6px;
    }

    select,
    input {
      width: 100%;
      height: 42px;
      background: #0e1320;
      border: 1px solid var(--border);
      border-radius: 12px;
      color: var(--text);
      padding: 0 14px;
      font-size: 14px;
      font-weight: 600;
      outline: none;
    }

    select:focus,
    input:focus {
      border-color: var(--blue);
      box-shadow: 0 0 0 3px rgba(90,169,255,0.08);
    }

    .button {
      height: 42px;
      background: var(--button);
      color: white;
      border: none;
      border-radius: 12px;
      padding: 10px 18px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
      transition: background .15s ease, transform .15s ease;
    }

    .button:hover {
      background: var(--button-hover);
      transform: translateY(-1px);
    }

    .last-refresh {
      color: var(--text-soft);
      font-size: 13px;
      padding-bottom: 11px;
    }

    .stats {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 16px;
      margin-bottom: 18px;
    }

    .stat-card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 18px;
      box-shadow: var(--shadow);
    }

    .stat-label {
      color: var(--text-soft);
      font-size: 13px;
      font-weight: 700;
      margin-bottom: 8px;
    }

    .stat-value {
      color: var(--text);
      font-size: 34px;
      font-weight: 800;
      line-height: 1;
    }

    .main-grid {
      display: grid;
      grid-template-columns: 0.9fr 1.3fr 0.9fr;
      gap: 18px;
      align-items: start;
    }

    .panel-head {
      display: flex;
      justify-content: space-between;
      align-items: start;
      gap: 10px;
      margin-bottom: 14px;
    }

    .panel-subtitle {
      color: var(--text-soft);
      font-size: 13px;
    }

    .scroll-area {
      max-height: 620px;
      overflow-y: auto;
      padding-right: 6px;
    }

    .case-card {
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      padding: 14px;
      margin-bottom: 12px;
      cursor: pointer;
      transition: border-color .15s ease, background .15s ease, transform .15s ease;
    }

    .case-card:hover {
      border-color: var(--border-bright);
      background: #121827;
      transform: translateY(-1px);
    }

    .case-card.critical {
      border-color: rgba(255,95,109,0.55);
      background: rgba(255,95,109,0.08);
    }

    .case-card.selected {
      border-color: var(--blue);
      background: rgba(90,169,255,0.08);
    }

    .case-top {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: start;
      margin-bottom: 10px;
    }

    .patient-name {
      font-size: 16px;
      font-weight: 800;
      color: var(--text);
      margin-bottom: 3px;
    }

    .case-id,
    .case-time {
      font-size: 12px;
      color: var(--text-muted);
    }

    .badge-row {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin: 8px 0 10px;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      border-radius: 999px;
      padding: 5px 10px;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }

    .badge-warning {
      color: var(--amber);
      border: 1px solid rgba(242,184,75,0.5);
      background: rgba(242,184,75,0.08);
    }

    .badge-success {
      color: var(--green);
      border: 1px solid rgba(70,230,163,0.5);
      background: rgba(70,230,163,0.08);
    }

    .badge-danger {
      color: var(--red);
      border: 1px solid rgba(255,95,109,0.5);
      background: rgba(255,95,109,0.08);
    }

    .badge-neutral {
      color: var(--text-soft);
      border: 1px solid rgba(170,179,197,0.35);
      background: rgba(170,179,197,0.08);
    }

    .mini-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }

    .detail-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-top: 12px;
    }

    .metric {
      background: rgba(0,0,0,0.18);
      border: 1px solid rgba(255,255,255,0.07);
      border-radius: 12px;
      padding: 10px;
    }

    .metric-label {
      font-size: 12px;
      color: var(--text-muted);
      margin-bottom: 4px;
    }

    .metric-value {
      font-size: 14px;
      color: var(--text);
      font-weight: 750;
    }

    .empty {
      color: var(--text-muted);
      background: var(--panel-2);
      border: 1px dashed var(--border);
      border-radius: var(--radius-md);
      padding: 14px;
    }

    .summary-box {
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: var(--radius-md);
      padding: 14px;
      margin-bottom: 12px;
    }

    .summary-title {
      color: var(--text);
      font-weight: 800;
      font-size: 16px;
      margin-bottom: 6px;
    }

    .summary-text {
      color: var(--text-soft);
      font-size: 14px;
    }

    @media (max-width: 1180px) {
      .controls {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }

      .main-grid {
        grid-template-columns: 1fr;
      }

      .stats {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
    }

    @media (max-width: 720px) {
      body {
        padding: 18px;
      }

      .stats,
      .controls,
      .detail-grid {
        grid-template-columns: 1fr;
      }

      h1 {
        font-size: 28px;
      }
    }
  </style>
</head>
<body>
  <nav class="top-nav">
    <a class="nav-pill" href="/ui/spoke">Spoke Desk</a>
    <a class="nav-pill" href="/ui/hub">Hub Review</a>
    <a class="nav-pill" href="/ui/dashboard">Dashboard</a>
    <a class="nav-pill active" href="/ui/hospital">Hospital Preparedness</a>
    <a class="nav-pill" href="/ui/upload">ECG Upload Desk</a>
  </nav>

  <section class="card hero">
    <h1>Hospital Preparedness Interface</h1>
    <div class="subtitle">Central operational view for active STEMI cases, hospital readiness, and queue status.</div>

    <div class="controls">
      <button class="button" onclick="loadHospital()">Refresh now</button>
      <button class="button" onclick="runEmergencyCase()">Run Emergency Case</button>

      <div class="control-group">
        <label>Stage filter</label>
        <select id="stageFilter" onchange="renderHospital()">
          <option value="all">All active stages</option>
          <option value="awaiting_hub_review">Needs Hub Review</option>
          <option value="awaiting_spoke_action">Needs Spoke Action</option>
          <option value="completed_not_closed">Completed, Not Closed</option>
          <option value="closed">Closed</option>
        </select>
      </div>

      <div class="control-group">
        <label>Search</label>
        <input id="searchBox" placeholder="Search patient / case id..." oninput="renderHospital()" />
      </div>

      <div class="last-refresh" id="lastRefresh">Last refresh: Never</div>
    </div>
  </section>

  <section class="stats">
    <div class="stat-card">
      <div class="stat-label">Hub review</div>
      <div class="stat-value" id="countHub">0</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Spoke action</div>
      <div class="stat-value" id="countSpoke">0</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Completed</div>
      <div class="stat-value" id="countCompleted">0</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Closed</div>
      <div class="stat-value" id="countClosed">0</div>
    </div>
  </section>

  <section class="main-grid">
    <div class="card">
      <div class="panel-head">
        <div>
          <h2>Live Alert Board</h2>
          <div class="panel-subtitle">High-priority cases waiting for review or action.</div>
        </div>
      </div>
      <div id="alertBoard" class="scroll-area">
        <div class="empty">Loading alerts...</div>
      </div>
    </div>

    <div class="card">
      <div class="panel-head">
        <div>
          <h2>Patient / Case List</h2>
          <div class="panel-subtitle">Filtered operational case list.</div>
        </div>
        <div class="panel-subtitle" id="caseCount">0 cases shown</div>
      </div>
      <div id="caseList" class="scroll-area">
        <div class="empty">Loading patient cases...</div>
      </div>
    </div>

    <div class="card">
      <div class="panel-head">
        <div>
          <h2>Selected Case Summary</h2>
          <div class="panel-subtitle">Read-only operational snapshot.</div>
        </div>
      </div>
      <div id="selectedCase">
        <div class="empty">Select a case to view the summary.</div>
      </div>
    </div>
  </section>

<script>
let queues = {
  awaiting_hub_review: [],
  awaiting_spoke_action: [],
  completed_not_closed: [],
  closed: []
};

let selectedCaseId = null;

function esc(s) {
  const div = document.createElement("div");
  div.textContent = s == null ? "" : String(s);
  return div.innerHTML;
}

function title(s) {
  return String(s || "N/A").replace(/_/g, " ").replace(/\\b\\w/g, function(c){ return c.toUpperCase(); });
}

function payloadOf(item) {
  return item.payload || item.case_payload || (item.case && item.case.payload) || {};
}

function getVal(item, keys, fallback) {
  fallback = fallback === undefined ? "N/A" : fallback;
  const p = payloadOf(item);

  for (const k of keys) {
    if (item && item[k] !== undefined && item[k] !== null && String(item[k]).trim() !== "") return item[k];
    if (p && p[k] !== undefined && p[k] !== null && String(p[k]).trim() !== "") return p[k];
    if (item.case && item.case[k] !== undefined && item.case[k] !== null && String(item.case[k]).trim() !== "") return item.case[k];
    if (item.latest_evaluation && item.latest_evaluation[k] !== undefined && item.latest_evaluation[k] !== null && String(item.latest_evaluation[k]).trim() !== "") return item.latest_evaluation[k];
  }

  return fallback;
}

function fmtTime(v) {
  if (!v || v === "N/A") return "N/A";
  const d = new Date(v);
  return isNaN(d.getTime()) ? String(v) : d.toLocaleString();
}

function stageBadge(stage) {
  const s = String(stage || "").toLowerCase();
  if (s.includes("hub")) return "badge-warning";
  if (s.includes("spoke")) return "badge-warning";
  if (s.includes("closed")) return "badge-neutral";
  if (s.includes("completed")) return "badge-success";
  return "badge-neutral";
}

function decisionBadge(decision) {
  const d = String(decision || "").toLowerCase();
  if (d.includes("reject")) return "badge-danger";
  if (d.includes("eligible") || d.includes("approve")) return "badge-success";
  if (d.includes("repeat") || d.includes("observe")) return "badge-warning";
  return "badge-neutral";
}

function card(item, compact) {
  const caseId = getVal(item, ["case_id"], "N/A");
  const name = getVal(item, ["patient_name"], "");
  const displayName = name && name !== "N/A" ? name : "Unnamed Patient";

  const age = getVal(item, ["age"], "N/A");
  const gender = getVal(item, ["gender"], "N/A");
  const pulse = getVal(item, ["pulse_bpm"], "N/A");
  const spo2 = getVal(item, ["spo2"], "N/A");
  const sbp = getVal(item, ["systolic_bp"], "N/A");
  const dbp = getVal(item, ["diastolic_bp"], "N/A");
  const chestPain = getVal(item, ["chest_pain"], "N/A");
  const stage = getVal(item, ["journey_stage", "stage"], getVal(item, ["status"], "N/A"));
  const decision = getVal(item, ["latest_decision_code", "decision_code"], "N/A");
  const updated = getVal(item, ["updated_at"], "N/A");

  const critical = String(stage).includes("hub") || String(decision).includes("eligible");
  const selected = selectedCaseId === caseId ? "selected" : "";

  return `
    <div class="case-card ${critical ? "critical" : ""} ${selected}" onclick="selectCase('${esc(caseId)}')">
      <div class="case-top">
        <div>
          <div class="patient-name">${esc(displayName)}</div>
          <div class="case-id">Case ID: ${esc(caseId)}</div>
          <div class="case-time">Updated: ${esc(fmtTime(updated))}</div>
        </div>
      </div>

      <div class="badge-row">
        <span class="badge ${stageBadge(stage)}">Stage: ${esc(title(stage))}</span>
        <span class="badge ${decisionBadge(decision)}">Decision: ${esc(title(decision))}</span>
      </div>

      <div class="mini-grid">
        <div class="metric"><div class="metric-label">Age / Gender</div><div class="metric-value">${esc(age)} / ${esc(gender)}</div></div>
        <div class="metric"><div class="metric-label">Pulse</div><div class="metric-value">${esc(pulse)} bpm</div></div>
        <div class="metric"><div class="metric-label">BP</div><div class="metric-value">${esc(sbp)}/${esc(dbp)}</div></div>
        <div class="metric"><div class="metric-label">SpO2</div><div class="metric-value">${esc(spo2)}%</div></div>
        ${compact ? "" : `<div class="metric"><div class="metric-label">Chest pain</div><div class="metric-value">${esc(chestPain)}</div></div>`}
      </div>
    </div>
  `;
}

function summary(item) {
  if (!item) {
    return `<div class="empty">Select a case to view the summary.</div>`;
  }

  const caseId = getVal(item, ["case_id"], "N/A");
  const name = getVal(item, ["patient_name"], "");
  const displayName = name && name !== "N/A" ? name : "Unnamed Patient";

  const stage = getVal(item, ["journey_stage", "stage"], getVal(item, ["status"], "N/A"));
  const decision = getVal(item, ["latest_decision_code", "decision_code"], "N/A");
  const updated = getVal(item, ["updated_at"], "N/A");

  const age = getVal(item, ["age"], "N/A");
  const gender = getVal(item, ["gender"], "N/A");
  const pulse = getVal(item, ["pulse_bpm"], "N/A");
  const spo2 = getVal(item, ["spo2"], "N/A");
  const sbp = getVal(item, ["systolic_bp"], "N/A");
  const dbp = getVal(item, ["diastolic_bp"], "N/A");
  const chestPain = getVal(item, ["chest_pain"], "N/A");
  const symptom = getVal(item, ["symptom_onset_time"], "N/A");
  const ecgTime = getVal(item, ["ecg_time"], "N/A");

  return `
    <div class="summary-box">
      <div class="summary-title">${esc(displayName)}</div>
      <div class="summary-text">Case ID: ${esc(caseId)}</div>
      <div class="summary-text">Updated: ${esc(fmtTime(updated))}</div>
    </div>

    <div class="badge-row">
      <span class="badge ${stageBadge(stage)}">Stage: ${esc(title(stage))}</span>
      <span class="badge ${decisionBadge(decision)}">Decision: ${esc(title(decision))}</span>
    </div>

    <div class="detail-grid">
      <div class="metric"><div class="metric-label">Age / Gender</div><div class="metric-value">${esc(age)} / ${esc(gender)}</div></div>
      <div class="metric"><div class="metric-label">Pulse</div><div class="metric-value">${esc(pulse)} bpm</div></div>
      <div class="metric"><div class="metric-label">BP</div><div class="metric-value">${esc(sbp)}/${esc(dbp)}</div></div>
      <div class="metric"><div class="metric-label">SpO2</div><div class="metric-value">${esc(spo2)}%</div></div>
      <div class="metric"><div class="metric-label">Chest pain</div><div class="metric-value">${esc(chestPain)}</div></div>
      <div class="metric"><div class="metric-label">Symptom onset</div><div class="metric-value">${esc(symptom)}</div></div>
      <div class="metric"><div class="metric-label">ECG time</div><div class="metric-value">${esc(ecgTime)}</div></div>
      <div class="metric"><div class="metric-label">Open</div><div class="metric-value"><a href="/ui/spoke?case_id=${encodeURIComponent(caseId)}">Open case</a></div></div>
    </div>
  `;
}

async function fetchJson(url, options) {
  const r = await fetch(url, Object.assign({cache: "no-store"}, options || {}));
  if (!r.ok) throw new Error(url + " failed " + r.status);
  return await r.json();
}

async function loadQueue(stage) {
  const data = await fetchJson("/queues/" + stage);
  return data.items || [];
}

function allCases() {
  return []
    .concat(queues.awaiting_hub_review)
    .concat(queues.awaiting_spoke_action)
    .concat(queues.completed_not_closed)
    .concat(queues.closed)
    .sort(function(a,b) {
      return new Date(getVal(b, ["updated_at"], 0)) - new Date(getVal(a, ["updated_at"], 0));
    });
}

async function loadHospital() {
  try {
    const results = await Promise.all([
      loadQueue("awaiting_hub_review"),
      loadQueue("awaiting_spoke_action"),
      loadQueue("completed_not_closed"),
      loadQueue("closed")
    ]);

    queues.awaiting_hub_review = results[0];
    queues.awaiting_spoke_action = results[1];
    queues.completed_not_closed = results[2];
    queues.closed = results[3];

    document.getElementById("countHub").textContent = queues.awaiting_hub_review.length;
    document.getElementById("countSpoke").textContent = queues.awaiting_spoke_action.length;
    document.getElementById("countCompleted").textContent = queues.completed_not_closed.length;
    document.getElementById("countClosed").textContent = queues.closed.length;

    document.getElementById("lastRefresh").textContent = "Last refresh: " + new Date().toLocaleTimeString();

    if (!selectedCaseId && allCases().length) {
      selectedCaseId = getVal(allCases()[0], ["case_id"], null);
    }

    renderHospital();
  } catch (err) {
    console.error(err);
    document.getElementById("caseList").innerHTML = `<div class="empty">Hospital load failed. Check /queues APIs.</div>`;
  }
}

function renderHospital() {
  const stage = document.getElementById("stageFilter").value;
  const q = (document.getElementById("searchBox").value || "").toLowerCase().trim();

  let items = stage === "all" ? allCases() : queues[stage] || [];

  if (q) {
    items = items.filter(function(item) {
      const p = payloadOf(item);
      return String(getVal(item, ["case_id"], "")).toLowerCase().includes(q)
        || String(p.patient_name || item.patient_name || "").toLowerCase().includes(q)
        || String(p.gender || item.gender || "").toLowerCase().includes(q);
    });
  }

  document.getElementById("caseCount").textContent = items.length + " cases shown";

  document.getElementById("caseList").innerHTML = items.length
    ? items.map(function(item){ return card(item, false); }).join("")
    : `<div class="empty">No cases match the current filter.</div>`;

  const alertItems = queues.awaiting_hub_review.concat(queues.awaiting_spoke_action).slice(0, 8);

  document.getElementById("alertBoard").innerHTML = alertItems.length
    ? alertItems.map(function(item){ return card(item, true); }).join("")
    : `<div class="empty">No active alerts right now.</div>`;

  const selected = allCases().find(function(item) {
    return getVal(item, ["case_id"], "") === selectedCaseId;
  });

  document.getElementById("selectedCase").innerHTML = summary(selected);
}

function selectCase(caseId) {
  selectedCaseId = caseId;
  renderHospital();
}

async function runEmergencyCase() {
  const urls = ["/realtime/run-emergency-case", "/run-emergency-case"];
  for (const url of urls) {
    try {
      await fetchJson(url, {method: "POST"});
      break;
    } catch (e) {}
  }
  await loadHospital();
}

window.addEventListener("load", loadHospital);
setTimeout(loadHospital, 500);
</script>
</body>
</html>
    """
# ===== HOSPITAL_ROUTE_OVERRIDE_END =====
'''

text += "\n\n" + override + "\n"
p.write_text(text, encoding="utf-8")
print("Applied final professional hospital UI on existing /ui/hospital route.")

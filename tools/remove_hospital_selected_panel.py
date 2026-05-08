from pathlib import Path
import re

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

# Remove old hospital override if rerun
text = re.sub(
    r"# ===== HOSPITAL_ROUTE_OVERRIDE_START =====.*?# ===== HOSPITAL_ROUTE_OVERRIDE_END =====",
    "",
    text,
    flags=re.S
)

override = r'''
# ===== HOSPITAL_ROUTE_OVERRIDE_START =====
from fastapi.responses import HTMLResponse as _HospitalHTMLResponse

# Remove old /ui/hospital GET route so this clean page owns the same URL.
app.router.routes[:] = [
    route for route in app.router.routes
    if not (
        getattr(route, "path", None) == "/ui/hospital"
        and "GET" in getattr(route, "methods", set())
    )
]

@app.get("/ui/hospital", response_class=_HospitalHTMLResponse)
def hospital_existing_url_clean():
    return """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Hospital Preparedness</title>
  <style>
    body{
      margin:0;
      padding:28px;
      background:#0d1018;
      color:#f7e9e4;
      font-family:"Trebuchet MS","Segoe UI",system-ui,sans-serif;
      letter-spacing:.03em;
    }
    .nav{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}
    .nav a{
      color:#fff;
      text-decoration:none;
      padding:10px 16px;
      border-radius:999px;
      background:#141927;
      border:1px solid #293044;
      font-weight:800;
    }
    .hero,.card{
      background:#161b27;
      border:1px solid #293044;
      border-radius:22px;
      padding:22px;
      margin-bottom:18px;
      box-shadow:0 10px 30px rgba(0,0,0,.25);
    }
    h1{font-size:38px;margin:0 0 8px}
    h2{font-size:26px;margin:0 0 14px}
    .muted{color:#aeb6c8}
    .controls{
      display:flex;
      gap:12px;
      flex-wrap:wrap;
      align-items:center;
      margin-top:16px;
    }
    button,select,input{
      border:1px solid #293044;
      border-radius:12px;
      padding:12px 18px;
      background:#0f131d;
      color:white;
      font-family:inherit;
      font-weight:800;
    }
    button{
      border:0;
      background:#77564f;
      cursor:pointer;
    }
    .stats{
      display:grid;
      grid-template-columns:repeat(4,minmax(0,1fr));
      gap:14px;
      margin-bottom:18px;
    }
    .stat{
      background:#151a26;
      border:1px solid #30374a;
      border-radius:18px;
      padding:18px;
    }
    .stat .label{
      font-size:14px;
      color:#b8c0d0;
      font-weight:900;
    }
    .stat .value{
      font-size:38px;
      font-weight:900;
      margin-top:8px;
    }
    .layout{
      display:grid;
      grid-template-columns:.85fr 1.15fr;
      gap:18px;
    }
    .patient-card{
      background:linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
      border:1px solid rgba(255,255,255,.12);
      border-radius:18px;
      padding:16px;
      margin:12px 0;
    }
    .patient-card.critical{
      border-color:#ff705d;
      background:linear-gradient(180deg, rgba(255,80,80,.16), rgba(255,255,255,.025));
    }
    .patient-head{
      display:flex;
      justify-content:space-between;
      gap:12px;
      align-items:flex-start;
      flex-wrap:wrap;
    }
    .patient-name{
      font-size:22px;
      font-weight:900;
      color:#fff1eb;
    }
    .case-id,.time{
      font-size:12px;
      color:#aeb6c8;
      margin-top:4px;
    }
    .chips{display:flex;gap:8px;flex-wrap:wrap}
    .chip{
      border:1px solid #4a5570;
      border-radius:999px;
      padding:7px 10px;
      font-size:12px;
      font-weight:900;
      color:#cbd5e1;
    }
    .chip.warn{border-color:#b79021;color:#ffd36b}
    .chip.good{border-color:#25a66a;color:#79e6ae}
    .chip.bad{border-color:#df5b57;color:#ff9b93}
    .patient-grid{
      display:grid;
      grid-template-columns:repeat(4,minmax(0,1fr));
      gap:8px;
      margin-top:14px;
    }
    .field{
      background:rgba(0,0,0,.18);
      border:1px solid rgba(255,255,255,.08);
      border-radius:12px;
      padding:9px;
      min-height:48px;
    }
    .field .k{font-size:11px;color:#aeb6c8;margin-bottom:4px}
    .field .v{font-size:13px;font-weight:900;color:#fff}
    .section-list{
      max-height:640px;
      overflow:auto;
      padding-right:6px;
    }
    a{color:#ffd36b}
    @media(max-width:1100px){
      .stats,.layout{grid-template-columns:1fr}
      .patient-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
    }
  </style>
</head>
<body>
  <div class="nav">
    <a href="/ui/spoke">Spoke Desk</a>
    <a href="/ui/hub">Hub Review</a>
    <a href="/ui/dashboard">Dashboard</a>
    <a href="/ui/hospital">Hospital Preparedness</a>
    <a href="/ui/upload">ECG Upload Desk</a>
  </div>

  <div class="hero">
    <h1>Hospital Preparedness Interface</h1>
    <div class="muted">Central operational view for active STEMI cases, hospital readiness, and queue status.</div>

    <div class="controls">
      <button onclick="loadHospital()">Refresh now</button>
      <button onclick="runEmergencyCase()">Run Emergency Case</button>

      <select id="stageFilter" onchange="renderHospital()">
        <option value="all">All active stages</option>
        <option value="awaiting_hub_review">Needs Hub Review</option>
        <option value="awaiting_spoke_action">Needs Spoke Action</option>
        <option value="completed_not_closed">Completed, Not Closed</option>
        <option value="closed">Closed</option>
      </select>

      <input id="searchBox" placeholder="Search patient / case id..." oninput="renderHospital()" />

      <span class="muted" id="lastRefresh">Last refresh: Never</span>
    </div>
  </div>

  <div class="stats">
    <div class="stat"><div class="label">Hub Review</div><div class="value" id="countHub">0</div></div>
    <div class="stat"><div class="label">Spoke Action</div><div class="value" id="countSpoke">0</div></div>
    <div class="stat"><div class="label">Completed</div><div class="value" id="countCompleted">0</div></div>
    <div class="stat"><div class="label">Closed</div><div class="value" id="countClosed">0</div></div>
  </div>

  <div class="layout">
    <div class="card">
      <h2>Live Alert Board</h2>
      <div class="muted">High-priority cases waiting for review or action.</div>
      <div id="alertBoard" class="section-list">
        <div class="muted">Loading alerts...</div>
      </div>
    </div>

    <div class="card">
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap;">
        <h2>Patient / Case List</h2>
        <div class="muted" id="caseCount">0 cases shown</div>
      </div>
      <div id="caseList" class="section-list">
        <div class="muted">Loading patient cases...</div>
      </div>
    </div>
  </div>

<script>
let queues = {
  awaiting_hub_review: [],
  awaiting_spoke_action: [],
  completed_not_closed: [],
  closed: []
};

function esc(s){
  const div = document.createElement("div");
  div.textContent = s == null ? "" : String(s);
  return div.innerHTML;
}

function title(s){
  return String(s || "N/A").replace(/_/g, " ").replace(/\\b\\w/g, function(c){ return c.toUpperCase(); });
}

function payloadOf(item){
  return item.payload || item.case_payload || (item.case && item.case.payload) || {};
}

function getVal(item, keys, fallback){
  fallback = fallback === undefined ? "N/A" : fallback;
  const p = payloadOf(item);

  for(const k of keys){
    if(item && item[k] !== undefined && item[k] !== null && String(item[k]).trim() !== "") return item[k];
    if(p && p[k] !== undefined && p[k] !== null && String(p[k]).trim() !== "") return p[k];
    if(item.case && item.case[k] !== undefined && item.case[k] !== null && String(item.case[k]).trim() !== "") return item.case[k];
    if(item.latest_evaluation && item.latest_evaluation[k] !== undefined && item.latest_evaluation[k] !== null && String(item.latest_evaluation[k]).trim() !== "") return item.latest_evaluation[k];
  }

  return fallback;
}

function fmtTime(v){
  if(!v || v === "N/A") return "N/A";
  const d = new Date(v);
  return isNaN(d.getTime()) ? String(v) : d.toLocaleString();
}

function card(item, mode){
  mode = mode || "";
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

  return `
    <div class="patient-card ${mode}">
      <div class="patient-head">
        <div>
          <div class="patient-name">${esc(displayName)}</div>
          <div class="case-id">Case ID: ${esc(caseId)}</div>
          <div class="time">Updated: ${esc(fmtTime(updated))}</div>
        </div>
        <div class="chips">
          <span class="chip warn">Stage: ${esc(title(stage))}</span>
          <span class="chip good">Decision: ${esc(title(decision))}</span>
        </div>
      </div>

      <div class="patient-grid">
        <div class="field"><div class="k">Age / Gender</div><div class="v">${esc(age)} / ${esc(gender)}</div></div>
        <div class="field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
        <div class="field"><div class="k">BP</div><div class="v">${esc(sbp)}/${esc(dbp)}</div></div>
        <div class="field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
        <div class="field"><div class="k">Chest Pain</div><div class="v">${esc(chestPain)}</div></div>
        <div class="field"><div class="k">Open</div><div class="v"><a href="/ui/spoke?case_id=${encodeURIComponent(caseId)}">Open case</a></div></div>
      </div>
    </div>
  `;
}

async function fetchJson(url, options){
  const r = await fetch(url, Object.assign({cache:"no-store"}, options || {}));
  if(!r.ok) throw new Error(url + " failed " + r.status);
  return await r.json();
}

async function loadQueue(stage){
  const data = await fetchJson("/queues/" + stage);
  return data.items || [];
}

async function loadHospital(){
  try{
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

    renderHospital();
  }catch(e){
    console.error(e);
    document.getElementById("caseList").innerHTML = "<div class='muted'>Hospital load failed. Check queue APIs.</div>";
  }
}

function allCases(){
  return []
    .concat(queues.awaiting_hub_review)
    .concat(queues.awaiting_spoke_action)
    .concat(queues.completed_not_closed)
    .concat(queues.closed)
    .sort(function(a,b){
      return new Date(getVal(b, ["updated_at"], 0)) - new Date(getVal(a, ["updated_at"], 0));
    });
}

function renderHospital(){
  const stage = document.getElementById("stageFilter").value;
  const q = (document.getElementById("searchBox").value || "").toLowerCase().trim();

  let items = stage === "all" ? allCases() : queues[stage] || [];

  if(q){
    items = items.filter(function(item){
      const p = payloadOf(item);
      return String(getVal(item, ["case_id"], "")).toLowerCase().includes(q)
        || String(p.patient_name || item.patient_name || "").toLowerCase().includes(q)
        || String(p.gender || item.gender || "").toLowerCase().includes(q);
    });
  }

  document.getElementById("caseCount").textContent = items.length + " cases shown";

  document.getElementById("caseList").innerHTML = items.length
    ? items.map(function(item){
        const st = getVal(item, ["journey_stage", "stage"], "");
        const mode = st === "awaiting_hub_review" ? "critical" : "";
        return card(item, mode);
      }).join("")
    : "<div class='muted'>No cases match the current filter.</div>";

  const alertItems = queues.awaiting_hub_review.concat(queues.awaiting_spoke_action).slice(0, 8);

  document.getElementById("alertBoard").innerHTML = alertItems.length
    ? alertItems.map(function(item){ return card(item, "critical"); }).join("")
    : "<div class='muted'>No active alerts right now.</div>";
}

async function runEmergencyCase(){
  const urls = ["/realtime/run-emergency-case", "/run-emergency-case"];
  for(const url of urls){
    try{
      await fetchJson(url, {method:"POST"});
      break;
    }catch(e){}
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
print("Replaced /ui/hospital with clean two-panel hospital page.")

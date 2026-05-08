from pathlib import Path
import re

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

# Remove old dashboard override blocks
text = re.sub(
    r"# ===== DASHBOARD_ROUTE_OVERRIDE_START =====.*?# ===== DASHBOARD_ROUTE_OVERRIDE_END =====",
    "",
    text,
    flags=re.S
)

override = r'''
# ===== DASHBOARD_ROUTE_OVERRIDE_START =====
from fastapi.responses import HTMLResponse as _DashboardHTMLResponse

# Remove old broken /ui/dashboard GET route
app.router.routes[:] = [
    route for route in app.router.routes
    if not (
        getattr(route, "path", None) == "/ui/dashboard"
        and "GET" in getattr(route, "methods", set())
    )
]

@app.get("/ui/dashboard", response_class=_DashboardHTMLResponse)
def dashboard_existing_url_clean_v2():
    return """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>STEMI Workflow Dashboard</title>
  <style>
    body {
      margin: 0;
      padding: 28px;
      background: #0d1018;
      color: #f7e9e4;
      font-family: Arial, sans-serif;
    }
    .nav {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 24px;
    }
    .nav a {
      color: #fff;
      text-decoration: none;
      padding: 10px 16px;
      border-radius: 999px;
      background: #141927;
      border: 1px solid #293044;
      font-weight: 700;
    }
    .hero, .card {
      background: #161b27;
      border: 1px solid #293044;
      border-radius: 22px;
      padding: 22px;
      margin-bottom: 18px;
      box-shadow: 0 10px 30px rgba(0,0,0,.25);
    }
    h1 { font-size: 38px; margin: 0 0 8px; }
    h2 { font-size: 26px; margin: 0 0 14px; }
    .muted { color: #aeb6c8; }
    .controls {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      margin-top: 16px;
      align-items: center;
    }
    button {
      border: 0;
      border-radius: 12px;
      padding: 12px 18px;
      background: #77564f;
      color: white;
      font-weight: 800;
      cursor: pointer;
    }
    .counts {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }
    .count-card {
      background: #151a26;
      border: 1px solid #30374a;
      border-radius: 18px;
      padding: 18px;
    }
    .count-card .label {
      font-size: 14px;
      color: #b8c0d0;
      font-weight: 800;
    }
    .count-card .value {
      font-size: 44px;
      font-weight: 900;
      margin-top: 8px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 18px;
    }
    .patient-card {
      background: linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
      border: 1px solid rgba(255,255,255,.12);
      border-radius: 18px;
      padding: 16px;
      margin: 12px 0;
    }
    .patient-card.critical {
      border-color: #ff705d;
      background: linear-gradient(180deg, rgba(255,80,80,.16), rgba(255,255,255,.025));
    }
    .patient-head {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: flex-start;
      flex-wrap: wrap;
    }
    .patient-name {
      font-size: 22px;
      font-weight: 900;
      color: #fff1eb;
    }
    .case-id, .time {
      font-size: 12px;
      color: #aeb6c8;
      margin-top: 4px;
    }
    .chips {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }
    .chip {
      border: 1px solid #4a5570;
      border-radius: 999px;
      padding: 7px 10px;
      font-size: 12px;
      font-weight: 800;
      color: #cbd5e1;
    }
    .chip.warn { border-color: #b79021; color: #ffd36b; }
    .chip.good { border-color: #25a66a; color: #79e6ae; }
    .patient-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 8px;
      margin-top: 14px;
    }
    .field {
      background: rgba(0,0,0,.18);
      border: 1px solid rgba(255,255,255,.08);
      border-radius: 12px;
      padding: 9px;
      min-height: 48px;
    }
    .field .k { font-size: 11px; color: #aeb6c8; margin-bottom: 4px; }
    .field .v { font-size: 13px; font-weight: 800; color: #fff; }
    .section-list {
      max-height: 560px;
      overflow: auto;
      padding-right: 6px;
    }
    .bar-row {
      display: grid;
      grid-template-columns: 180px 1fr 50px;
      gap: 10px;
      align-items: center;
      margin: 10px 0;
    }
    .bar {
      height: 12px;
      border-radius: 999px;
      background: #0c0f16;
      overflow: hidden;
      border: 1px solid #293044;
    }
    .bar-fill {
      height: 100%;
      background: #ffd36b;
      width: 0%;
    }
    #statusBox {
      margin-top: 10px;
      color: #ffd36b;
      font-weight: 700;
    }
    a { color: #ffd36b; }
    @media(max-width:1000px) {
      .counts, .grid { grid-template-columns: 1fr; }
      .patient-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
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
    <h1>Workflow Dashboard</h1>
    <div class="muted">Ambulance ECG stream, AI alerts, hub-spoke workflow, and decision tracking on one screen.</div>
    <div class="controls">
      <button onclick="loadDashboard()">Refresh Dashboard</button>
      <button onclick="runEmergencyCase()">Run Emergency Case</button>
      <span class="muted" id="lastRefresh">Last refresh: Never</span>
    </div>
    <div id="statusBox">Dashboard script loaded. Waiting for data...</div>
  </div>

  <div class="counts">
    <div class="count-card"><div class="label">Needs Hub Review</div><div class="value" id="countHub">0</div></div>
    <div class="count-card"><div class="label">Needs Spoke Action</div><div class="value" id="countSpoke">0</div></div>
    <div class="count-card"><div class="label">Completed, Not Closed</div><div class="value" id="countCompleted">0</div></div>
    <div class="count-card"><div class="label">Closed Cases</div><div class="value" id="countClosed">0</div></div>
  </div>

  <div class="card">
    <h2>Queue Visualization</h2>
    <div id="bars"></div>
  </div>

  <div class="card">
    <h2>Recent Patient Cases</h2>
    <div class="muted">Combined from all workflow queues.</div>
    <div id="recentCases" class="section-list"></div>
  </div>

  <div class="grid">
    <div class="card"><h2>Needs Hub Review</h2><div id="hubList" class="section-list"></div></div>
    <div class="card"><h2>Needs Spoke Action</h2><div id="spokeList" class="section-list"></div></div>
    <div class="card"><h2>Completed, Not Closed</h2><div id="completedList" class="section-list"></div></div>
    <div class="card"><h2>Closed Cases</h2><div id="closedList" class="section-list"></div></div>
  </div>

<script>
function esc(s) {
  const div = document.createElement("div");
  div.textContent = s == null ? "" : String(s);
  return div.innerHTML;
}

function title(s) {
  return String(s || "N/A").replace(/_/g, " ").replace(/\\b\\w/g, function(c) {
    return c.toUpperCase();
  });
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

function card(item, mode) {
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

async function fetchJson(url, options) {
  const r = await fetch(url, Object.assign({cache: "no-store"}, options || {}));
  if (!r.ok) throw new Error(url + " failed " + r.status);
  return await r.json();
}

async function loadQueue(stage) {
  return await fetchJson("/queues/" + stage);
}

function renderList(id, items, critical) {
  const el = document.getElementById(id);
  el.innerHTML = items.length
    ? items.map(function(x) { return card(x, critical ? "critical" : ""); }).join("")
    : "<div class='muted'>No cases.</div>";
}

function renderBars(counts) {
  const total = Math.max(1, counts.hub + counts.spoke + counts.completed + counts.closed);
  const rows = [
    ["Needs Hub Review", counts.hub],
    ["Needs Spoke Action", counts.spoke],
    ["Completed, Not Closed", counts.completed],
    ["Closed Cases", counts.closed]
  ];

  document.getElementById("bars").innerHTML = rows.map(function(row) {
    const label = row[0];
    const value = row[1];
    const pct = Math.round((value / total) * 100);
    return `
      <div class="bar-row">
        <div>${esc(label)}</div>
        <div class="bar"><div class="bar-fill" style="width:${pct}%"></div></div>
        <div>${pct}%</div>
      </div>
    `;
  }).join("");
}

async function loadDashboard() {
  const statusBox = document.getElementById("statusBox");
  statusBox.textContent = "Loading queue data...";

  try {
    const results = await Promise.all([
      loadQueue("awaiting_hub_review"),
      loadQueue("awaiting_spoke_action"),
      loadQueue("completed_not_closed"),
      loadQueue("closed")
    ]);

    const hubItems = results[0].items || [];
    const spokeItems = results[1].items || [];
    const completedItems = results[2].items || [];
    const closedItems = results[3].items || [];

    document.getElementById("countHub").textContent = hubItems.length;
    document.getElementById("countSpoke").textContent = spokeItems.length;
    document.getElementById("countCompleted").textContent = completedItems.length;
    document.getElementById("countClosed").textContent = closedItems.length;

    renderBars({
      hub: hubItems.length,
      spoke: spokeItems.length,
      completed: completedItems.length,
      closed: closedItems.length
    });

    renderList("hubList", hubItems, true);
    renderList("spokeList", spokeItems, false);
    renderList("completedList", completedItems, false);
    renderList("closedList", closedItems, false);

    const all = hubItems.concat(spokeItems, completedItems, closedItems).sort(function(a, b) {
      return new Date(getVal(b, ["updated_at"], 0)) - new Date(getVal(a, ["updated_at"], 0));
    });

    renderList("recentCases", all.slice(0, 12), false);

    document.getElementById("lastRefresh").textContent = "Last refresh: " + new Date().toLocaleTimeString();
    statusBox.textContent = "Dashboard loaded successfully.";
  } catch (err) {
    console.error("Dashboard load failed:", err);
    statusBox.textContent = "Dashboard load failed: " + err.message;
    document.getElementById("recentCases").innerHTML = "<div class='muted'>Dashboard load failed. Check queue APIs.</div>";
  }
}

async function runEmergencyCase() {
  const urls = ["/realtime/run-emergency-case", "/run-emergency-case"];
  for (const url of urls) {
    try {
      await fetchJson(url, {method: "POST"});
      break;
    } catch (e) {}
  }
  await loadDashboard();
}

window.addEventListener("load", loadDashboard);
setTimeout(loadDashboard, 500);
</script>
</body>
</html>
    """
# ===== DASHBOARD_ROUTE_OVERRIDE_END =====
'''

text += "\n\n" + override + "\n"
p.write_text(text, encoding="utf-8")
print("Replaced /ui/dashboard override with fixed JavaScript dashboard.")


from __future__ import annotations

import os
from typing import Any
from pathlib import Path
import app.runtime.stemi_rule_engine as stemi_rule_engine  # noqa: F401
from fastapi.responses import HTMLResponse
from fastapi.responses import JSONResponse

import app.runtime.stemi_rule_primary_workflow as stemi_rule_primary_workflow  # noqa: F401
def _load_env_file() -> None:
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ[key] = value


_load_env_file()

from app.runtime.stemi_ecg_multilabel_integrated_api import app

# Import for side effects: each module attaches routes onto the SAME shared app.
import app.runtime.stemi_ecg_multilabel_integrated_ui_fixed as ui_fixed  # noqa: F401
import app.runtime.stemi_hospital_preparedness_interface as ui_hospital  # noqa: F401
import app.runtime.stemi_ecg_file_ingestion_bridge as stemi_ecg_file_ingestion_bridge  # noqa: F401
import app.runtime.stemi_ecg_upload_ui as ui_upload  # noqa: F401
import app.runtime.stemi_realtime_enhancements as stemi_realtime_enhancements  # noqa: F401
from app.runtime.stemi_llm_explainability import build_explainability


def _override_ui_routes() -> None:
    target_paths = {"/ui", "/ui/spoke", "/ui/hub", "/ui/dashboard", "/ui/hospital", "/ui/upload"}
    app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) not in target_paths]


_override_ui_routes()


@app.get("/ui/spoke", response_class=HTMLResponse)
def unified_ui_spoke() -> str:
    return ui_fixed.SPOKE_HTML


@app.get("/ui/hub", response_class=HTMLResponse)
def unified_ui_hub() -> str:
    return ui_fixed.HUB_HTML


@app.get("/ui/dashboard", response_class=HTMLResponse)
def unified_ui_dashboard() -> str:
    return ui_fixed.DASHBOARD_HTML


@app.get("/ui", response_class=HTMLResponse)
def unified_ui_root() -> str:
    return ui_fixed.SPOKE_HTML


@app.get("/ui/hospital", response_class=HTMLResponse)
def unified_ui_hospital() -> str:
    return ui_hospital.HOSPITAL_HTML


@app.get("/ui/upload", response_class=HTMLResponse)
def unified_ui_upload() -> str:
    return ui_upload.UPLOAD_HTML


@app.get("/health/unified")
def unified_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "stemi-ecg-unified-single-server",
        "message": "All UI pages and ECG ingestion endpoints are mounted on one shared FastAPI app.",
        "ui_routes": [
            "/ui/spoke",
            "/ui/hub",
            "/ui/dashboard",
            "/ui/hospital",
            "/ui/upload",
        ],
        "ingestion_routes": [
            "/ecg/file-ingestion/health",
            "/ecg/parse-file",
            "/ecg/predict-from-csv",
            "/ecg/predict-from-xml",
            "/evaluate-from-csv",
            "/evaluate-from-xml",
            "/ecg/upload-and-predict-csv",
            "/ecg/upload-and-predict-xml",
            "/ecg/upload-and-evaluate-csv",
            "/ecg/upload-and-evaluate-xml",
        ],
    }


@app.get("/routes/summary")
def routes_summary() -> JSONResponse:
    visible_routes = []
    for route in app.routes:
        path = getattr(route, "path", "")
        methods = sorted(list(getattr(route, "methods", []) or []))
        if path and not path.startswith("/openapi") and not path.startswith("/docs") and not path.startswith("/redoc"):
            visible_routes.append({"path": path, "methods": methods})

    visible_routes.sort(key=lambda x: x["path"])
    return JSONResponse({"route_count": len(visible_routes), "routes": visible_routes})


@app.get("/debug/llm-config")
def debug_llm_config() -> dict[str, Any]:
    key = os.environ.get("GROQ_API_KEY", "")
    model = os.environ.get("GROQ_EXPLAIN_MODEL", "")
    return {
        "groq_api_key_present": bool(key),
        "groq_api_key_prefix": key[:8] if key else "",
        "groq_api_key_length": len(key),
        "groq_explain_model": model,
    }


@app.get("/debug/llm-probe")
def debug_llm_probe() -> dict[str, Any]:
    result = build_explainability(
        probabilities={
            "mi": 0.88,
            "arrhythmia": 0.66,
            "critical_rhythm_proxy": 0.86,
            "heart_failure_pattern_proxy": 0.89,
            "normal": 0.01,
        },
        predicted_positive_labels={
            "mi": True,
            "arrhythmia": True,
            "critical_rhythm_proxy": True,
            "heart_failure_pattern_proxy": True,
            "normal": False,
        },
        workflow_context={"age": 58, "gender": "Male", "pulse_bpm": 106},
    )
    return {
        "source": result.get("source"),
        "llm_status": result.get("llm_status"),
        "fallback_reason": result.get("fallback_reason"),
        "clinical_summary": result.get("clinical_summary"),
    }


if __name__ == "__main__":
    import uvicorn

    print("=" * 110)
    print("STEMI + ECG UNIFIED SINGLE SERVER")
    print("Run ONE server. Use ONE port. Get ALL major routes.")
    print("- UI routes:")
    print("  http://127.0.0.1:8070/ui/spoke")
    print("  http://127.0.0.1:8070/ui/hub")
    print("  http://127.0.0.1:8070/ui/dashboard")
    print("  http://127.0.0.1:8070/ui/hospital")
    print("  http://127.0.0.1:8070/ui/upload")
    print("- Health:")
    print("  http://127.0.0.1:8070/health/unified")
    print("- Route list:")
    print("  http://127.0.0.1:8070/routes/summary")
    print("=" * 110)
    uvicorn.run(app, host="127.0.0.1", port=8070)



# ---------------------------------------------------------------------
# Latest patient cases endpoint
# Used by Dashboard / Hospital UI to show recent patients across stages.
# ---------------------------------------------------------------------
@app.get("/cases/latest")
def latest_patient_cases(limit: int = 20):
    import sqlite3
    import json
    from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

    limit = max(1, min(int(limit or 20), 100))

    con = sqlite3.connect(get_db_path())
    con.row_factory = sqlite3.Row

    rows = con.execute("""
        SELECT case_id, status, created_at, updated_at, payload_json
        FROM cases
        ORDER BY updated_at DESC
        LIMIT ?
    """, (limit,)).fetchall()

    items = []
    for r in rows:
        try:
            payload = json.loads(r["payload_json"] or "{}")
        except Exception:
            payload = {}

        items.append({
            "case_id": r["case_id"],
            "status": r["status"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "payload": payload,
            "patient_name": payload.get("patient_name"),
            "age": payload.get("age"),
            "gender": payload.get("gender"),
            "pulse_bpm": payload.get("pulse_bpm"),
            "systolic_bp": payload.get("systolic_bp"),
            "diastolic_bp": payload.get("diastolic_bp"),
            "spo2": payload.get("spo2"),
            "chest_pain": payload.get("chest_pain"),
            "ecg_time": payload.get("ecg_time"),
            "symptom_onset_time": payload.get("symptom_onset_time"),
        })

    con.close()
    return {"items": items}




# ---------------------------------------------------------------------
# Latest patient cases endpoint
# Non-conflicting path. Do NOT use /cases/latest because /cases/{case_id}
# can capture "latest" as a case_id depending on route order.
# ---------------------------------------------------------------------
@app.get("/cases-latest")
def latest_patient_cases_safe(limit: int = 20):
    import sqlite3
    import json
    from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

    limit = max(1, min(int(limit or 20), 100))

    con = sqlite3.connect(get_db_path())
    con.row_factory = sqlite3.Row

    rows = con.execute("""
        SELECT case_id, status, created_at, updated_at, payload_json
        FROM cases
        ORDER BY updated_at DESC
        LIMIT ?
    """, (limit,)).fetchall()

    items = []
    for r in rows:
        try:
            payload = json.loads(r["payload_json"] or "{}")
        except Exception:
            payload = {}

        items.append({
            "case_id": r["case_id"],
            "status": r["status"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "payload": payload,
            "patient_name": payload.get("patient_name"),
            "age": payload.get("age"),
            "gender": payload.get("gender"),
            "pulse_bpm": payload.get("pulse_bpm"),
            "systolic_bp": payload.get("systolic_bp"),
            "diastolic_bp": payload.get("diastolic_bp"),
            "spo2": payload.get("spo2"),
            "chest_pain": payload.get("chest_pain"),
            "ecg_time": payload.get("ecg_time"),
            "symptom_onset_time": payload.get("symptom_onset_time"),
        })

    con.close()
    return {"items": items}




# ---------------------------------------------------------------------
# Clean Dashboard UI
# This avoids the old broken dashboard JavaScript and directly reads queue APIs.
# ---------------------------------------------------------------------
@app.get("/ui/dashboard-clean", response_class=HTMLResponse)
def dashboard_clean_ui():
    return """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>STEMI Clean Workflow Dashboard</title>
  <style>
    body{
      margin:0;
      padding:28px;
      background:#0d1018;
      color:#f7e9e4;
      font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
    }
    .nav{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}
    .nav a{
      color:#fff;
      text-decoration:none;
      padding:9px 14px;
      border-radius:999px;
      background:#141927;
      border:1px solid #293044;
      font-weight:700;
    }
    .hero,.card{
      background:#161b27;
      border:1px solid #293044;
      border-radius:22px;
      padding:18px;
      margin-bottom:18px;
      box-shadow:0 10px 30px rgba(0,0,0,.25);
    }
    h1{font-size:30px;margin:0 0 8px;font-weight:800}
    h2{font-size:22px;margin:0 0 14px;font-weight:800}
    .muted{color:#aeb6c8}
    .controls{display:flex;gap:12px;flex-wrap:wrap;margin-top:16px}
    button{
      border:0;
      border-radius:12px;
      padding:10px 14px;
      background:#77564f;
      color:white;
      font-weight:800;
      cursor:pointer;
    }
    .counts{
      display:grid;
      grid-template-columns:repeat(4,minmax(0,1fr));
      gap:14px;
      margin-bottom:18px;
    }
    .count-card{
      background:#151a26;
      border:1px solid #30374a;
      border-radius:18px;
      padding:18px;
    }
    .count-card .label{font-size:14px;color:#b8c0d0;font-weight:800}
    .count-card .value{font-size:34px;font-weight:900;margin-top:8px}
    .grid{
      display:grid;
      grid-template-columns:repeat(2,minmax(0,1fr));
      gap:18px;
    }
    .patient-card{
      background:linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
      border:1px solid rgba(255,255,255,.12);
      border-radius:18px;
      padding:14px;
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
    .case-id,.time{font-size:12px;color:#aeb6c8;margin-top:4px}
    .chips{display:flex;gap:8px;flex-wrap:wrap}
    .chip{
      border:1px solid #4a5570;
      border-radius:999px;
      padding:7px 10px;
      font-size:12px;
      font-weight:800;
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
    .field .v{font-size:13px;font-weight:800;color:#fff}
    .section-list{
      max-height:560px;
      overflow:auto;
      padding-right:6px;
    }
    .bar-row{
      display:grid;
      grid-template-columns:180px 1fr 50px;
      gap:10px;
      align-items:center;
      margin:10px 0;
    }
    .bar{
      height:12px;
      border-radius:999px;
      background:#0c0f16;
      overflow:hidden;
      border:1px solid #293044;
    }
    .bar-fill{
      height:100%;
      background:#ffd36b;
      width:0%;
    }
    @media(max-width:1000px){
      .counts,.grid{grid-template-columns:1fr}
      .patient-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
    }
  </style>
</head>
<body>
  <div class="nav">
    <a href="/ui/spoke">Spoke Desk</a>
    <a href="/ui/hub">Hub Review</a>
    <a href="/ui/dashboard-clean">Dashboard</a>
    <a href="/ui/hospital">Hospital Preparedness</a>
    <a href="/ui/upload">ECG Upload Desk</a>
  </div>

  <div class="hero">
    <h1>Workflow Dashboard</h1>
    <div class="muted">Clean dashboard reading directly from queue APIs. No old broken renderer nonsense, thankfully.</div>
    <div class="controls">
      <button onclick="loadDashboard()">Refresh Dashboard</button>
      <button onclick="runEmergencyCase()">Run Emergency Case</button>
      <span class="muted" id="lastRefresh">Last refresh: Never</span>
    </div>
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
    <div class="card">
      <h2>Needs Hub Review</h2>
      <div id="hubList" class="section-list"></div>
    </div>
    <div class="card">
      <h2>Needs Spoke Action</h2>
      <div id="spokeList" class="section-list"></div>
    </div>
    <div class="card">
      <h2>Completed, Not Closed</h2>
      <div id="completedList" class="section-list"></div>
    </div>
    <div class="card">
      <h2>Closed Cases</h2>
      <div id="closedList" class="section-list"></div>
    </div>
  </div>

<script>
function esc(s){
  return String(s ?? "").replace(/[&<>"']/g, m => ({
    "&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;","'":"&#39;"
  }[m]));
}
function title(s){
  return String(s || "N/A").replace(/_/g, " ").replace(/\\b\\w/g, c => c.toUpperCase());
}
function payloadOf(item){
  return item.payload || item.case_payload || (item.case && item.case.payload) || {};
}
function getVal(item, keys, fallback="N/A"){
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
function card(item, mode=""){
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
        <div class="field"><div class="k">Open</div><div class="v"><a style="color:#ffd36b" href="/ui/spoke?case_id=${encodeURIComponent(caseId)}">Open case</a></div></div>
      </div>
    </div>
  `;
}
async function fetchJson(url){
  const r = await fetch(url, {cache:"no-store"});
  if(!r.ok) throw new Error(url + " failed " + r.status);
  return await r.json();
}
async function loadQueue(stage){
  return await fetchJson("/queues/" + stage);
}
function renderList(id, items, critical=false){
  const el = document.getElementById(id);
  el.innerHTML = items.length ? items.map(x => card(x, critical ? "critical" : "")).join("") : "<div class='muted'>No cases.</div>";
}
function renderBars(counts){
  const total = Math.max(1, counts.hub + counts.spoke + counts.completed + counts.closed);
  const rows = [
    ["Needs Hub Review", counts.hub],
    ["Needs Spoke Action", counts.spoke],
    ["Completed, Not Closed", counts.completed],
    ["Closed Cases", counts.closed]
  ];
  document.getElementById("bars").innerHTML = rows.map(([label, value]) => {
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
async function loadDashboard(){
  try{
    const [hub, spoke, completed, closed] = await Promise.all([
      loadQueue("awaiting_hub_review"),
      loadQueue("awaiting_spoke_action"),
      loadQueue("completed_not_closed"),
      loadQueue("closed")
    ]);

    const hubItems = hub.items || [];
    const spokeItems = spoke.items || [];
    const completedItems = completed.items || [];
    const closedItems = closed.items || [];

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
    renderList("spokeList", spokeItems);
    renderList("completedList", completedItems);
    renderList("closedList", closedItems);

    const all = [...hubItems, ...spokeItems, ...completedItems, ...closedItems]
      .sort((a,b) => new Date(getVal(b, ["updated_at"], 0)) - new Date(getVal(a, ["updated_at"], 0)));
    renderList("recentCases", all.slice(0, 12));

    document.getElementById("lastRefresh").textContent = "Last refresh: " + new Date().toLocaleTimeString();
  }catch(e){
    console.error(e);
    alert("Dashboard load failed. Check console.");
  }
}
async function runEmergencyCase(){
  try{
    await fetchJson("/realtime/run-emergency-case", {method:"POST"});
  }catch(e){
    try{ await fetchJson("/run-emergency-case", {method:"POST"}); }catch(_){}
  }
  await loadDashboard();
}
document.addEventListener("DOMContentLoaded", loadDashboard);
setTimeout(loadDashboard, 500);
</script>
</body>
</html>
    """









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
      font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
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
      padding: 9px 14px;
      border-radius: 999px;
      background: #141927;
      border: 1px solid #293044;
      font-weight: 700;
    }
    .hero, .card {
      background: #161b27;
      border: 1px solid #293044;
      border-radius: 22px;
      padding: 18px;
      margin-bottom: 18px;
      box-shadow: 0 10px 30px rgba(0,0,0,.25);
    }
    h1 { font-size: 30px; margin: 0 0 8px; font-weight: 800; }
    h2 { font-size: 18px; margin: 0 0 14px; font-weight: 800; }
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
      padding: 10px 14px;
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
      font-size: 34px;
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
      padding: 14px;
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
      font-size: 18px;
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


function hasPatientName(item) {
  const p = payloadOf(item);
  const name = (
    item.patient_name ||
    p.patient_name ||
    (item.case && item.case.patient_name) ||
    ""
  ).toString().trim().toLowerCase();

  return name &&
    name !== "null" &&
    name !== "none" &&
    name !== "n/a" &&
    name !== "na" &&
    name !== "unnamed patient";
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

    const hubItems = (results[0].items || []).filter(hasPatientName);
    const spokeItems = (results[1].items || []).filter(hasPatientName);
    const completedItems = (results[2].items || []).filter(hasPatientName);
    const closedItems = (results[3].items || []).filter(hasPatientName);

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




# ===== HUB_ROUTE_OVERRIDE_START =====
from fastapi import Body as _HubBody
from fastapi.responses import HTMLResponse as _HubHTMLResponse

# Remove old broken /ui/hub GET route
app.router.routes[:] = [
    route for route in app.router.routes
    if not (
        getattr(route, "path", None) == "/ui/hub"
        and "GET" in getattr(route, "methods", set())
    )
]

def _hub_table_info(con, table):
    return con.execute(f"PRAGMA table_info({table})").fetchall()

def _hub_has_table(con, table):
    row = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,)
    ).fetchone()
    return row is not None

def _hub_default_value(col):
    from datetime import datetime, timezone
    c = str(col or "").lower()

    if c == "reviewer_name":
        return "Dr. Meera Rao"
    if c == "reviewer_role":
        return "Hub Cardiologist"
    if c in ("reviewer_id", "user_id", "doctor_id"):
        return "hub_demo_user"
    if c in ("hub_decision", "decision", "decision_code", "review_decision"):
        return "approve_thrombolysis"
    if c in ("review_status", "status"):
        return "completed"
    if c in ("notes", "review_notes", "comments", "remarks"):
        return "Proceed as per protocol."
    if c in ("reviewed_at", "created_at", "updated_at"):
        return datetime.now(timezone.utc).isoformat()
    if c.endswith("_json"):
        return "{}"
    return "demo"

def _hub_insert_dynamic(con, table, data):
    if not _hub_has_table(con, table):
        return

    info = _hub_table_info(con, table)
    cols = [r["name"] for r in info]
    usable = {k: v for k, v in data.items() if k in cols}

    for r in info:
        col = r["name"]
        required = bool(r["notnull"])
        pk = bool(r["pk"])
        has_default = r["dflt_value"] is not None

        if required and not pk and not has_default and col not in usable:
            usable[col] = _hub_default_value(col)

    if not usable:
        return

    sql = f"INSERT INTO {table} ({', '.join(usable.keys())}) VALUES ({', '.join(['?'] * len(usable))})"
    con.execute(sql, list(usable.values()))

@app.post("/hub-review-submit")
def hub_review_submit(payload: dict = _HubBody(...)):
    import sqlite3
    from datetime import datetime, timezone
    from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

    case_id = str(payload.get("case_id") or "").strip()
    if not case_id:
        return {"ok": False, "error": "case_id is required"}

    reviewer_name = str(payload.get("reviewer_name") or "Dr. Meera Rao").strip()
    reviewer_role = str(payload.get("reviewer_role") or "Hub Cardiologist").strip()
    decision = str(payload.get("decision") or "approve_thrombolysis").strip()
    approved = bool(payload.get("approved_thrombolysis", True))
    remarks = str(payload.get("remarks") or "Proceed as per protocol.").strip()

    now = datetime.now(timezone.utc).isoformat()
    db_path = get_db_path()

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row

    _hub_insert_dynamic(con, "hub_reviews", {
        "case_id": case_id,
        "reviewer_name": reviewer_name,
        "reviewer_role": reviewer_role,
        "reviewer_id": "hub_demo_user",
        "hub_decision": decision,
        "decision": decision,
        "decision_code": decision,
        "approved_thrombolysis": int(approved),
        "review_status": "completed",
        "remarks": remarks,
        "notes": remarks,
        "review_notes": remarks,
        "reviewed_at": now,
        "created_at": now,
        "updated_at": now,
    })

    next_status = "hub_review_approved" if approved else "hub_review_rejected"
    try:
        con.execute(
            "UPDATE cases SET status=?, updated_at=? WHERE case_id=?",
            (next_status, now, case_id)
        )
    except Exception:
        pass

    con.commit()
    con.close()

    return {
        "ok": True,
        "case_id": case_id,
        "status": next_status,
        "message": "Hub review submitted successfully."
    }

@app.get("/ui/hub", response_class=_HubHTMLResponse)
def hub_existing_url_clean():
    return """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>STEMI Hub Review</title>
  <style>
    body{
      margin:0;
      padding:28px;
      background:#0d1018;
      color:#f7e9e4;
      font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
      
    }
    .nav{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}
    .nav a{
      color:#fff;
      text-decoration:none;
      padding:9px 14px;
      border-radius:999px;
      background:#141927;
      border:1px solid #293044;
      font-weight:800;
    }
    .hero,.card{
      background:#161b27;
      border:1px solid #293044;
      border-radius:22px;
      padding:18px;
      margin-bottom:18px;
      box-shadow:0 10px 30px rgba(0,0,0,.25);
    }
    h1{font-size:30px;margin:0 0 8px;font-weight:800}
    h2{font-size:22px;margin:0 0 14px;font-weight:800}
    .muted{color:#aeb6c8}
    .controls,.row{
      display:flex;
      gap:12px;
      flex-wrap:wrap;
      align-items:end;
      margin-top:16px;
    }
    .col{flex:1;min-width:220px}
    label{
      display:block;
      color:#b8c0d0;
      font-size:13px;
      margin-bottom:6px;
      font-weight:800;
    }
    input,select,textarea{
      width:100%;
      box-sizing:border-box;
      border:1px solid #293044;
      border-radius:12px;
      background:#0f131d;
      color:#fff;
      padding:12px;
      font-family:inherit;
      font-weight:700;
    }
    textarea{min-height:82px}
    button{
      border:0;
      border-radius:12px;
      padding:10px 14px;
      background:#5c4773;
      color:white;
      font-weight:900;
      cursor:pointer;
      font-family:inherit;
    }
    .layout{
      display:grid;
      grid-template-columns:1.05fr .95fr;
      gap:18px;
    }
    .patient-card{
      background:linear-gradient(180deg, rgba(255,80,80,.16), rgba(255,255,255,.025));
      border:1px solid #ff705d;
      border-radius:18px;
      padding:14px;
      margin:12px 0;
      cursor:pointer;
    }
    .patient-card:hover{filter:brightness(1.08)}
    .patient-head{
      display:flex;
      justify-content:space-between;
      gap:12px;
      align-items:flex-start;
      flex-wrap:wrap;
    }
    .patient-name{font-size:18px;font-weight:800;color:#fff1eb}
    .case-id,.time{font-size:12px;color:#aeb6c8;margin-top:4px}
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
    .patient-grid{
      display:grid;
      grid-template-columns:repeat(3,minmax(0,1fr));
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
      max-height:620px;
      overflow:auto;
      padding-right:6px;
    }
    .status{
      margin-top:12px;
      color:#79e6ae;
      font-weight:900;
    }
    @media(max-width:1000px){
      .layout{grid-template-columns:1fr}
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
    <h1>Hub Review Desk</h1>
    <div class="muted">Pending STEMI cases waiting for hub cardiologist review and decision.</div>
    <div class="controls">
      <button onclick="loadPendingCases()">Refresh pending cases</button>
      <span class="muted" id="lastRefresh">Last refresh: Never</span>
      <span class="muted" id="countText">Pending: 0</span>
    </div>
  </div>

  <div class="layout">
    <div class="card">
      <h2>Pending cases</h2>
      <div class="row">
        <div class="col">
          <label>Search case / patient</label>
          <input id="searchBox" placeholder="Type patient name or case id..." oninput="renderCases()" />
        </div>
      </div>
      <div id="pendingCases" class="section-list">
        <div class="muted">Loading pending cases...</div>
      </div>
    </div>

    <div class="card">
      <h2>Submit hub review</h2>

      <div class="row">
        <div class="col">
          <label>Case ID</label>
          <input id="case_id" placeholder="Select a case from left" />
        </div>
      </div>

      <div class="row">
        <div class="col">
          <label>Reviewer name</label>
          <input id="reviewer_name" value="Dr. Meera Rao" />
        </div>
        <div class="col">
          <label>Reviewer role</label>
          <input id="reviewer_role" value="Hub Cardiologist" />
        </div>
      </div>

      <div class="row">
        <div class="col">
          <label>Decision</label>
          <select id="decision">
            <option value="approve_thrombolysis">Approve thrombolysis</option>
            <option value="reject_thrombolysis">Reject thrombolysis</option>
            <option value="request_more_data">Request more data</option>
            <option value="transfer_to_pci">Transfer to PCI center</option>
          </select>
        </div>
        <div class="col">
          <label>Approved thrombolysis</label>
          <select id="approved_thrombolysis">
            <option value="true">Yes</option>
            <option value="false">No</option>
          </select>
        </div>
      </div>

      <div class="row">
        <div class="col">
          <label>Remarks</label>
          <textarea id="remarks">Proceed as per protocol.</textarea>
        </div>
      </div>

      <div class="controls">
        <button onclick="submitReview()">Submit review</button>
        <button onclick="loadLatestReview()">Load latest review</button>
      </div>

      <div id="reviewStatus" class="status">Waiting.</div>
      <div id="selectedSummary" class="card" style="margin-top:16px;background:#101520;">
        No case selected yet.
      </div>
    </div>
  </div>

<script>
let pendingItems = [];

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

function patientCard(item){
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
  const stage = getVal(item, ["journey_stage", "stage"], "awaiting_hub_review");
  const decision = getVal(item, ["latest_decision_code", "decision_code"], "N/A");
  const updated = getVal(item, ["updated_at"], "N/A");

  return `
    <div class="patient-card" onclick="selectCase('${esc(caseId)}')">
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
      </div>
    </div>
  `;
}

async function fetchJson(url, options){
  const r = await fetch(url, Object.assign({cache:"no-store"}, options || {}));
  if(!r.ok) throw new Error(url + " failed " + r.status);
  return await r.json();
}

async function loadPendingCases(){
  const out = document.getElementById("pendingCases");
  out.innerHTML = "<div class='muted'>Loading pending cases...</div>";

  try{
    const data = await fetchJson("/queues/awaiting_hub_review");
    pendingItems = (data.items || []).filter(hasPatientName);
    document.getElementById("countText").textContent = "Pending: " + pendingItems.length;
    document.getElementById("lastRefresh").textContent = "Last refresh: " + new Date().toLocaleTimeString();
    renderCases();
  }catch(e){
    console.error(e);
    out.innerHTML = "<div class='muted'>Could not load pending cases. Check /queues/awaiting_hub_review.</div>";
  }
}

function renderCases(){
  const q = (document.getElementById("searchBox").value || "").toLowerCase().trim();
  const filteredBase = pendingItems.filter(hasPatientName);
  const filtered = q ? filteredBase.filter(function(item){
    const p = payloadOf(item);
    return String(item.case_id || "").toLowerCase().includes(q)
      || String(p.patient_name || item.patient_name || "").toLowerCase().includes(q)
      || String(p.gender || item.gender || "").toLowerCase().includes(q);
  }) : filteredBase;

  document.getElementById("pendingCases").innerHTML = filtered.length
    ? filtered.map(patientCard).join("")
    : "<div class='muted'>No pending hub-review cases found.</div>";
}

function selectCase(caseId){
  const item = pendingItems.find(x => String(x.case_id) === String(caseId));
  document.getElementById("case_id").value = caseId;

  if(item){
    document.getElementById("selectedSummary").innerHTML = patientCard(item);
  }else{
    document.getElementById("selectedSummary").innerHTML = "Selected case: " + esc(caseId);
  }
}

async function submitReview(){
  const payload = {
    case_id: document.getElementById("case_id").value.trim(),
    reviewer_name: document.getElementById("reviewer_name").value.trim(),
    reviewer_role: document.getElementById("reviewer_role").value.trim(),
    decision: document.getElementById("decision").value,
    approved_thrombolysis: document.getElementById("approved_thrombolysis").value === "true",
    remarks: document.getElementById("remarks").value.trim()
  };

  if(!payload.case_id){
    document.getElementById("reviewStatus").textContent = "Select a case first.";
    return;
  }

  try{
    const res = await fetchJson("/hub-review-submit", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify(payload)
    });
    document.getElementById("reviewStatus").textContent = res.message || "Review submitted.";
    await loadPendingCases();
  }catch(e){
    console.error(e);
    document.getElementById("reviewStatus").textContent = "Submit failed: " + e.message;
  }
}

async function loadLatestReview(){
  const caseId = document.getElementById("case_id").value.trim();
  if(!caseId){
    document.getElementById("reviewStatus").textContent = "Select a case first.";
    return;
  }
  document.getElementById("reviewStatus").textContent = "Latest review loading is handled after submit in this cleaned UI.";
}

window.addEventListener("load", loadPendingCases);
setTimeout(loadPendingCases, 500);
</script>
</body>
</html>
    """
# ===== HUB_ROUTE_OVERRIDE_END =====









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


function hasPatientName(item) {
  const p = payloadOf(item);
  const name = (
    item.patient_name ||
    p.patient_name ||
    (item.case && item.case.patient_name) ||
    ""
  ).toString().trim().toLowerCase();

  return name &&
    name !== "null" &&
    name !== "none" &&
    name !== "n/a" &&
    name !== "na" &&
    name !== "unnamed patient";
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

    queues.awaiting_hub_review = (results[0] || []).filter(hasPatientName);
    queues.awaiting_spoke_action = (results[1] || []).filter(hasPatientName);
    queues.completed_not_closed = (results[2] || []).filter(hasPatientName);
    queues.closed = (results[3] || []).filter(hasPatientName);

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




# ===== HUB_PENDING_CASES_ENDPOINT_START =====
@app.get("/hub-pending-cases")
def hub_pending_cases(limit: int = 50):
    import sqlite3
    import json
    from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

    limit = max(1, min(int(limit or 50), 200))

    con = sqlite3.connect(get_db_path())
    con.row_factory = sqlite3.Row

    def has_table(table):
        row = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,)
        ).fetchone()
        return row is not None

    def table_columns(table):
        if not has_table(table):
            return []
        return [r["name"] for r in con.execute(f"PRAGMA table_info({table})").fetchall()]

    def has_hub_review(case_id):
        if not has_table("hub_reviews"):
            return False
        try:
            row = con.execute(
                "SELECT 1 FROM hub_reviews WHERE case_id=? LIMIT 1",
                (case_id,)
            ).fetchone()
            return row is not None
        except Exception:
            return False

    def latest_eval(case_id):
        if not has_table("evaluations"):
            return {}

        cols = table_columns("evaluations")
        order_col = "created_at" if "created_at" in cols else ("id" if "id" in cols else "rowid")

        try:
            r = con.execute(
                f"SELECT * FROM evaluations WHERE case_id=? ORDER BY {order_col} DESC LIMIT 1",
                (case_id,)
            ).fetchone()
        except Exception:
            return {}

        if not r:
            return {}

        d = dict(r)
        result = {}

        for key in ["result_json", "result"]:
            if key in d and d.get(key):
                try:
                    result = json.loads(d.get(key) or "{}")
                    break
                except Exception:
                    pass

        return {
            "decision_code": d.get("decision_code") or result.get("decision_code"),
            "headline": d.get("headline") or result.get("headline"),
            "result": result,
        }

    rows = con.execute("""
        SELECT case_id, status, created_at, updated_at, payload_json
        FROM cases
        ORDER BY updated_at DESC
        LIMIT 500
    """).fetchall()

    items = []

    for r in rows:
        case_id = r["case_id"]
        status = r["status"]

        try:
            payload = json.loads(r["payload_json"] or "{}")
        except Exception:
            payload = {}

        patient_name = str(payload.get("patient_name") or "").strip()

        # Hide garbage emergency demo rows with no real patient name.
        if not patient_name or patient_name.lower() in ["null", "none", "n/a", "na", "unnamed patient"]:
            continue

        pending_status = str(status or "").lower() in [
            "evaluated",
            "pending_hub_review",
            "awaiting_hub_review"
        ]

        # Include explicit seeded pending cases and evaluated cases without a hub review.
        is_pending_hub = (
            case_id.startswith("PENDING_HUB_")
            or case_id.startswith("DEMO_STEMI_HUB_")
            or (pending_status and not has_hub_review(case_id))
        )

        if not is_pending_hub:
            continue

        ev = latest_eval(case_id)

        items.append({
            "case_id": case_id,
            "status": status,
            "journey_stage": "awaiting_hub_review",
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "payload": payload,
            "patient_name": patient_name,
            "age": payload.get("age"),
            "gender": payload.get("gender"),
            "pulse_bpm": payload.get("pulse_bpm"),
            "systolic_bp": payload.get("systolic_bp"),
            "diastolic_bp": payload.get("diastolic_bp"),
            "spo2": payload.get("spo2"),
            "chest_pain": payload.get("chest_pain"),
            "latest_evaluation": ev,
            "latest_decision_code": ev.get("decision_code") or payload.get("decision_code") or "eligible_after_hub_approval",
        })

        if len(items) >= limit:
            break

    con.close()
    return {"count": len(items), "items": items}
# ===== HUB_PENDING_CASES_ENDPOINT_END =====


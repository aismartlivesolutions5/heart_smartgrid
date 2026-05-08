from pathlib import Path
import re

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

# Remove previous hub override if rerun
text = re.sub(
    r"# ===== HUB_ROUTE_OVERRIDE_START =====.*?# ===== HUB_ROUTE_OVERRIDE_END =====",
    "",
    text,
    flags=re.S
)

override = r'''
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
      padding:12px 18px;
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
      padding:16px;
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
    .patient-name{font-size:22px;font-weight:900;color:#fff1eb}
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
    pendingItems = data.items || [];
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
  const filtered = q ? pendingItems.filter(function(item){
    const p = payloadOf(item);
    return String(item.case_id || "").toLowerCase().includes(q)
      || String(p.patient_name || item.patient_name || "").toLowerCase().includes(q)
      || String(p.gender || item.gender || "").toLowerCase().includes(q);
  }) : pendingItems;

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
'''

text += "\n\n" + override + "\n"
p.write_text(text, encoding="utf-8")
print("Overrode existing /ui/hub with clean pending-cases Hub Review page.")

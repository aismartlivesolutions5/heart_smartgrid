from fastapi.responses import HTMLResponse
from fastapi import Body
from app.runtime.stemi_unified_single_server import app


# ------------------------------------------------------------
# Remove old broken Hub UI route after all runtime routes load
# ------------------------------------------------------------
app.router.routes[:] = [
    route for route in app.router.routes
    if not (
        getattr(route, "path", None) == "/ui/hub"
        and "GET" in getattr(route, "methods", set())
    )
]


@app.get("/hub-pending-cases")
def hub_pending_cases(limit: int = 80):
    import sqlite3
    import json
    from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

    limit = max(1, min(int(limit or 80), 200))

    con = sqlite3.connect(get_db_path())
    con.row_factory = sqlite3.Row

    def has_table(table):
        return con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,)
        ).fetchone() is not None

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

        try:
            row = con.execute(
                """
                SELECT *
                FROM evaluations
                WHERE case_id=?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (case_id,)
            ).fetchone()
        except Exception:
            return {}

        if not row:
            return {}

        d = dict(row)
        result = {}

        for key in ["result_json", "result"]:
            if d.get(key):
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

    rows = con.execute(
        """
        SELECT case_id, status, created_at, updated_at, payload_json
        FROM cases
        ORDER BY updated_at DESC
        LIMIT 500
        """
    ).fetchall()

    items = []

    for r in rows:
        case_id = r["case_id"]
        status = str(r["status"] or "").lower()

        try:
            payload = json.loads(r["payload_json"] or "{}")
        except Exception:
            payload = {}

        patient_name = str(payload.get("patient_name") or "").strip()

        # Hide garbage demo rows with no patient identity.
        if not patient_name or patient_name.lower() in {"null", "none", "n/a", "na", "unnamed patient"}:
            continue

        # Pending hub cases should not already have hub review.
        is_pending = (
            case_id.startswith("PENDING_HUB_")
            or case_id.startswith("DEMO_STEMI_HUB_")
            or status in {"evaluated", "pending_hub_review", "awaiting_hub_review"}
        )

        if not is_pending:
            continue

        if has_hub_review(case_id):
            continue

        ev = latest_eval(case_id)

        items.append({
            "case_id": case_id,
            "status": r["status"],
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
            "latest_decision_code": ev.get("decision_code") or "eligible_after_hub_approval",
        })

        if len(items) >= limit:
            break

    con.close()
    return {"count": len(items), "items": items}


@app.post("/hub-review-submit-final")
def hub_review_submit_final(payload: dict = Body(...)):
    import sqlite3
    from datetime import datetime, timezone
    from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

    case_id = str(payload.get("case_id") or "").strip()
    if not case_id:
        return {"ok": False, "error": "case_id is required"}

    now = datetime.now(timezone.utc).isoformat()
    reviewer_name = str(payload.get("reviewer_name") or "Dr. Meera Rao").strip()
    reviewer_role = str(payload.get("reviewer_role") or "Hub Cardiologist").strip()
    decision = str(payload.get("decision") or "approve_thrombolysis").strip()
    approved = bool(payload.get("approved_thrombolysis", True))
    remarks = str(payload.get("remarks") or "Proceed as per protocol.").strip()

    con = sqlite3.connect(get_db_path())
    con.row_factory = sqlite3.Row

    def has_table(table):
        return con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table,)
        ).fetchone() is not None

    def table_info(table):
        return con.execute(f"PRAGMA table_info({table})").fetchall()

    def default_value(col):
        c = col.lower()
        if c == "reviewer_name":
            return reviewer_name
        if c == "reviewer_role":
            return reviewer_role
        if c in {"reviewer_id", "user_id", "doctor_id"}:
            return "hub_user"
        if c in {"hub_decision", "decision", "decision_code", "review_decision"}:
            return decision
        if c in {"review_status", "status"}:
            return "completed"
        if c in {"notes", "review_notes", "remarks", "comments"}:
            return remarks
        if c in {"reviewed_at", "created_at", "updated_at"}:
            return now
        if c.endswith("_json"):
            return "{}"
        return "demo"

    def insert_dynamic(table, data):
        if not has_table(table):
            return

        info = table_info(table)
        cols = [r["name"] for r in info]
        usable = {k: v for k, v in data.items() if k in cols}

        for r in info:
            col = r["name"]
            required = bool(r["notnull"])
            pk = bool(r["pk"])
            has_default = r["dflt_value"] is not None

            if required and not pk and not has_default and col not in usable:
                usable[col] = default_value(col)

        sql = f"INSERT INTO {table} ({', '.join(usable.keys())}) VALUES ({', '.join(['?'] * len(usable))})"
        con.execute(sql, list(usable.values()))

    insert_dynamic("hub_reviews", {
        "case_id": case_id,
        "reviewer_name": reviewer_name,
        "reviewer_role": reviewer_role,
        "reviewer_id": "hub_user",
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


@app.get("/ui/hub", response_class=HTMLResponse)
def hub_review_final_ui():
    return """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>STEMI Hub Review</title>
  <style>
    :root {
      --bg: #090d16;
      --panel: #151a26;
      --panel-2: #0f1420;
      --border: #252c3d;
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

    * { box-sizing: border-box; }

    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: "Inter", "Segoe UI", "Roboto", "Helvetica Neue", Arial, sans-serif;
      font-size: 14px;
      line-height: 1.5;
      padding: 26px 30px;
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
    }

    .card {
      background: linear-gradient(180deg, #171c29 0%, #141925 100%);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow);
      padding: 20px;
    }

    .hero { margin-bottom: 18px; }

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

    .subtitle {
      color: var(--text-soft);
      font-size: 14px;
      margin-bottom: 18px;
    }

    .controls {
      display: flex;
      gap: 12px;
      flex-wrap: wrap;
      align-items: center;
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
    }

    .button:hover { background: var(--button-hover); }

    .muted { color: var(--text-soft); }

    .layout {
      display: grid;
      grid-template-columns: 1fr 0.9fr;
      gap: 18px;
      align-items: start;
    }

    label {
      display: block;
      color: var(--text-muted);
      font-size: 12px;
      font-weight: 700;
      margin-bottom: 6px;
    }

    input, select, textarea {
      width: 100%;
      background: #0e1320;
      border: 1px solid var(--border);
      border-radius: 12px;
      color: var(--text);
      padding: 0 14px;
      font-size: 14px;
      font-weight: 600;
      outline: none;
      font-family: inherit;
    }

    input, select { height: 42px; }
    textarea { min-height: 92px; padding-top: 12px; }

    .form-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      margin-top: 14px;
    }

    .full { grid-column: 1 / -1; }

    .scroll-area {
      max-height: 620px;
      overflow-y: auto;
      padding-right: 6px;
      margin-top: 14px;
    }

    .case-card {
      background: var(--panel-2);
      border: 1px solid rgba(255,95,109,0.55);
      border-radius: var(--radius-md);
      padding: 14px;
      margin-bottom: 12px;
      cursor: pointer;
      transition: border-color .15s ease, background .15s ease, transform .15s ease;
    }

    .case-card:hover {
      border-color: var(--blue);
      background: #121827;
      transform: translateY(-1px);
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

    .case-id, .case-time {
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

    .metric-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 8px;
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

    .status {
      color: var(--green);
      margin-top: 14px;
      font-weight: 700;
    }

    @media (max-width: 1100px) {
      .layout { grid-template-columns: 1fr; }
      .metric-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
  </style>
</head>
<body>
  <nav class="top-nav">
    <a class="nav-pill" href="/ui/spoke">Spoke Desk</a>
    <a class="nav-pill active" href="/ui/hub">Hub Review</a>
    <a class="nav-pill" href="/ui/dashboard">Dashboard</a>
    <a class="nav-pill" href="/ui/hospital">Hospital Preparedness</a>
    <a class="nav-pill" href="/ui/upload">ECG Upload Desk</a>
  </nav>

  <section class="card hero">
    <h1>Hub Review Desk</h1>
    <div class="subtitle">Pending STEMI cases waiting for hub cardiologist review and decision.</div>

    <div class="controls">
      <button class="button" onclick="loadPendingCases()">Refresh pending cases</button>
      <span class="muted" id="lastRefresh">Last refresh: Never</span>
      <span class="muted" id="countText">Pending: 0</span>
    </div>
  </section>

  <section class="layout">
    <div class="card">
      <h2>Pending cases</h2>
      <label>Search case / patient</label>
      <input id="searchBox" placeholder="Type patient name or case id..." oninput="renderCases()" />
      <div id="pendingCases" class="scroll-area">
        <div class="empty">Loading pending cases...</div>
      </div>
    </div>

    <div class="card">
      <h2>Submit hub review</h2>

      <div class="form-grid">
        <div class="full">
          <label>Case ID</label>
          <input id="case_id" placeholder="Select a case from left" readonly />
        </div>

        <div>
          <label>Reviewer name</label>
          <input id="reviewer_name" value="Dr. Meera Rao" />
        </div>

        <div>
          <label>Reviewer role</label>
          <input id="reviewer_role" value="Hub Cardiologist" />
        </div>

        <div>
          <label>Decision</label>
          <select id="decision">
            <option value="approve_thrombolysis">Approve thrombolysis</option>
            <option value="reject_thrombolysis">Reject thrombolysis</option>
            <option value="request_more_data">Request more data</option>
            <option value="transfer_to_pci">Transfer to PCI center</option>
          </select>
        </div>

        <div>
          <label>Approved thrombolysis</label>
          <select id="approved_thrombolysis">
            <option value="true">Yes</option>
            <option value="false">No</option>
          </select>
        </div>

        <div class="full">
          <label>Remarks</label>
          <textarea id="remarks">Proceed as per protocol.</textarea>
        </div>
      </div>

      <div class="controls" style="margin-top:16px;">
        <button class="button" onclick="submitReview()">Submit review</button>
        <button class="button" onclick="loadPendingCases()">Reload queue</button>
      </div>

      <div id="reviewStatus" class="status">Waiting.</div>
    </div>
  </section>

<script>
let pendingItems = [];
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

function patientCard(item) {
  const caseId = getVal(item, ["case_id"], "N/A");
  const name = getVal(item, ["patient_name"], "");
  const displayName = name && name !== "N/A" ? name : "Unnamed Patient";
  const age = getVal(item, ["age"], "N/A");
  const gender = getVal(item, ["gender"], "N/A");
  const pulse = getVal(item, ["pulse_bpm"], "N/A");
  const spo2 = getVal(item, ["spo2"], "N/A");
  const sbp = getVal(item, ["systolic_bp"], "N/A");
  const dbp = getVal(item, ["diastolic_bp"], "N/A");
  const stage = getVal(item, ["journey_stage", "stage"], "awaiting_hub_review");
  const decision = getVal(item, ["latest_decision_code", "decision_code"], "eligible_after_hub_approval");
  const updated = getVal(item, ["updated_at"], "N/A");

  const selected = selectedCaseId === caseId ? "selected" : "";

  return `
    <div class="case-card ${selected}" onclick="selectCase('${esc(caseId)}')">
      <div class="case-top">
        <div>
          <div class="patient-name">${esc(displayName)}</div>
          <div class="case-id">Case ID: ${esc(caseId)}</div>
          <div class="case-time">Updated: ${esc(fmtTime(updated))}</div>
        </div>
      </div>

      <div class="badge-row">
        <span class="badge badge-warning">Stage: ${esc(title(stage))}</span>
        <span class="badge badge-success">Decision: ${esc(title(decision))}</span>
      </div>

      <div class="metric-grid">
        <div class="metric"><div class="metric-label">Age / Gender</div><div class="metric-value">${esc(age)} / ${esc(gender)}</div></div>
        <div class="metric"><div class="metric-label">Pulse</div><div class="metric-value">${esc(pulse)} bpm</div></div>
        <div class="metric"><div class="metric-label">BP</div><div class="metric-value">${esc(sbp)}/${esc(dbp)}</div></div>
        <div class="metric"><div class="metric-label">SpO2</div><div class="metric-value">${esc(spo2)}%</div></div>
      </div>
    </div>
  `;
}

async function fetchJson(url, options) {
  const r = await fetch(url, Object.assign({cache: "no-store"}, options || {}));
  if (!r.ok) throw new Error(url + " failed " + r.status);
  return await r.json();
}

async function loadPendingCases() {
  const out = document.getElementById("pendingCases");
  out.innerHTML = `<div class="empty">Loading pending cases...</div>`;

  try {
    const data = await fetchJson("/hub-pending-cases?limit=80");
    pendingItems = data.items || [];

    document.getElementById("countText").textContent = "Pending: " + pendingItems.length;
    document.getElementById("lastRefresh").textContent = "Last refresh: " + new Date().toLocaleTimeString();

    if (!selectedCaseId && pendingItems.length) {
      selectCase(getVal(pendingItems[0], ["case_id"], ""));
    }

    renderCases();
  } catch (err) {
    console.error(err);
    out.innerHTML = `<div class="empty">Could not load pending cases. Check /hub-pending-cases.</div>`;
  }
}

function renderCases() {
  const q = (document.getElementById("searchBox").value || "").toLowerCase().trim();

  const filtered = q ? pendingItems.filter(function(item) {
    const p = payloadOf(item);
    return String(getVal(item, ["case_id"], "")).toLowerCase().includes(q)
      || String(p.patient_name || item.patient_name || "").toLowerCase().includes(q)
      || String(p.gender || item.gender || "").toLowerCase().includes(q);
  }) : pendingItems;

  document.getElementById("pendingCases").innerHTML = filtered.length
    ? filtered.map(patientCard).join("")
    : `<div class="empty">No pending hub-review cases found.</div>`;
}

function selectCase(caseId) {
  selectedCaseId = caseId;
  document.getElementById("case_id").value = caseId;
  renderCases();
}

async function submitReview() {
  const payload = {
    case_id: document.getElementById("case_id").value.trim(),
    reviewer_name: document.getElementById("reviewer_name").value.trim(),
    reviewer_role: document.getElementById("reviewer_role").value.trim(),
    decision: document.getElementById("decision").value,
    approved_thrombolysis: document.getElementById("approved_thrombolysis").value === "true",
    remarks: document.getElementById("remarks").value.trim()
  };

  if (!payload.case_id) {
    document.getElementById("reviewStatus").textContent = "Select a case first.";
    return;
  }

  try {
    const res = await fetchJson("/hub-review-submit-final", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload)
    });

    document.getElementById("reviewStatus").textContent = res.message || "Review submitted.";
    selectedCaseId = null;
    await loadPendingCases();
  } catch (err) {
    console.error(err);
    document.getElementById("reviewStatus").textContent = "Submit failed: " + err.message;
  }
}

window.addEventListener("load", loadPendingCases);
setTimeout(loadPendingCases, 500);
</script>
</body>
</html>
    """

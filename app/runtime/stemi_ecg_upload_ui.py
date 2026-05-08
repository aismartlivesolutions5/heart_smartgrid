
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from fastapi import File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse

from app.runtime.stemi_ecg_file_ingestion_bridge import (
    ECGFileEvaluateRequest,
    ECGFilePredictRequest,
    _evaluate_from_file,
    _predict_from_file,
    app,
)


def _save_upload_to_temp(upload: UploadFile) -> Path:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in {".csv", ".xml"}:
        raise HTTPException(status_code=400, detail="Only .csv and .xml ECG files are supported.")

    temp_dir = Path(tempfile.mkdtemp(prefix="ecg_upload_ui_"))
    out_path = temp_dir / f"uploaded_ecg{suffix}"
    with out_path.open("wb") as f:
        shutil.copyfileobj(upload.file, f)
    return out_path


UPLOAD_HTML = r"""
<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>ECG Upload Desk</title>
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
    .wrap{max-width:1500px;margin:0 auto;padding:20px}
    .nav{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
    .nav a{color:var(--text);text-decoration:none;border:1px solid var(--stroke);padding:8px 12px;border-radius:999px;background:var(--panel)}
    .card{background:linear-gradient(180deg,var(--card),var(--card2));border:1px solid var(--stroke);border-radius:18px;padding:16px;margin-top:14px;box-shadow:0 12px 28px rgba(0,0,0,.22)}
    h1,h2,h3{margin:0 0 12px}
    .small{font-size:12px;color:var(--muted)}
    .grid{display:grid;grid-template-columns:0.95fr 1.05fr;gap:16px}
    .row{display:flex;gap:14px;flex-wrap:wrap}
    .col{flex:1;min-width:220px}
    label{display:block;font-size:12px;color:var(--muted);margin-bottom:6px}
    input,textarea,select,button{
      width:100%;border:1px solid var(--stroke);border-radius:12px;background:#0d1530;color:var(--text);padding:10px 12px;font-size:14px
    }
    textarea{min-height:76px;resize:vertical}
    button{cursor:pointer;background:linear-gradient(120deg,rgba(255,143,107,.28),rgba(247,198,111,.16))}
    button:hover{filter:brightness(1.08)}
    .summaryBox{border:1px solid var(--stroke);background:#0d1530;border-radius:14px;padding:14px;margin-top:10px}
    .headline{font-size:20px;font-weight:700}
    .subheadline{font-size:14px;color:var(--muted);margin-top:4px}
    .chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
    .chip{display:inline-block;padding:6px 10px;border-radius:999px;border:1px solid var(--stroke);background:#0a1327;font-size:12px}
    .chip.ok{color:var(--ok);border-color:#206e52}
    .chip.warn{color:var(--warn);border-color:#7a5d14}
    .chip.bad{color:var(--bad);border-color:#7d2c2c}
    .chip.blue{color:var(--blue);border-color:#855341}
    .chip.ghost{color:var(--muted);border-color:#4d5362}
    .statusline{margin-top:8px;font-size:13px}
    .good{color:var(--ok)} .warnText{color:var(--warn)} .badText{color:var(--bad)}
    .criticalText{color:#ff8f8f}
    .toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
    .pill{display:inline-flex;gap:7px;align-items:center;border:1px solid var(--stroke);border-radius:999px;padding:6px 10px;background:var(--panel);font-size:12px;color:var(--muted)}
    .dot{width:8px;height:8px;border-radius:50%;background:var(--warn)}
    .dot.live{background:var(--ok);box-shadow:0 0 0 0 rgba(120,215,176,.7);animation:pulse 1.7s infinite}
    .dot.red{background:#ff6b6b;box-shadow:0 0 0 0 rgba(255,107,107,.7);animation:pulseRed 1.2s infinite}
    @keyframes pulse{0%{box-shadow:0 0 0 0 rgba(120,215,176,.65)}70%{box-shadow:0 0 0 8px rgba(120,215,176,0)}100%{box-shadow:0 0 0 0 rgba(120,215,176,0)}}
    @keyframes pulseRed{0%{box-shadow:0 0 0 0 rgba(255,107,107,.65)}70%{box-shadow:0 0 0 9px rgba(255,107,107,0)}100%{box-shadow:0 0 0 0 rgba(255,107,107,0)}}
    .dangerBtn{background:linear-gradient(120deg,rgba(255,107,107,.38),rgba(247,124,124,.16))}
    table{width:100%;border-collapse:collapse}
    th,td{border-bottom:1px solid rgba(255,255,255,.08);padding:8px;text-align:left;font-size:13px;vertical-align:top}
    th{color:var(--muted);font-weight:600}
    @media (max-width:1100px){.grid{grid-template-columns:1fr}}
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

  <div class="card">
    <h1>ECG Upload Desk</h1>
    <div class="small">Upload ECG files, simulate ambulance live stream, run full STEMI workflow, and sync to external systems from a single desk.</div>
    <div class="toolbar" style="margin-top:10px">
      <div id="rxBadge" class="pill"><span id="rxDot" class="dot"></span><span id="rxText">Stream idle</span></div>
      <div id="networkBadge" class="pill">Network: loading...</div>
      <div id="syncBadge" class="pill">Pending sync: 0</div>
    </div>
  </div>

  <div class="grid">
    <div class="card">
      <h2>Upload and process ECG</h2>
      <div class="row">
        <div class="col">
          <label>ECG file (.csv or .xml)</label>
          <input id="ecgFile" type="file" accept=".csv,.xml" />
        </div>
      </div>

      <div class="row">
        <div class="col">
          <label>Target sample rate (Hz)</label>
          <input id="target_sample_rate_hz" type="number" value="500" />
        </div>
        <div class="col">
          <label>Target length</label>
          <input id="target_len" type="number" value="1000" />
        </div>
        <div class="col">
          <label>Allow missing leads</label>
          <select id="allow_missing_leads">
            <option value="false">No</option>
            <option value="true">Yes</option>
          </select>
        </div>
        <div class="col">
          <label>Keep temp tensor path in response</label>
          <select id="keep_temp_tensor">
            <option value="true">Yes</option>
            <option value="false">No</option>
          </select>
        </div>
      </div>

      <div class="row">
        <div class="col" style="max-width:240px"><button onclick="predictOnly()">Upload + Predict</button></div>
        <div class="col" style="max-width:240px"><button onclick="evaluateWorkflow()">Upload + Evaluate Workflow</button></div>
      </div>
      <div class="card" style="margin-top:16px">
        <h3>Realtime stream simulation</h3>
        <div class="row">
          <div class="col"><label>Stream ID</label><input id="stream_id" value="ambulance_stream_001" /></div>
          <div class="col"><label>Chunk interval</label><select id="stream_interval_ms"><option value="500">500 ms</option><option value="800" selected>800 ms</option><option value="1000">1000 ms</option></select></div>
          <div class="col"><label>Network mode</label><select id="networkMode" onchange="setNetworkModeFromSelect()"><option value="online">Online Mode</option><option value="offline">Offline Mode</option></select></div>
        </div>
        <div class="row">
          <div class="col" style="max-width:240px"><button onclick="startStreamSimulation()">Start ambulance stream</button></div>
          <div class="col" style="max-width:240px"><button onclick="stopStreamSimulation()">Stop stream</button></div>
          <div class="col" style="max-width:240px"><button onclick="retrySyncNow()">Retry sync</button></div>
          <div class="col" style="max-width:240px"><button class="dangerBtn" onclick="runEmergencyDemo()">Run Emergency Case</button></div>
        </div>
        <div class="row">
          <div class="col" style="max-width:260px"><button onclick="pushToGovernment()">Send to Government System</button></div>
          <div class="col"><div class="small">In stream mode, ECG chunks are sent every 500ms–1s and prediction auto-triggers when buffer threshold is reached.</div></div>
        </div>
      </div>
      <div id="status" class="statusline">Waiting.</div>

      <div class="card" style="margin-top:16px">
        <h3>Workflow metadata</h3>
        <div class="row">
          <div class="col"><label>Case ID</label><input id="case_id" value="upload_demo_case_001" /></div>
          <div class="col"><label>Age</label><input id="age" type="number" value="58" /></div>
          <div class="col"><label>Gender</label><select id="gender"><option>Male</option><option>Female</option><option>Other</option></select></div>
        </div>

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

        <div class="row">
          <div class="col"><label>Symptom onset time</label><input id="symptom_onset_time" value="2026-04-15T09:05:00" /></div>
          <div class="col"><label>ECG time</label><input id="ecg_time" value="2026-04-15T09:28:00" /></div>
          <div class="col"><label>Incident time</label><input id="incident_time" value="2026-04-15T09:00:00" /></div>
        </div>

        <div class="row">
          <div class="col"><label>Chest pain description</label><textarea id="chest_pain_type">central chest pain radiating to left arm</textarea></div>
          <div class="col"><label>ECG findings text</label><textarea id="finding_in_ecg">Anterior wall ST elevation with q wave changes</textarea></div>
          <div class="col"><label>Other findings</label><textarea id="other_findings">Sinus tachycardia</textarea></div>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>Result</h2>
      <div id="summaryMain" class="summaryBox">
        <div class="headline">No result yet</div>
        <div class="subheadline">Upload a CSV or XML ECG file and run prediction or evaluation.</div>
      </div>

      <div class="card" style="margin-top:16px">
        <h3>ECG prediction</h3>
        <div id="predictionBox" class="summaryBox"><div class="small">No ECG prediction yet.</div></div>
      </div>

      <div class="card" style="margin-top:16px">
        <h3>Workflow outcome</h3>
        <div id="workflowBox" class="summaryBox"><div class="small">No workflow evaluation yet.</div></div>
      </div>

      <div class="card" style="margin-top:16px">
        <h3>Ingestion details</h3>
        <div id="ingestionBox" class="summaryBox"><div class="small">No ingestion metadata yet.</div></div>
      </div>
    </div>
  </div>
</div>

<script>
function esc(s){ return String(s ?? "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m])); }
function chip(label, kind="blue"){ return `<span class="chip ${kind}">${esc(label)}</span>`; }
function pct(v){ if(v===null || v===undefined || Number.isNaN(Number(v))) return "N/A"; return (Number(v)*100).toFixed(1) + "%"; }
function setStatus(text, klass=""){ const el=document.getElementById("status"); el.className="statusline " + klass; el.textContent=text; }
let streamTimer = null;
let streamTick = 0;

function currentFile(){
  const input = document.getElementById("ecgFile");
  if(!input.files || !input.files.length) return null;
  return input.files[0];
}

function buildBaseFormData(){
  const fd = new FormData();
  const file = currentFile();
  if(!file) throw new Error("Choose a CSV or XML ECG file first.");
  fd.append("file", file);
  fd.append("target_sample_rate_hz", document.getElementById("target_sample_rate_hz").value);
  fd.append("target_len", document.getElementById("target_len").value);
  fd.append("allow_missing_leads", document.getElementById("allow_missing_leads").value);
  fd.append("keep_temp_tensor", document.getElementById("keep_temp_tensor").value);
  return fd;
}

function renderPrediction(json){
  const probs = json.probabilities || {};
  const thrs = json.thresholds || {};
  const preds = json.predicted_positive_labels || {};
  const rows = Object.keys(probs).map(label => `
    <tr>
      <td>${esc(label)}</td>
      <td>${esc(pct(probs[label]))}</td>
      <td>${esc(String(thrs[label] ?? "N/A"))}</td>
      <td>${preds[label] ? "Positive" : "Negative"}</td>
    </tr>
  `).join("");

  const explain = json.explainability || {};
  const reasons = Array.isArray(explain.reasons) ? explain.reasons : [];
  const topSignals = Array.isArray(explain.top_signals) ? explain.top_signals : [];
  const confidenceNote = explain.confidence_note || "";
  const nextSteps = Array.isArray(explain.recommended_next_steps) ? explain.recommended_next_steps : [];
  const llmStatus = explain.llm_status || "unknown";
  const fallbackReason = explain.fallback_reason || "";
  const explainSource = explain.source || "unknown";
  document.getElementById("predictionBox").innerHTML = `
    <div class="headline">${esc(json.top_condition_readable || json.top_condition || "ECG result")}</div>
    <div class="subheadline">${esc(json.readable_summary || "")}</div>
    <div class="chips">
      ${chip("Severity: " + esc(json.severity_band || "unknown"), json.severity_band === "critical_emergency" ? "bad" : json.severity_band === "likely_normal_pattern" ? "ok" : "warn")}
      ${chip("Input shape: " + esc((json.input_shape || []).join(" x ")), "ghost")}
      ${chip("Model: " + esc(json.model_class || "N/A"), "blue")}
      ${topSignals.map(sig => chip("Top signal: " + esc(sig), "warn")).join("")}
    </div>
    <div style="margin-top:10px"><strong>AI Reasoning</strong></div>
    ${reasons.length ? `<ul>${reasons.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>` : `<div class="small">No reasoning returned.</div>`}
    ${confidenceNote ? `<div class="small" style="margin-top:6px">Confidence: ${esc(confidenceNote)}</div>` : ``}
    <div class="small" style="margin-top:6px">Explainability source: ${esc(explainSource)} (${esc(llmStatus)})${fallbackReason ? ` | Reason: ${esc(fallbackReason)}` : ``}</div>
    ${nextSteps.length ? `<div style="margin-top:8px"><strong>Suggested next steps</strong><ul>${nextSteps.map(x=>`<li>${esc(x)}</li>`).join("")}</ul></div>` : ``}
    <table style="margin-top:10px">
      <thead><tr><th>Label</th><th>Probability</th><th>Threshold</th><th>Prediction</th></tr></thead>
      <tbody>${rows || `<tr><td colspan="4">No label data</td></tr>`}</tbody>
    </table>
  `;
}

function renderWorkflow(json){
  const evalObj = json.latest_evaluation || {};
  document.getElementById("workflowBox").innerHTML = `
    <div class="headline">${esc(evalObj.headline || "No workflow headline")}</div>
    <div class="subheadline">Decision source: ${esc(json.decision_source || "N/A")}</div>
    <div class="chips">
      ${chip("Probable STEMI: " + (json.effective_probable_stemi ? "Yes" : "No"), json.effective_probable_stemi ? "warn" : "ok")}
      ${chip("Workflow probability: " + pct(json.effective_stemi_probability), "blue")}
      ${chip("Decision code: " + esc(evalObj.decision_code || "N/A"), "ghost")}
      ${chip("Symptom to ECG: " + esc(String(evalObj.symptom_to_ecg_minutes ?? "N/A")) + " min", "ghost")}
    </div>
  `;
}

function renderIngestion(json){
  const ing = json.ingestion || {};
  const rs = ing.record_summary || {};
  const pm = ing.preprocess_meta || {};
  document.getElementById("ingestionBox").innerHTML = `
    <div><strong>${esc(ing.file_path || "N/A")}</strong></div>
    <div class="chips">
      ${chip("Format: " + esc(ing.format || "N/A"), "blue")}
      ${chip("Sample rate: " + esc(String(rs.sample_rate_hz ?? "N/A")), "ghost")}
      ${chip("Lead count: " + esc(String(rs.lead_count ?? "N/A")), "ghost")}
      ${chip("Tensor: " + esc((pm.tensor_shape || []).join(" x ")), "ghost")}
    </div>
    <div class="small" style="margin-top:8px">Temp tensor: ${esc(ing.temp_tensor_npy || "Not kept")}</div>
  `;
}

async function predictOnly(){
  try{
    setStatus("Uploading ECG and running prediction...", "warnText");
    const fd = buildBaseFormData();
    const file = currentFile();
    const url = file.name.toLowerCase().endsWith(".xml") ? "/ecg/upload-and-predict-xml" : "/ecg/upload-and-predict-csv";
    const resp = await fetch(url, { method: "POST", body: fd });
    const json = await resp.json();
    if(!resp.ok){
      document.getElementById("summaryMain").innerHTML = `<div class="headline">Prediction failed</div><div class="subheadline">${esc(json.detail || "Unknown error")}</div>`;
      setStatus("Prediction failed.", "badText");
      return;
    }
    document.getElementById("summaryMain").innerHTML = `<div class="headline">Prediction complete</div><div class="subheadline">${esc(file.name)}</div>`;
    renderPrediction(json);
    document.getElementById("workflowBox").innerHTML = `<div class="small">Prediction-only mode. No workflow evaluation was run.</div>`;
    renderIngestion(json);
    setStatus("Prediction complete.", "good");
  }catch(e){
    document.getElementById("summaryMain").innerHTML = `<div class="headline">Prediction failed</div><div class="subheadline">${esc(String(e))}</div>`;
    setStatus("Prediction failed.", "badText");
  }
}

async function evaluateWorkflow(){
  try{
    setStatus("Uploading ECG and running full workflow...", "warnText");
    const fd = buildBaseFormData();
    const file = currentFile();
    fd.append("case_id", document.getElementById("case_id").value);
    fd.append("fuse_ecg_with_workflow", "true");
    fd.append("symptom_onset_time", document.getElementById("symptom_onset_time").value);
    fd.append("ecg_time", document.getElementById("ecg_time").value);
    fd.append("incident_time", document.getElementById("incident_time").value);
    fd.append("pulse_bpm", document.getElementById("pulse_bpm").value);
    fd.append("systolic_bp", document.getElementById("systolic_bp").value);
    fd.append("diastolic_bp", document.getElementById("diastolic_bp").value);
    fd.append("spo2", document.getElementById("spo2").value);
    fd.append("age", document.getElementById("age").value);
    fd.append("gender", document.getElementById("gender").value);
    fd.append("chest_pain", document.getElementById("chest_pain").value);
    fd.append("chest_pain_type", document.getElementById("chest_pain_type").value);
    fd.append("dyspnea_class", document.getElementById("dyspnea_class").value);
    fd.append("syncope", document.getElementById("syncope").value);
    fd.append("finding_in_ecg", document.getElementById("finding_in_ecg").value);
    fd.append("other_findings", document.getElementById("other_findings").value);
    fd.append("primary_pci_available_within_target", document.getElementById("primary_pci_available_within_target").value);

    const url = file.name.toLowerCase().endsWith(".xml") ? "/ecg/upload-and-evaluate-xml" : "/ecg/upload-and-evaluate-csv";
    const resp = await fetch(url, { method: "POST", body: fd });
    const json = await resp.json();
    if(!resp.ok){
      document.getElementById("summaryMain").innerHTML = `<div class="headline">Workflow evaluation failed</div><div class="subheadline">${esc(json.detail || "Unknown error")}</div>`;
      setStatus("Workflow evaluation failed.", "badText");
      return;
    }
    document.getElementById("summaryMain").innerHTML = `<div class="headline">${esc((json.latest_evaluation || {}).headline || "Workflow complete")}</div><div class="subheadline">Case: ${esc((json.case || {}).case_id || "")}</div>`;
    if(json.ecg_multilabel_prediction) renderPrediction(json.ecg_multilabel_prediction);
    renderWorkflow(json);
    renderIngestion(json);
    setStatus("Workflow evaluation complete. Refresh Hospital Preparedness page to see the case.", "good");
  }catch(e){
    document.getElementById("summaryMain").innerHTML = `<div class="headline">Workflow evaluation failed</div><div class="subheadline">${esc(String(e))}</div>`;
    setStatus("Workflow evaluation failed.", "badText");
  }
}

function setReceivingState(active, critical=false){
  const dot = document.getElementById("rxDot");
  const txt = document.getElementById("rxText");
  dot.className = "dot";
  if(critical){
    dot.classList.add("red");
    txt.textContent = "Critical alert active";
    return;
  }
  if(active){
    dot.classList.add("live");
    txt.textContent = "Receiving ECG from ambulance...";
  }else{
    txt.textContent = "Stream idle";
  }
}
function buildStreamChunk(){
  streamTick += 1;
  const out = [];
  for(let i=0;i<250;i++){
    const x = (streamTick * 250 + i) / 40;
    const signal = Math.sin(x * 1.35) * (1.0 + Math.min(streamTick * 0.01, 0.5));
    const noise = (Math.random() - 0.5) * 0.18;
    out.push(signal + noise);
  }
  return out;
}
async function sendOneStreamChunk(){
  const caseId = document.getElementById("case_id").value.trim() || ("stream_case_" + Date.now());
  const streamId = document.getElementById("stream_id").value.trim() || "ambulance_stream_001";
  const intervalMs = Number(document.getElementById("stream_interval_ms").value || "800");
  const payload = {
    stream_id: streamId,
    case_id: caseId,
    samples: buildStreamChunk(),
    chunk_ms: intervalMs,
    trigger_window: 900,
    lead_name: "II"
  };
  const resp = await fetch("/ecg/stream-chunk", {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify(payload)
  });
  const json = await resp.json();
  if(!resp.ok){
    setStatus("Stream chunk failed: " + (json.detail || "unknown"), "badText");
    return;
  }
  setReceivingState(true, false);
  setStatus(json.message || "Receiving ECG from ambulance...", "warnText");
  if(json.latest_prediction){
    renderPrediction(json.latest_prediction);
  }
  const probs = (json.latest_prediction && json.latest_prediction.probabilities) || {};
  const critical = Number(probs.mi || 0) >= 0.75 || Number(probs.critical_rhythm_proxy || 0) >= 0.6;
  if(critical){
    setReceivingState(true, true);
    document.getElementById("summaryMain").innerHTML = `<div class="headline">Critical stream alert</div><div class="subheadline">AI thresholds crossed for case ${esc(caseId)}.</div>`;
    setStatus("Critical threshold crossed. Alert sent to dashboard.", "criticalText");
  }
}
function startStreamSimulation(){
  if(streamTimer){ return; }
  setReceivingState(true, false);
  sendOneStreamChunk();
  const intervalMs = Number(document.getElementById("stream_interval_ms").value || "800");
  streamTimer = setInterval(sendOneStreamChunk, intervalMs);
}
function stopStreamSimulation(){
  if(streamTimer){ clearInterval(streamTimer); streamTimer = null; }
  setReceivingState(false, false);
}
async function refreshNetworkMode(){
  const resp = await fetch("/system/network-mode");
  const json = await resp.json();
  const online = !!json.network_online;
  document.getElementById("networkMode").value = online ? "online" : "offline";
  document.getElementById("networkBadge").textContent = online ? "Network: online" : "Low network detected";
  document.getElementById("syncBadge").textContent = "Pending sync: " + String(json.offline_queue_size || 0);
}
async function setNetworkModeFromSelect(){
  const online = document.getElementById("networkMode").value === "online";
  await fetch("/system/network-mode", {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({online})
  });
  await refreshNetworkMode();
}
async function retrySyncNow(){
  await fetch("/system/retry-sync", {method:"POST"});
  await refreshNetworkMode();
}
async function runEmergencyDemo(){
  const resp = await fetch("/demo/run-emergency-case", {method:"POST"});
  const json = await resp.json();
  if(!resp.ok){
    setStatus("Emergency demo failed.", "badText");
    return;
  }
  if(json.case_id){ document.getElementById("case_id").value = json.case_id; }
  if(json.stream_id){ document.getElementById("stream_id").value = json.stream_id; }
  setReceivingState(true, true);
  setStatus("Emergency case created and streamed.", "criticalText");
  document.getElementById("summaryMain").innerHTML = `<div class="headline">Emergency case active</div><div class="subheadline">Case ${esc(json.case_id || "")} was auto-created and highlighted.</div>`;
}
async function pushToGovernment(){
  const caseId = document.getElementById("case_id").value.trim();
  if(!caseId){
    setStatus("Case ID required for external push.", "badText");
    return;
  }
  const resp = await fetch("/external/ehospital/push-case", {
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body: JSON.stringify({case_id: caseId})
  });
  const json = await resp.json();
  if(!resp.ok){
    setStatus("External push failed: " + (json.detail || "unknown"), "badText");
    return;
  }
  setStatus(json.message || "Case successfully pushed.", json.status === "pending_sync" ? "warnText" : "good");
  await refreshNetworkMode();
}
refreshNetworkMode();
</script>
</body>
</html>
"""


@app.get("/ui/upload", response_class=HTMLResponse)
def ui_upload() -> str:
    return UPLOAD_HTML


@app.post("/ecg/upload-and-predict-csv")
async def upload_and_predict_csv(
    file: UploadFile = File(...),
    target_sample_rate_hz: float = Form(500.0),
    target_len: int = Form(1000),
    allow_missing_leads: bool = Form(False),
    keep_temp_tensor: bool = Form(True),
) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix != ".csv":
        raise HTTPException(status_code=400, detail="Upload a .csv ECG file for this endpoint.")
    temp_path = _save_upload_to_temp(file)
    req = ECGFilePredictRequest(
        file_path=str(temp_path),
        target_sample_rate_hz=target_sample_rate_hz,
        target_len=target_len,
        allow_missing_leads=allow_missing_leads,
        keep_temp_tensor=keep_temp_tensor,
    )
    return _predict_from_file(req)


@app.post("/ecg/upload-and-predict-xml")
async def upload_and_predict_xml(
    file: UploadFile = File(...),
    target_sample_rate_hz: float = Form(500.0),
    target_len: int = Form(1000),
    allow_missing_leads: bool = Form(False),
    keep_temp_tensor: bool = Form(True),
) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix != ".xml":
        raise HTTPException(status_code=400, detail="Upload a .xml ECG file for this endpoint.")
    temp_path = _save_upload_to_temp(file)
    req = ECGFilePredictRequest(
        file_path=str(temp_path),
        target_sample_rate_hz=target_sample_rate_hz,
        target_len=target_len,
        allow_missing_leads=allow_missing_leads,
        keep_temp_tensor=keep_temp_tensor,
    )
    return _predict_from_file(req)


@app.post("/ecg/upload-and-evaluate-csv")
async def upload_and_evaluate_csv(
    file: UploadFile = File(...),
    case_id: str = Form(...),
    target_sample_rate_hz: float = Form(500.0),
    target_len: int = Form(1000),
    allow_missing_leads: bool = Form(False),
    keep_temp_tensor: bool = Form(True),
    fuse_ecg_with_workflow: bool = Form(True),
    symptom_onset_time: str | None = Form(None),
    ecg_time: str | None = Form(None),
    incident_time: str | None = Form(None),
    pulse_bpm: int | None = Form(None),
    systolic_bp: int | None = Form(None),
    diastolic_bp: int | None = Form(None),
    spo2: int | None = Form(None),
    age: int | None = Form(None),
    gender: str | None = Form(None),
    chest_pain: str | None = Form(None),
    chest_pain_type: str | None = Form(None),
    dyspnea_class: str | None = Form(None),
    syncope: str | None = Form(None),
    finding_in_ecg: str | None = Form(None),
    other_findings: str | None = Form(None),
    primary_pci_available_within_target: bool = Form(False),
) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix != ".csv":
        raise HTTPException(status_code=400, detail="Upload a .csv ECG file for this endpoint.")
    temp_path = _save_upload_to_temp(file)
    req = ECGFileEvaluateRequest(
        case_id=case_id,
        file_path=str(temp_path),
        target_sample_rate_hz=target_sample_rate_hz,
        target_len=target_len,
        allow_missing_leads=allow_missing_leads,
        keep_temp_tensor=keep_temp_tensor,
        fuse_ecg_with_workflow=fuse_ecg_with_workflow,
        symptom_onset_time=symptom_onset_time,
        ecg_time=ecg_time,
        incident_time=incident_time,
        pulse_bpm=pulse_bpm,
        systolic_bp=systolic_bp,
        diastolic_bp=diastolic_bp,
        spo2=spo2,
        age=age,
        gender=gender,
        chest_pain=chest_pain,
        chest_pain_type=chest_pain_type,
        dyspnea_class=dyspnea_class,
        syncope=syncope,
        finding_in_ecg=finding_in_ecg,
        other_findings=other_findings,
        primary_pci_available_within_target=primary_pci_available_within_target,
    )
    return _evaluate_from_file(req)


@app.post("/ecg/upload-and-evaluate-xml")
async def upload_and_evaluate_xml(
    file: UploadFile = File(...),
    case_id: str = Form(...),
    target_sample_rate_hz: float = Form(500.0),
    target_len: int = Form(1000),
    allow_missing_leads: bool = Form(False),
    keep_temp_tensor: bool = Form(True),
    fuse_ecg_with_workflow: bool = Form(True),
    symptom_onset_time: str | None = Form(None),
    ecg_time: str | None = Form(None),
    incident_time: str | None = Form(None),
    pulse_bpm: int | None = Form(None),
    systolic_bp: int | None = Form(None),
    diastolic_bp: int | None = Form(None),
    spo2: int | None = Form(None),
    age: int | None = Form(None),
    gender: str | None = Form(None),
    chest_pain: str | None = Form(None),
    chest_pain_type: str | None = Form(None),
    dyspnea_class: str | None = Form(None),
    syncope: str | None = Form(None),
    finding_in_ecg: str | None = Form(None),
    other_findings: str | None = Form(None),
    primary_pci_available_within_target: bool = Form(False),
) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix != ".xml":
        raise HTTPException(status_code=400, detail="Upload a .xml ECG file for this endpoint.")
    temp_path = _save_upload_to_temp(file)
    req = ECGFileEvaluateRequest(
        case_id=case_id,
        file_path=str(temp_path),
        target_sample_rate_hz=target_sample_rate_hz,
        target_len=target_len,
        allow_missing_leads=allow_missing_leads,
        keep_temp_tensor=keep_temp_tensor,
        fuse_ecg_with_workflow=fuse_ecg_with_workflow,
        symptom_onset_time=symptom_onset_time,
        ecg_time=ecg_time,
        incident_time=incident_time,
        pulse_bpm=pulse_bpm,
        systolic_bp=systolic_bp,
        diastolic_bp=diastolic_bp,
        spo2=spo2,
        age=age,
        gender=gender,
        chest_pain=chest_pain,
        chest_pain_type=chest_pain_type,
        dyspnea_class=dyspnea_class,
        syncope=syncope,
        finding_in_ecg=finding_in_ecg,
        other_findings=other_findings,
        primary_pci_available_within_target=primary_pci_available_within_target,
    )
    return _evaluate_from_file(req)

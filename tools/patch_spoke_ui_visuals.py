from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# 1) Add Plotly CDN before </head>
if "plotly-2.35.2.min.js" not in text:
    text = text.replace(
        "</head>",
        '  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>\n</head>',
        1
    )

# 2) Add compact visual CSS before </style>
css = r"""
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
      font-size:18px;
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
"""
if ".summary-cards" not in text:
    text = text.replace("</style>", css + "\n  </style>", 1)

# 3) Replace ECG sample index input with a clearer selector
old_index = '<div class="col"><label>ECG sample index</label><input id="ecg_index" type="number" value="0" /></div>'
new_index = '''<div class="col">
  <label>Demo ECG Case</label>
  <select id="ecg_index">
    <option value="0">Demo Case 1 - High-risk sample</option>
    <option value="1">Demo Case 2 - Compare sample</option>
    <option value="2">Demo Case 3 - Compare sample</option>
  </select>
</div>'''
text = text.replace(old_index, new_index)

# 4) Remove existing helper if patch was run before
text = re.sub(
    r"\nfunction renderCnnProbabilityChart\(probs, thresholds, preds\)\{.*?\n\}\nfunction renderECGSummary",
    "\nfunction renderECGSummary",
    text,
    flags=re.S
)

# 5) Replace renderECGSummary block with visual-first version
new_block = r'''
function renderCnnProbabilityChart(probs, thresholds, preds){
  const chartEl = document.getElementById("cnnProbabilityChart");
  if(!chartEl) return;

  const labels = Object.keys(probs || {});
  if(!labels.length){
    chartEl.innerHTML = `<div class="small">No ECG probability values available.</div>`;
    return;
  }

  const values = labels.map(k => Number(probs[k] || 0));
  const readableLabels = labels.map(k => titleize(k));
  const textVals = values.map(v => (v * 100).toFixed(1) + "%");

  if(typeof Plotly === "undefined"){
    chartEl.innerHTML = labels.map((k, i) => {
      const pctVal = Math.max(0, Math.min(100, values[i] * 100));
      return `<div style="margin:8px 0">
        <div class="small">${escapeHtml(titleize(k))}: ${escapeHtml(textVals[i])}</div>
        <div style="height:10px;border-radius:999px;background:#222;overflow:hidden">
          <div style="width:${pctVal}%;height:10px;background:#ffd36b"></div>
        </div>
      </div>`;
    }).join("");
    return;
  }

  Plotly.newPlot("cnnProbabilityChart", [{
    type: "bar",
    x: readableLabels,
    y: values,
    text: textVals,
    textposition: "auto"
  }], {
    margin: { t: 12, r: 16, b: 80, l: 42 },
    yaxis: { range: [0, 1], title: "Probability" },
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
'''

text = re.sub(
    r"function renderECGSummary\(resp\)\{.*?\n\}\nfunction renderWorkflowReasoning",
    new_block + "\nfunction renderWorkflowReasoning",
    text,
    flags=re.S
)

p.write_text(text, encoding="utf-8")
print("UI patched with visual ECG summary and probability chart.")

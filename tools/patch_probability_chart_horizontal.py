from pathlib import Path

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

start = text.find("function renderCnnProbabilityChart(probs, thresholds, preds){")
end = text.find("\nfunction renderECGSummary(resp){", start)

if start == -1 or end == -1:
    raise RuntimeError("Could not find renderCnnProbabilityChart block.")

new_func = r'''function renderCnnProbabilityChart(probs, thresholds, preds){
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

'''

text = text[:start] + new_func + text[end:]
p.write_text(text, encoding="utf-8")

print("Updated CNN probability chart to horizontal layout.")

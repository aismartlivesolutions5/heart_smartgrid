from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# 1. Add Recent Patient Cases block before Queue Visualization
recent_block = r'''
<div class="card glass">
  <div class="section-head">
    <h2>Recent Patient Cases</h2>
    <div class="small">Latest saved cases across all workflow stages</div>
  </div>
  <div id="recentPatientCases" class="queue-clean">
    <div class="small">Loading recent patient cases...</div>
  </div>
</div>
'''

if 'id="recentPatientCases"' not in text:
    text = text.replace('<div class="card glass">\n    <h2>Queue Visualization</h2>', recent_block + '\n  <div class="card glass">\n    <h2>Queue Visualization</h2>', 1)

# 2. Add latest cases loader
latest_js = r'''
async function loadRecentPatientCases(){
  const el = document.getElementById("recentPatientCases");
  if(!el) return;

  try{
    const payload = await fetchJson("/cases/latest?limit=12");
    const items = payload.items || [];

    if(!items.length){
      el.innerHTML = '<div class="small">No recent patient cases found.</div>';
      return;
    }

    el.innerHTML = items.map(item => {
      if(typeof renderPatientDisplayCard === "function"){
        return renderPatientDisplayCard(item, "");
      }

      const p = item.payload || {};
      const name = p.patient_name || item.patient_name || "Unnamed Patient";
      const age = p.age || item.age || "N/A";
      const gender = p.gender || item.gender || "N/A";
      const pulse = p.pulse_bpm || item.pulse_bpm || "N/A";
      const spo2 = p.spo2 || item.spo2 || "N/A";

      return `
        <div class="patient-card">
          <div class="case-line">
            <div>
              <div class="patient-name">${esc(name)}</div>
              <div class="case-id-line">Case ID: ${esc(item.case_id)}</div>
              <div class="case-time">Updated: ${esc(item.updated_at || "N/A")}</div>
            </div>
            <div class="chips">${chip("Status: " + titleize(item.status || "N/A"), "blue")}</div>
          </div>
          <div class="patient-grid">
            <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${esc(age)} / ${esc(gender)}</div></div>
            <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
            <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
            <div class="patient-field"><div class="k">Status</div><div class="v">${esc(titleize(item.status || "N/A"))}</div></div>
          </div>
        </div>
      `;
    }).join("");
  }catch(e){
    console.error("Recent patient cases load failed:", e);
    el.innerHTML = '<div class="small">Could not load recent patient cases.</div>';
  }
}
'''

if "async function loadRecentPatientCases" not in text:
    text = text.replace("async function loadAll(){", latest_js + "\nasync function loadAll(){", 1)

# 3. Call it inside loadAll()
if "loadRecentPatientCases();" not in text:
    text = text.replace(
        "async function loadAll(){",
        "async function loadAll(){\n  await loadRecentPatientCases();",
        1
    )

p.write_text(text, encoding="utf-8")
print("Patched dashboard to show Recent Patient Cases.")

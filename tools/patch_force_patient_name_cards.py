from pathlib import Path

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

override_js = r'''
<script>
(function(){
  function safeEsc(s){
    if(typeof esc === "function") return esc(s);
    return String(s ?? "").replace(/[&<>"']/g, m => ({
      "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"
    }[m]));
  }

  function safeTitle(s){
    if(typeof titleize === "function") return titleize(s);
    return String(s || "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
  }

  function safeChip(label, kind){
    if(typeof chip === "function") return chip(label, kind);
    return `<span class="chip ${kind || "blue"}">${safeEsc(label)}</span>`;
  }

  function payloadOf(item){
    return item?.payload || item?.case_payload || item?.case?.payload || {};
  }

  function val(item, keys, fallback="N/A"){
    const payload = payloadOf(item);
    for(const key of keys){
      if(item && item[key] !== undefined && item[key] !== null && String(item[key]).trim() !== ""){
        return item[key];
      }
      if(payload && payload[key] !== undefined && payload[key] !== null && String(payload[key]).trim() !== ""){
        return payload[key];
      }
      if(item?.case && item.case[key] !== undefined && item.case[key] !== null && String(item.case[key]).trim() !== ""){
        return item.case[key];
      }
      if(item?.latest_evaluation && item.latest_evaluation[key] !== undefined && item.latest_evaluation[key] !== null && String(item.latest_evaluation[key]).trim() !== ""){
        return item.latest_evaluation[key];
      }
    }
    return fallback;
  }

  function fmtTime(v){
    if(!v || v === "N/A") return "N/A";
    try{
      const d = new Date(v);
      if(!isNaN(d.getTime())) return d.toLocaleString();
    }catch(e){}
    return String(v);
  }

  window.renderPatientDisplayCardV2 = function(item, extraClass=""){
    const caseId = val(item, ["case_id"], "N/A");
    const patientName = val(item, ["patient_name"], "");
    const age = val(item, ["age"], "N/A");
    const gender = val(item, ["gender"], "N/A");
    const pulse = val(item, ["pulse_bpm"], "N/A");
    const spo2 = val(item, ["spo2"], "N/A");
    const sbp = val(item, ["systolic_bp"], "N/A");
    const dbp = val(item, ["diastolic_bp"], "N/A");
    const chestPain = val(item, ["chest_pain"], "N/A");
    const status = val(item, ["status"], "N/A");
    const stage = val(item, ["journey_stage", "stage"], status);
    const decision = val(item, ["latest_decision_code", "decision_code"], "N/A");
    const updated = val(item, ["updated_at"], "N/A");
    const ecgTime = val(item, ["ecg_time"], "N/A");
    const onset = val(item, ["symptom_onset_time"], "N/A");

    const title = patientName && patientName !== "N/A" ? patientName : "Unnamed Patient";

    return `
      <div class="patient-card ${extraClass}" style="margin-bottom:12px;">
        <div class="case-line">
          <div>
            <div class="patient-name">${safeEsc(title)}</div>
            <div class="case-id-line">Case ID: ${safeEsc(caseId)}</div>
            <div class="case-time">Updated: ${safeEsc(fmtTime(updated))}</div>
          </div>
          <div class="chips">
            ${safeChip("Status: " + safeTitle(status), "blue")}
            ${safeChip("Stage: " + safeTitle(stage), "warn")}
          </div>
        </div>

        <div class="patient-grid">
          <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${safeEsc(age)} / ${safeEsc(gender)}</div></div>
          <div class="patient-field"><div class="k">Pulse</div><div class="v">${safeEsc(pulse)} bpm</div></div>
          <div class="patient-field"><div class="k">BP</div><div class="v">${safeEsc(sbp)}/${safeEsc(dbp)}</div></div>
          <div class="patient-field"><div class="k">SpO2</div><div class="v">${safeEsc(spo2)}%</div></div>
          <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${safeEsc(chestPain)}</div></div>
          <div class="patient-field"><div class="k">ECG Time</div><div class="v">${safeEsc(fmtTime(ecgTime))}</div></div>
          <div class="patient-field"><div class="k">Symptom Onset</div><div class="v">${safeEsc(fmtTime(onset))}</div></div>
          <div class="patient-field"><div class="k">Decision</div><div class="v">${safeEsc(safeTitle(decision))}</div></div>
        </div>
      </div>
    `;
  };

  // Override dashboard queue renderer.
  window.renderQueue = function(containerId, payload){
    const el = document.getElementById(containerId);
    if(!el) return;

    const items = Array.isArray(payload)
      ? payload
      : (payload?.items || payload?.cases || payload?.data || []);

    if(!items.length){
      el.innerHTML = `<div class="small">No cases in this queue.</div>`;
      return;
    }

    el.innerHTML = items.map(item => {
      const cid = val(item, ["case_id"], "");
      return window.renderPatientDisplayCardV2(item, "")
        + `<a class="openLink" href="/ui/spoke?case_id=${encodeURIComponent(cid)}">Open case</a>`;
    }).join("");
  };

  // Override hospital/hub list renderer.
  window.renderPending = function(items){
    const out =
      document.getElementById("pendingOut") ||
      document.getElementById("caseList") ||
      document.getElementById("patientCaseList") ||
      document.querySelector("[data-case-list]");

    if(!out) return;

    const qEl = document.getElementById("pendingFilter");
    const q = qEl ? (qEl.value || "").toLowerCase().trim() : "";

    const filtered = q ? (items || []).filter(item => {
      const payload = payloadOf(item);
      return String(val(item, ["case_id"], "")).toLowerCase().includes(q)
        || String(payload.patient_name || item.patient_name || "").toLowerCase().includes(q)
        || String(payload.gender || item.gender || "").toLowerCase().includes(q);
    }) : (items || []);

    if(!filtered.length){
      out.innerHTML = `<div class="small">No matching patient cases.</div>`;
      return;
    }

    out.innerHTML = filtered.map(item => {
      const cid = val(item, ["case_id"], "");
      return window.renderPatientDisplayCardV2(item, "critical")
        + `<button class="small-btn" onclick="useCase('${safeEsc(cid)}')">Select case</button>`;
    }).join("");
  };

  // For hospital page, force latest case list from /cases/latest so completed patients like Raju are visible.
  async function loadHospitalLatestPatients(){
    if(window.location.pathname !== "/ui/hospital") return;

    const out =
      document.getElementById("pendingOut") ||
      document.getElementById("caseList") ||
      document.getElementById("patientCaseList") ||
      document.querySelector("[data-case-list]");

    if(!out) return;

    try{
      const res = await fetch("/cases/latest?limit=20");
      const data = await res.json();
      const items = data.items || [];

      if(!items.length){
        out.innerHTML = `<div class="small">No recent patient cases found.</div>`;
        return;
      }

      out.innerHTML = items.map(item => {
        const cid = val(item, ["case_id"], "");
        return window.renderPatientDisplayCardV2(item, "")
          + `<button class="small-btn" onclick="useCase('${safeEsc(cid)}')">Select case</button>`;
      }).join("");
    }catch(e){
      console.error("Could not load latest patient cases:", e);
    }
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", function(){
      setTimeout(loadHospitalLatestPatients, 700);
    });
  }else{
    setTimeout(loadHospitalLatestPatients, 700);
  }
})();
</script>
'''

if "renderPatientDisplayCardV2" not in text:
    if "</body>" in text:
        text = text.replace("</body>", override_js + "\n</body>", 1)
    else:
        text += "\n" + override_js
    p.write_text(text, encoding="utf-8")
    print("Injected patient-name-first card renderer override.")
else:
    print("Patient-name-first override already exists.")

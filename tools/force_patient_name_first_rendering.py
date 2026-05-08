from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# ------------------------------------------------------------
# Add/replace strong patient-card helper near the end of file.
# This overrides dashboard/hospital rendering AFTER old functions load.
# ------------------------------------------------------------
strong_patch = r'''
<script>
(function(){
  function htmlEsc(s){
    return String(s ?? "").replace(/[&<>"']/g, function(m){
      return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m];
    });
  }

  function humanize(s){
    if(typeof titleize === "function") return titleize(s);
    return String(s || "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
  }

  function makeChip(label, kind){
    if(typeof chip === "function") return chip(label, kind || "blue");
    return '<span class="chip ' + (kind || "blue") + '">' + htmlEsc(label) + '</span>';
  }

  function payloadOf(item){
    return item?.payload || item?.case_payload || item?.case?.payload || {};
  }

  function valueOf(item, keys, fallback){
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
    return fallback ?? "N/A";
  }

  function formatTime(v){
    if(!v || v === "N/A") return "N/A";
    try{
      const d = new Date(v);
      if(!isNaN(d.getTime())) return d.toLocaleString();
    }catch(e){}
    return String(v);
  }

  window.renderPatientCardNameFirst = function(item, extraClass){
    const caseId = valueOf(item, ["case_id"], "N/A");
    const patientName = valueOf(item, ["patient_name"], "");
    const title = patientName && patientName !== "N/A" ? patientName : "Unnamed Patient";

    const age = valueOf(item, ["age"], "N/A");
    const gender = valueOf(item, ["gender"], "N/A");
    const pulse = valueOf(item, ["pulse_bpm"], "N/A");
    const spo2 = valueOf(item, ["spo2"], "N/A");
    const sbp = valueOf(item, ["systolic_bp"], "N/A");
    const dbp = valueOf(item, ["diastolic_bp"], "N/A");
    const chestPain = valueOf(item, ["chest_pain"], "N/A");
    const status = valueOf(item, ["status"], "N/A");
    const stage = valueOf(item, ["journey_stage", "stage"], status);
    const decision = valueOf(item, ["latest_decision_code", "decision_code"], "N/A");
    const updatedAt = valueOf(item, ["updated_at"], "N/A");
    const ecgTime = valueOf(item, ["ecg_time"], "N/A");
    const onset = valueOf(item, ["symptom_onset_time"], "N/A");

    return `
      <div class="patient-card ${extraClass || ""}">
        <div class="case-line">
          <div>
            <div class="patient-name">${htmlEsc(title)}</div>
            <div class="case-id-line">Case ID: ${htmlEsc(caseId)}</div>
            <div class="case-time">Updated: ${htmlEsc(formatTime(updatedAt))}</div>
          </div>
          <div class="chips">
            ${makeChip("Status: " + humanize(status), "blue")}
            ${makeChip("Stage: " + humanize(stage), "warn")}
          </div>
        </div>

        <div class="patient-grid">
          <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${htmlEsc(age)} / ${htmlEsc(gender)}</div></div>
          <div class="patient-field"><div class="k">Pulse</div><div class="v">${htmlEsc(pulse)} bpm</div></div>
          <div class="patient-field"><div class="k">BP</div><div class="v">${htmlEsc(sbp)}/${htmlEsc(dbp)}</div></div>
          <div class="patient-field"><div class="k">SpO2</div><div class="v">${htmlEsc(spo2)}%</div></div>
          <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${htmlEsc(chestPain)}</div></div>
          <div class="patient-field"><div class="k">ECG Time</div><div class="v">${htmlEsc(formatTime(ecgTime))}</div></div>
          <div class="patient-field"><div class="k">Symptom Onset</div><div class="v">${htmlEsc(formatTime(onset))}</div></div>
          <div class="patient-field"><div class="k">Decision</div><div class="v">${htmlEsc(humanize(decision))}</div></div>
        </div>
      </div>
    `;
  };

  // Dashboard queue override.
  window.renderQueue = function(containerId, payload){
    const el = document.getElementById(containerId);
    if(!el) return;

    const items = Array.isArray(payload)
      ? payload
      : (payload?.items || payload?.cases || payload?.data || []);

    if(!items.length){
      el.innerHTML = '<div class="small">No cases in this queue.</div>';
      return;
    }

    el.innerHTML = items.map(function(item){
      const cid = valueOf(item, ["case_id"], "");
      return window.renderPatientCardNameFirst(item, "")
        + '<a class="openLink" href="/ui/spoke?case_id=' + encodeURIComponent(cid) + '">Open case</a>';
    }).join("");
  };

  // Hospital / hub patient list override.
  window.renderPending = function(items){
    const out =
      document.getElementById("pendingOut") ||
      document.getElementById("caseList") ||
      document.getElementById("patientCaseList") ||
      document.getElementById("caseListOut") ||
      document.querySelector("[data-case-list]");

    if(!out) return;

    const list = Array.isArray(items) ? items : [];
    if(!list.length){
      out.innerHTML = '<div class="small">No patient cases found.</div>';
      return;
    }

    out.innerHTML = list.map(function(item){
      const cid = valueOf(item, ["case_id"], "");
      return window.renderPatientCardNameFirst(item, "critical")
        + '<button class="small-btn" onclick="useCase(\\'' + htmlEsc(cid) + '\\')">Select case</button>';
    }).join("");
  };

  async function forceLatestPatientList(){
    const path = window.location.pathname;
    if(path !== "/ui/hospital" && path !== "/ui/dashboard") return;

    try{
      const res = await fetch("/cases/latest?limit=20");
      const data = await res.json();
      const items = data.items || [];

      // For hospital page: replace Patient / case list with latest patient list.
      if(path === "/ui/hospital"){
        const containers = Array.from(document.querySelectorAll(".card, .glass"));
        let target = null;

        for(const c of containers){
          const txt = (c.innerText || "").toLowerCase();
          if(txt.includes("patient / case list") || txt.includes("patient/case list")){
            target = c;
            break;
          }
        }

        if(target){
          const possibleScrollBox = target.querySelector(".queue-clean") || target.querySelector("div[id]") || target;
          possibleScrollBox.innerHTML = items.length
            ? items.map(item => window.renderPatientCardNameFirst(item, "")).join("")
            : '<div class="small">No recent patient cases found.</div>';
        }
      }

      // For dashboard: if Recent Patient Cases exists, fill it.
      const recent = document.getElementById("recentPatientCases");
      if(recent){
        recent.innerHTML = items.length
          ? items.map(item => window.renderPatientCardNameFirst(item, "")).join("")
          : '<div class="small">No recent patient cases found.</div>';
      }
    }catch(e){
      console.error("forceLatestPatientList failed:", e);
    }
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", function(){
      setTimeout(forceLatestPatientList, 1200);
    });
  }else{
    setTimeout(forceLatestPatientList, 1200);
  }
})();
</script>
'''

# Remove older injected versions if they exist, to avoid duplicate civil war.
text = re.sub(
    r"<script>\s*\(function\(\)\{\s*function safeEsc\(s\).*?renderPatientDisplayCardV2.*?</script>",
    "",
    text,
    flags=re.S
)

text = re.sub(
    r"<script>\s*\(function\(\)\{\s*function htmlEsc\(s\).*?renderPatientCardNameFirst.*?</script>",
    "",
    text,
    flags=re.S
)

if "</body>" in text:
    text = text.replace("</body>", strong_patch + "\n</body>", 1)
else:
    text += "\n" + strong_patch

p.write_text(text, encoding="utf-8")
print("Forced patient-name-first dashboard/hospital rendering.")

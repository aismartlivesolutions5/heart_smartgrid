from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# Remove previous injected versions to avoid duplicate script fights.
text = re.sub(
    r"<script>\s*/\*\s*PATIENT_NAME_FORCE_PATCH_START\s*\*/.*?/\*\s*PATIENT_NAME_FORCE_PATCH_END\s*\*/\s*</script>",
    "",
    text,
    flags=re.S
)

patch = r'''
<script>
/* PATIENT_NAME_FORCE_PATCH_START */
(function(){
  function esc2(s){
    return String(s ?? "").replace(/[&<>"']/g, function(m){
      return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m];
    });
  }

  function title2(s){
    if(typeof titleize === "function") return titleize(s);
    return String(s || "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
  }

  function chip2(label, kind){
    if(typeof chip === "function") return chip(label, kind || "blue");
    return '<span class="chip ' + (kind || "blue") + '">' + esc2(label) + '</span>';
  }

  function payloadOf(item){
    return item?.payload || item?.case_payload || item?.case?.payload || {};
  }

  function getVal(item, keys, fallback="N/A"){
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

  function fmtTime2(v){
    if(!v || v === "N/A") return "N/A";
    try{
      const d = new Date(v);
      if(!isNaN(d.getTime())) return d.toLocaleString();
    }catch(e){}
    return String(v);
  }

  function patientCard(item, extraClass=""){
    const caseId = getVal(item, ["case_id"], "N/A");
    const patientName = getVal(item, ["patient_name"], "");
    const displayName = patientName && patientName !== "N/A" ? patientName : "Unnamed Patient";

    const age = getVal(item, ["age"], "N/A");
    const gender = getVal(item, ["gender"], "N/A");
    const pulse = getVal(item, ["pulse_bpm"], "N/A");
    const spo2 = getVal(item, ["spo2"], "N/A");
    const sbp = getVal(item, ["systolic_bp"], "N/A");
    const dbp = getVal(item, ["diastolic_bp"], "N/A");
    const chestPain = getVal(item, ["chest_pain"], "N/A");
    const status = getVal(item, ["status"], "N/A");
    const stage = getVal(item, ["journey_stage", "stage"], status);
    const decision = getVal(item, ["latest_decision_code", "decision_code"], "N/A");
    const updated = getVal(item, ["updated_at"], "N/A");

    return `
      <div class="patient-card ${extraClass}" style="margin-bottom:12px;">
        <div class="case-line">
          <div>
            <div class="patient-name" style="font-size:20px;font-weight:900;color:#fff1eb;">${esc2(displayName)}</div>
            <div class="case-id-line" style="font-size:12px;color:#aeb6c8;margin-top:4px;">Case ID: ${esc2(caseId)}</div>
            <div class="case-time" style="font-size:12px;color:#aeb6c8;">Updated: ${esc2(fmtTime2(updated))}</div>
          </div>
          <div class="chips">
            ${chip2("Status: " + title2(status), "blue")}
            ${chip2("Stage: " + title2(stage), "warn")}
          </div>
        </div>

        <div class="patient-grid" style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:10px;">
          <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${esc2(age)} / ${esc2(gender)}</div></div>
          <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc2(pulse)} bpm</div></div>
          <div class="patient-field"><div class="k">BP</div><div class="v">${esc2(sbp)}/${esc2(dbp)}</div></div>
          <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc2(spo2)}%</div></div>
          <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${esc2(chestPain)}</div></div>
          <div class="patient-field"><div class="k">Decision</div><div class="v">${esc2(title2(decision))}</div></div>
        </div>
      </div>
    `;
  }

  window.renderPatientNameFirstCard = patientCard;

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
      const cid = getVal(item, ["case_id"], "");
      return patientCard(item, "") +
        '<a class="openLink" href="/ui/spoke?case_id=' + encodeURIComponent(cid) + '">Open case</a>';
    }).join("");
  };

  window.renderPending = function(items){
    const out =
      document.getElementById("pendingOut") ||
      document.getElementById("caseList") ||
      document.getElementById("patientCaseList") ||
      document.getElementById("caseListOut");

    if(!out) return;

    const list = Array.isArray(items) ? items : [];
    if(!list.length){
      out.innerHTML = '<div class="small">No patient cases found.</div>';
      return;
    }

    out.innerHTML = list.map(function(item){
      const cid = getVal(item, ["case_id"], "");
      return patientCard(item, "critical") +
        '<button class="small-btn" onclick="useCase(\\'' + esc2(cid) + '\\')">Select case</button>';
    }).join("");
  };

  async function forceHospitalPatientList(){
    if(window.location.pathname !== "/ui/hospital") return;

    try{
      const res = await fetch("/cases/latest?limit=25");
      const data = await res.json();
      const items = data.items || [];

      const cards = Array.from(document.querySelectorAll(".card, .glass"));
      let targetCard = null;

      for(const card of cards){
        const txt = (card.innerText || "").toLowerCase();
        if(txt.includes("patient / case list") || txt.includes("patient/case list")){
          targetCard = card;
          break;
        }
      }

      if(!targetCard) return;

      let target = targetCard.querySelector(".queue-clean");
      if(!target){
        target = targetCard.querySelector("div[id]");
      }
      if(!target){
        target = document.createElement("div");
        target.className = "queue-clean";
        targetCard.appendChild(target);
      }

      target.innerHTML = items.length
        ? items.map(item => patientCard(item, "")).join("")
        : '<div class="small">No recent patient cases found.</div>';

    }catch(e){
      console.error("forceHospitalPatientList failed:", e);
    }
  }

  async function forceDashboardRecentCases(){
    if(window.location.pathname !== "/ui/dashboard") return;

    const target = document.getElementById("recentPatientCases");
    if(!target) return;

    try{
      const res = await fetch("/cases/latest?limit=25");
      const data = await res.json();
      const items = data.items || [];
      target.innerHTML = items.length
        ? items.map(item => patientCard(item, "")).join("")
        : '<div class="small">No recent patient cases found.</div>';
    }catch(e){
      console.error("forceDashboardRecentCases failed:", e);
    }
  }

  function boot(){
    setTimeout(forceHospitalPatientList, 800);
    setTimeout(forceHospitalPatientList, 1800);
    setTimeout(forceDashboardRecentCases, 800);
    setTimeout(forceDashboardRecentCases, 1800);
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", boot);
  }else{
    boot();
  }
})();
/* PATIENT_NAME_FORCE_PATCH_END */
</script>
'''

# Insert before EVERY closing body. This is the important part.
count = text.count("</body>")
if count == 0:
    text += "\n" + patch
else:
    text = text.replace("</body>", patch + "\n</body>")

p.write_text(text, encoding="utf-8")
print(f"Inserted patient-name patch before {count} </body> tags.")

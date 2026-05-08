from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# Remove older force patches so they do not fight each other.
text = re.sub(
    r"<script>\s*/\*\s*FINAL_PATIENT_DASHBOARD_FORCE_PATCH_START\s*\*/.*?/\*\s*FINAL_PATIENT_DASHBOARD_FORCE_PATCH_END\s*\*/\s*</script>",
    "",
    text,
    flags=re.S
)

patch = r'''
<script>
/* FINAL_PATIENT_DASHBOARD_FORCE_PATCH_START */
(function(){
  function e(s){
    return String(s ?? "").replace(/[&<>"']/g, function(m){
      return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m];
    });
  }

  function title(s){
    return String(s || "N/A").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
  }

  function payloadOf(item){
    return item?.payload || item?.case_payload || item?.case?.payload || {};
  }

  function get(item, keys, fallback="N/A"){
    const p = payloadOf(item);

    for(const key of keys){
      if(item && item[key] !== undefined && item[key] !== null && String(item[key]).trim() !== ""){
        return item[key];
      }
      if(p && p[key] !== undefined && p[key] !== null && String(p[key]).trim() !== ""){
        return p[key];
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
    }catch(err){}
    return String(v);
  }

  function patientCard(item, mode="normal"){
    const caseId = get(item, ["case_id"], "N/A");
    const patientName = get(item, ["patient_name"], "");
    const displayName = patientName && patientName !== "N/A" ? patientName : "Unnamed Patient";

    const age = get(item, ["age"], "N/A");
    const gender = get(item, ["gender"], "N/A");
    const pulse = get(item, ["pulse_bpm"], "N/A");
    const spo2 = get(item, ["spo2"], "N/A");
    const sbp = get(item, ["systolic_bp"], "N/A");
    const dbp = get(item, ["diastolic_bp"], "N/A");
    const chestPain = get(item, ["chest_pain"], "N/A");
    const status = get(item, ["status"], "N/A");
    const stage = get(item, ["journey_stage", "stage"], status);
    const decision = get(item, ["latest_decision_code", "decision_code"], "N/A");
    const updated = get(item, ["updated_at"], "N/A");

    const border = mode === "critical" ? "rgba(255,99,99,.75)" : "rgba(255,255,255,.12)";
    const bg = mode === "critical"
      ? "linear-gradient(180deg, rgba(255,80,80,.14), rgba(255,255,255,.025))"
      : "linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025))";

    return `
      <div style="
        border:1px solid ${border};
        border-radius:18px;
        padding:14px;
        margin:12px 0;
        background:${bg};
        box-shadow:0 10px 28px rgba(0,0,0,.22);
      ">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap;">
          <div>
            <div style="font-size:20px;font-weight:900;color:#fff1eb;line-height:1.2;">${e(displayName)}</div>
            <div style="font-size:12px;color:#aeb6c8;margin-top:4px;">Case ID: ${e(caseId)}</div>
            <div style="font-size:12px;color:#aeb6c8;">Updated: ${e(fmtTime(updated))}</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <span class="chip blue">Status: ${e(title(status))}</span>
            <span class="chip warn">Stage: ${e(title(stage))}</span>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px;">
          <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${e(age)} / ${e(gender)}</div></div>
          <div class="patient-field"><div class="k">Pulse</div><div class="v">${e(pulse)} bpm</div></div>
          <div class="patient-field"><div class="k">BP</div><div class="v">${e(sbp)}/${e(dbp)}</div></div>
          <div class="patient-field"><div class="k">SpO2</div><div class="v">${e(spo2)}%</div></div>
          <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${e(chestPain)}</div></div>
          <div class="patient-field"><div class="k">Decision</div><div class="v">${e(title(decision))}</div></div>
          <div class="patient-field"><div class="k">Workflow</div><div class="v">${e(title(stage))}</div></div>
          <div class="patient-field"><div class="k">Open</div><div class="v"><a class="openLink" href="/ui/spoke?case_id=${encodeURIComponent(caseId)}">Open case</a></div></div>
        </div>
      </div>
    `;
  }

  async function fetchJson(url){
    const r = await fetch(url, {cache:"no-store"});
    if(!r.ok) throw new Error(url + " failed: " + r.status);
    return await r.json();
  }

  async function getLatestCases(){
    try{
      const data = await fetchJson("/cases/latest?limit=25");
      return data.items || [];
    }catch(err){
      console.error("latest cases failed", err);
      return [];
    }
  }

  async function getQueues(){
    const urls = {
      awaiting_hub_review: "/queues/awaiting_hub_review",
      awaiting_spoke_action: "/queues/awaiting_spoke_action",
      completed_not_closed: "/queues/completed_not_closed",
      closed: "/queues/closed"
    };

    const out = {};
    for(const [key, url] of Object.entries(urls)){
      try{
        const data = await fetchJson(url);
        out[key] = data.items || [];
      }catch(err){
        console.error("queue failed", key, err);
        out[key] = [];
      }
    }
    return out;
  }

  function replaceCaseIdCardsWithPatientCards(items){
    for(const item of items){
      const caseId = get(item, ["case_id"], "");
      if(!caseId) continue;

      const candidates = Array.from(document.querySelectorAll("div"))
        .filter(el => {
          const txt = el.innerText || "";
          return txt.includes(caseId) && txt.length < 1800;
        })
        .sort((a,b) => (a.innerText || "").length - (b.innerText || "").length);

      if(!candidates.length) continue;

      let card = candidates[0];

      for(let i=0; i<5 && card.parentElement; i++){
        const txt = card.innerText || "";
        if(
          txt.includes("Updated") ||
          txt.includes("Top ECG") ||
          txt.includes("Severity") ||
          txt.includes("Workflow") ||
          txt.includes("Potential thrombolysis")
        ){
          break;
        }
        card = card.parentElement;
      }

      if(card && !card.dataset.patientNameForced){
        card.dataset.patientNameForced = "1";
        card.innerHTML = patientCard(item, "normal");
      }
    }
  }

  function findCardByText(label){
    const cards = Array.from(document.querySelectorAll(".card, .glass, div"));
    return cards
      .filter(el => {
        const txt = (el.innerText || "").trim();
        return txt.includes(label) && txt.length < 300;
      })
      .sort((a,b) => (a.innerText || "").length - (b.innerText || "").length)[0];
  }

  function setCountBox(label, count){
    const box = findCardByText(label);
    if(!box) return;

    box.innerHTML = `
      <div style="font-size:13px;color:#aeb6c8;font-weight:800;">${e(label)}</div>
      <div style="font-size:42px;font-weight:900;color:#fff;margin-top:8px;">${count}</div>
    `;
  }

  function renderRecentSection(items){
    let section = document.getElementById("forcedRecentPatientCases");

    if(!section){
      const dashboardAnchor = Array.from(document.querySelectorAll(".card, .glass"))
        .find(el => (el.innerText || "").includes("Live Critical Alerts"));

      if(!dashboardAnchor) return;

      section = document.createElement("div");
      section.id = "forcedRecentPatientCases";
      section.className = "card glass";
      section.style.marginTop = "18px";

      dashboardAnchor.insertAdjacentElement("afterend", section);
    }

    section.innerHTML = `
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap;">
        <h2>Recent Patient Cases</h2>
        <div class="small">${items.length} latest saved cases</div>
      </div>
      <div style="max-height:520px;overflow:auto;padding-right:6px;">
        ${items.length ? items.map(x => patientCard(x)).join("") : '<div class="small">No recent patient cases found.</div>'}
      </div>
    `;
  }

  async function forceDashboard(){
    if(window.location.pathname !== "/ui/dashboard") return;

    const queues = await getQueues();

    setCountBox("Needs Hub Review", queues.awaiting_hub_review.length);
    setCountBox("Needs Spoke Action", queues.awaiting_spoke_action.length);
    setCountBox("Completed, Not Closed", queues.completed_not_closed.length);
    setCountBox("Closed Cases", queues.closed.length);

    const latest = await getLatestCases();
    renderRecentSection(latest);

    const lastRefresh = document.getElementById("lastRefresh");
    if(lastRefresh) lastRefresh.textContent = new Date().toLocaleTimeString();

    replaceCaseIdCardsWithPatientCards([
      ...latest,
      ...queues.awaiting_hub_review,
      ...queues.awaiting_spoke_action,
      ...queues.completed_not_closed,
      ...queues.closed
    ]);
  }

  async function forceHospital(){
    if(window.location.pathname !== "/ui/hospital") return;

    const latest = await getLatestCases();

    replaceCaseIdCardsWithPatientCards(latest);

    const cards = Array.from(document.querySelectorAll(".card, .glass"));
    const patientListCard = cards.find(el => {
      const txt = (el.innerText || "").toLowerCase();
      return txt.includes("patient / case list") || txt.includes("patient/case list");
    });

    if(patientListCard){
      patientListCard.innerHTML = `
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap;">
          <h2>Patient / case list</h2>
          <div class="small">${latest.length} cases shown</div>
        </div>
        <div style="max-height:540px;overflow:auto;padding-right:6px;">
          ${latest.length ? latest.map(x => patientCard(x)).join("") : '<div class="small">No patient cases found.</div>'}
        </div>
      `;
    }

    const statusLine = Array.from(document.querySelectorAll("div"))
      .find(el => (el.innerText || "").includes("Hospital dashboard refreshed"));
    if(statusLine) statusLine.textContent = "Hospital dashboard refreshed.";
  }

  async function boot(){
    await forceDashboard();
    await forceHospital();
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", function(){
      setTimeout(boot, 700);
      setTimeout(boot, 1800);
    });
  }else{
    setTimeout(boot, 700);
    setTimeout(boot, 1800);
  }

  // Keep correcting old renderers that repaint case_id titles.
  setInterval(function(){
    forceDashboard();
    forceHospital();
  }, 6000);
})();
/* FINAL_PATIENT_DASHBOARD_FORCE_PATCH_END */
</script>
'''

# Insert before EVERY body end because this file contains multiple pages.
count = text.count("</body>")
if count:
    text = text.replace("</body>", patch + "\n</body>")
else:
    text += "\n" + patch

p.write_text(text, encoding="utf-8")
print(f"Final dashboard/hospital UI force patch inserted before {count} body tags.")

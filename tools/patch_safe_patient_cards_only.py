from pathlib import Path
import re

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

# Remove older version of this safe patch if rerun.
text = re.sub(
    r"<script>\s*/\*\s*SAFE_PATIENT_CARD_PATCH_START\s*\*/.*?/\*\s*SAFE_PATIENT_CARD_PATCH_END\s*\*/\s*</script>",
    "",
    text,
    flags=re.S
)

patch = r'''
<script>
/* SAFE_PATIENT_CARD_PATCH_START */
(function(){
  function esc(s){
    return String(s ?? "").replace(/[&<>"']/g, function(m){
      return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[m];
    });
  }

  function title(s){
    return String(s || "N/A").replace(/_/g, " ").replace(/\b\w/g, function(c){ return c.toUpperCase(); });
  }

  function payloadOf(item){
    return item && (item.payload || item.case_payload || (item.case && item.case.payload)) || {};
  }

  function get(item, keys, fallback){
    const p = payloadOf(item);
    for(const key of keys){
      if(item && item[key] !== undefined && item[key] !== null && String(item[key]).trim() !== "") return item[key];
      if(p && p[key] !== undefined && p[key] !== null && String(p[key]).trim() !== "") return p[key];
      if(item && item.case && item.case[key] !== undefined && item.case[key] !== null && String(item.case[key]).trim() !== "") return item.case[key];
      if(item && item.latest_evaluation && item.latest_evaluation[key] !== undefined && item.latest_evaluation[key] !== null && String(item.latest_evaluation[key]).trim() !== "") return item.latest_evaluation[key];
    }
    return fallback ?? "N/A";
  }

  function fmtTime(v){
    if(!v || v === "N/A") return "N/A";
    try{
      const d = new Date(v);
      if(!isNaN(d.getTime())) return d.toLocaleString();
    }catch(e){}
    return String(v);
  }

  function patientCard(item){
    const caseId = get(item, ["case_id"], "N/A");
    const patientName = get(item, ["patient_name"], "");
    const name = patientName && patientName !== "N/A" ? patientName : "Unnamed Patient";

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

    return `
      <div data-safe-patient-card="1" style="
        border:1px solid rgba(255,255,255,.12);
        border-radius:18px;
        padding:14px;
        margin:12px 0;
        background:linear-gradient(180deg, rgba(255,255,255,.055), rgba(255,255,255,.025));
        box-shadow:0 10px 28px rgba(0,0,0,.22);
      ">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap;">
          <div>
            <div style="font-size:20px;font-weight:900;color:#fff1eb;line-height:1.2;">${esc(name)}</div>
            <div style="font-size:12px;color:#aeb6c8;margin-top:4px;">Case ID: ${esc(caseId)}</div>
            <div style="font-size:12px;color:#aeb6c8;">Updated: ${esc(fmtTime(updated))}</div>
          </div>
          <div class="chips">
            <span class="chip blue">Status: ${esc(title(status))}</span>
            <span class="chip warn">Stage: ${esc(title(stage))}</span>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px;">
          <div class="patient-field"><div class="k">Age / Gender</div><div class="v">${esc(age)} / ${esc(gender)}</div></div>
          <div class="patient-field"><div class="k">Pulse</div><div class="v">${esc(pulse)} bpm</div></div>
          <div class="patient-field"><div class="k">BP</div><div class="v">${esc(sbp)}/${esc(dbp)}</div></div>
          <div class="patient-field"><div class="k">SpO2</div><div class="v">${esc(spo2)}%</div></div>
          <div class="patient-field"><div class="k">Chest Pain</div><div class="v">${esc(chestPain)}</div></div>
          <div class="patient-field"><div class="k">Decision</div><div class="v">${esc(title(decision))}</div></div>
        </div>
      </div>
    `;
  }

  async function fetchLatestCases(){
    try{
      const res = await fetch("/cases/latest?limit=30", {cache:"no-store"});
      if(!res.ok) return [];
      const data = await res.json();
      return data.items || [];
    }catch(e){
      console.error("Could not fetch latest cases", e);
      return [];
    }
  }

  function replaceVisibleCaseCards(items){
    const byCase = {};
    for(const item of items){
      const caseId = get(item, ["case_id"], "");
      if(caseId) byCase[caseId] = item;
    }

    const caseIds = Object.keys(byCase).sort(function(a,b){ return b.length - a.length; });
    if(!caseIds.length) return;

    const divs = Array.from(document.querySelectorAll("div"));

    for(const caseId of caseIds){
      const item = byCase[caseId];

      const matches = divs.filter(function(el){
        if(el.dataset && el.dataset.safePatientCard) return false;

        const txt = (el.innerText || "").trim();
        if(!txt.startsWith(caseId)) return false;
        if(!txt.includes("Updated:")) return false;

        // Avoid selected case panel and huge parent containers.
        if(txt.includes("Selected case command panel")) return false;
        if(txt.length > 1300) return false;

        return true;
      });

      for(const match of matches){
        let card = match;

        for(let i=0; i<4; i++){
          const parent = card.parentElement;
          if(!parent) break;

          const ptxt = (parent.innerText || "").trim();
          if(
            ptxt.includes(caseId) &&
            ptxt.includes("Updated:") &&
            ptxt.length < 1300 &&
            !ptxt.includes("Selected case command panel")
          ){
            card = parent;
          }else{
            break;
          }
        }

        if(card && !(card.dataset && card.dataset.safePatientCard)){
          card.innerHTML = patientCard(item);
          if(card.dataset) card.dataset.safePatientCard = "1";
        }
      }
    }
  }

  async function patchPatientCards(){
    const items = await fetchLatestCases();
    replaceVisibleCaseCards(items);
  }

  function boot(){
    patchPatientCards();
    setTimeout(patchPatientCards, 1000);
    setTimeout(patchPatientCards, 2500);
  }

  if(document.readyState === "loading"){
    document.addEventListener("DOMContentLoaded", boot);
  }else{
    boot();
  }

  // Re-apply after old auto-refresh repaints list.
  setInterval(patchPatientCards, 5000);
})();
/* SAFE_PATIENT_CARD_PATCH_END */
</script>
'''

count = text.count("</body>")
if count:
    text = text.replace("</body>", patch + "\n</body>")
else:
    text += "\n" + patch

p.write_text(text, encoding="utf-8")
print("Inserted safe patient card patch before", count, "body tags.")

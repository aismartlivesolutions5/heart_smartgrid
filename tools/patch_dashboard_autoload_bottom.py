from pathlib import Path

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

autoload_js = r'''
<script>
(function(){
  function bootDashboard(){
    try {
      if (window.location.pathname !== "/ui/dashboard") return;

      let tries = 0;
      const timer = setInterval(function(){
        tries += 1;

        if (typeof loadAll === "function") {
          console.log("Dashboard boot: calling loadAll()");
          loadAll();
          clearInterval(timer);
          return;
        }

        if (tries >= 20) {
          console.error("Dashboard boot failed: loadAll() not found");
          clearInterval(timer);
        }
      }, 300);
    } catch(e) {
      console.error("Dashboard boot error:", e);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootDashboard);
  } else {
    bootDashboard();
  }
})();
</script>
'''

# Insert before closing body, not before first </script>.
# Earlier patch probably inserted too early. Because HTML files enjoy traps.
if "Dashboard boot: calling loadAll()" not in text:
    if "</body>" in text:
        text = text.replace("</body>", autoload_js + "\n</body>", 1)
    else:
        text += "\n" + autoload_js + "\n"

p.write_text(text, encoding="utf-8")
print("Patched dashboard auto-load at page bottom.")

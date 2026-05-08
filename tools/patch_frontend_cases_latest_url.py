from pathlib import Path

p = Path("app/runtime/stemi_ecg_multilabel_integrated_ui_fixed.py")
text = p.read_text(encoding="utf-8")

text = text.replace("/cases/latest?limit=", "/cases-latest?limit=")
text = text.replace('"/cases/latest', '"/cases-latest')
text = text.replace("'/cases/latest", "'/cases-latest")

p.write_text(text, encoding="utf-8")
print("Replaced frontend /cases/latest calls with /cases-latest.")

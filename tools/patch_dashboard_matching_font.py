from pathlib import Path

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

text = text.replace(
    'font-family:Arial, sans-serif;',
    'font-family:"Trebuchet MS","Segoe UI",system-ui,sans-serif; letter-spacing:.03em;'
)

text = text.replace(
    'font-family: Arial, sans-serif;',
    'font-family:"Trebuchet MS","Segoe UI",system-ui,sans-serif; letter-spacing:.03em;'
)

p.write_text(text, encoding="utf-8")
print("Updated dashboard font style to match Hub page.")

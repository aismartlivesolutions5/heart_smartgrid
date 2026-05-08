from pathlib import Path
import re

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

# Replace the over-styled font stack added earlier.
text = text.replace(
    'font-family:"Trebuchet MS","Segoe UI",system-ui,sans-serif; letter-spacing:.03em;',
    'font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;'
)

text = text.replace(
    'font-family:"Trebuchet MS","Segoe UI",system-ui,sans-serif;',
    'font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;'
)

# Remove any remaining letter spacing that makes the UI look weird.
text = text.replace('letter-spacing:.03em;', '')
text = text.replace('letter-spacing: .03em;', '')

# Normalize heading sizes across dashboard/hub/hospital.
text = text.replace('h1{font-size:38px;margin:0 0 8px}', 'h1{font-size:30px;margin:0 0 8px;font-weight:800}')
text = text.replace('h2{font-size:26px;margin:0 0 14px}', 'h2{font-size:22px;margin:0 0 14px;font-weight:800}')

text = text.replace('h1 { font-size: 38px; margin: 0 0 8px; }', 'h1 { font-size: 30px; margin: 0 0 8px; font-weight: 800; }')
text = text.replace('h2 { font-size: 26px; margin: 0 0 14px; }', 'h2 { font-size: 22px; margin: 0 0 14px; font-weight: 800; }')

# Normalize patient/card title sizes.
text = text.replace('font-size:22px;font-weight:900;color:#fff1eb', 'font-size:18px;font-weight:800;color:#fff1eb')
text = text.replace('font-size: 22px;', 'font-size: 18px;')

# Normalize large count cards.
text = text.replace('font-size:44px;', 'font-size:34px;')
text = text.replace('font-size: 44px;', 'font-size: 34px;')
text = text.replace('font-size:38px;', 'font-size:32px;')
text = text.replace('font-size: 38px;', 'font-size: 32px;')

# Normalize buttons/nav to avoid bulky appearance.
text = text.replace('padding:12px 18px;', 'padding:10px 14px;')
text = text.replace('padding: 12px 18px;', 'padding: 10px 14px;')

text = text.replace('padding:10px 16px;', 'padding:9px 14px;')
text = text.replace('padding: 10px 16px;', 'padding: 9px 14px;')

# Normalize card padding slightly.
text = text.replace('padding:22px;', 'padding:18px;')
text = text.replace('padding: 22px;', 'padding: 18px;')

# Normalize patient card padding.
text = text.replace('padding:16px;', 'padding:14px;')
text = text.replace('padding: 16px;', 'padding: 14px;')

p.write_text(text, encoding="utf-8")
print("Restored normal font style and reduced UI sizes for dashboard/hub/hospital overrides.")

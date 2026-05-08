from pathlib import Path
import re

p = Path("app/runtime/stemi_unified_single_server.py")
text = p.read_text(encoding="utf-8")

# Add helper function after payloadOf(item) in all overridden UI pages if missing.
helper = r'''
function hasPatientName(item) {
  const p = payloadOf(item);
  const name = (
    item.patient_name ||
    p.patient_name ||
    (item.case && item.case.patient_name) ||
    ""
  ).toString().trim().toLowerCase();

  return name &&
    name !== "null" &&
    name !== "none" &&
    name !== "n/a" &&
    name !== "na" &&
    name !== "unnamed patient";
}
'''

# Insert helper after every payloadOf function block where it does not already follow.
if "function hasPatientName(item)" not in text:
    text = text.replace(
        '''function payloadOf(item) {
  return item.payload || item.case_payload || (item.case && item.case.payload) || {};
}
''',
        '''function payloadOf(item) {
  return item.payload || item.case_payload || (item.case && item.case.payload) || {};
}

''' + helper + "\n"
    )

# Filter queues after data loading.
replacements = {
    "queues.awaiting_hub_review = results[0];": "queues.awaiting_hub_review = (results[0] || []).filter(hasPatientName);",
    "queues.awaiting_spoke_action = results[1];": "queues.awaiting_spoke_action = (results[1] || []).filter(hasPatientName);",
    "queues.completed_not_closed = results[2];": "queues.completed_not_closed = (results[2] || []).filter(hasPatientName);",
    "queues.closed = results[3];": "queues.closed = (results[3] || []).filter(hasPatientName);",

    "const hubItems = results[0].items || [];": "const hubItems = (results[0].items || []).filter(hasPatientName);",
    "const spokeItems = results[1].items || [];": "const spokeItems = (results[1].items || []).filter(hasPatientName);",
    "const completedItems = results[2].items || [];": "const completedItems = (results[2].items || []).filter(hasPatientName);",
    "const closedItems = results[3].items || [];": "const closedItems = (results[3].items || []).filter(hasPatientName);",

    "pendingItems = data.items || [];": "pendingItems = (data.items || []).filter(hasPatientName);",
}

for old, new in replacements.items():
    text = text.replace(old, new)

# Extra safety: before renderList calls, remove unnamed if some old code still passes raw arrays.
text = text.replace(
    "function renderList(id, items, critical)",
    "function renderList(id, items, critical)"
)

text = text.replace(
    '''const filtered = q ? pendingItems.filter(function(item){''',
    '''const filteredBase = pendingItems.filter(hasPatientName);
  const filtered = q ? filteredBase.filter(function(item){'''
)

text = text.replace(
    ''') : pendingItems;''',
    ''') : filteredBase;'''
)

p.write_text(text, encoding="utf-8")
print("Patched UI to hide unnamed patients from Hospital/Dashboard/Hub lists and counts.")

from pathlib import Path
import re

p = Path("tools/seed_demo_dashboard_cases.py")
text = p.read_text(encoding="utf-8")

new_helpers = r'''
def table_info(table):
    return con.execute(f"PRAGMA table_info({table})").fetchall()

def table_columns(table):
    return [r["name"] for r in table_info(table)]

def default_required_value(table, column):
    name = column.lower()

    if name == "reviewer_name":
        return "Demo Hub Cardiologist"
    if name == "reviewer_role":
        return "Cardiologist"
    if name in ("reviewer_id", "doctor_id", "user_id"):
        return "demo_hub_user"
    if name in ("hub_decision", "decision", "decision_code", "review_decision"):
        return "approve_thrombolysis"
    if name in ("review_status", "status"):
        return "completed"
    if name in ("review_notes", "notes", "comments"):
        return "Demo workflow seed record"
    if name in ("reviewed_at", "created_at", "updated_at", "performed_at"):
        return datetime.now(timezone.utc).isoformat()

    if name == "action_code":
        return "thrombolysis_given_after_hub_approval"
    if name == "action_label":
        return "Thrombolysis given after hub approval"
    if name == "performed_by":
        return "Demo Spoke Team"

    if name.endswith("_json"):
        return "{}"

    # Last-resort demo value for NOT NULL text columns.
    return "demo"

def insert_dynamic(table, data):
    info = table_info(table)
    cols = [r["name"] for r in info]

    usable = {k: v for k, v in data.items() if k in cols}

    # Fill missing NOT NULL columns that have no DB default.
    for r in info:
        col = r["name"]
        is_required = bool(r["notnull"])
        is_pk = bool(r["pk"])
        has_default = r["dflt_value"] is not None

        if is_required and not is_pk and not has_default and col not in usable:
            usable[col] = default_required_value(table, col)

    if not usable:
        print(f"Skipped {table}: no matching columns")
        return

    placeholders = ", ".join(["?"] * len(usable))
    col_sql = ", ".join(usable.keys())
    sql = f"INSERT INTO {table} ({col_sql}) VALUES ({placeholders})"
    con.execute(sql, list(usable.values()))
'''

pattern = r'''def table_columns\(table\):.*?def insert_dynamic\(table, data\):.*?con\.execute\(sql, list\(usable\.values\(\)\)\)'''

new_text, n = re.subn(pattern, new_helpers.strip(), text, flags=re.S)

if n == 0:
    print("Could not auto-replace helper block. Showing nearby text:")
    idx = text.find("def table_columns")
    print(text[idx:idx+1200])
else:
    p.write_text(new_text, encoding="utf-8")
    print("Patched seed script with robust NOT NULL handling.")

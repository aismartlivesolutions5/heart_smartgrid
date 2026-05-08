from pathlib import Path
import sys
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path

db_path = get_db_path()
con = sqlite3.connect(db_path)

rows = con.execute("""
SELECT name
FROM sqlite_master
WHERE type = 'table'
ORDER BY name
""").fetchall()

con.close()

print("DB path:", db_path)
print("Tables:")
for r in rows:
    print("-", r[0])

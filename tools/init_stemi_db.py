from pathlib import Path
import sys

# Add project root to Python import path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.runtime.stemi_ecg_multilabel_integrated_api import get_db_path
from app.runtime.stemi_case_store_standalone import STEMICaseStore
from app.runtime.stemi_hub_review_api import HubReviewStore
from app.runtime.stemi_final_action_api import FinalActionStore

db_path = get_db_path()

# These constructors should create required tables if they do not exist.
STEMICaseStore(db_path=db_path)
HubReviewStore(db_path=db_path)
FinalActionStore(db_path=db_path)

print("STEMI DB initialized successfully.")
print("DB path:", db_path)

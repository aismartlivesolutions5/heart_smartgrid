
from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


# Ensure same-folder imports work if user runs from another CWD.
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


APP_TITLE = "STEMI Final Action API"
DEFAULT_DB_PATH = BASE_DIR / "stemi_cases.sqlite3"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class FinalActionRequest(BaseModel):
    action_code: str = Field(
        ...,
        description="One of: thrombolysis_given_after_hub_approval, thrombolysis_not_given, transfer_initiated, repeat_ecg_done, observation_continued, case_closed",
    )
    action_label: str | None = None
    performed_by: str = Field(..., min_length=1)
    notes: str = ""


_ALLOWED_ACTIONS = {
    "thrombolysis_given_after_hub_approval": "Thrombolysis given after hub approval",
    "thrombolysis_not_given": "Thrombolysis not given",
    "transfer_initiated": "Transfer initiated",
    "repeat_ecg_done": "Repeat ECG done",
    "observation_continued": "Observation continued",
    "case_closed": "Case closed",
}


class FinalActionStore:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = str(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS final_actions (
                    final_action_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT NOT NULL,
                    action_code TEXT NOT NULL,
                    action_label TEXT NOT NULL,
                    performed_by TEXT NOT NULL,
                    notes TEXT NOT NULL,
                    performed_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_final_actions_case_id ON final_actions(case_id)"
            )
            conn.commit()

    def case_exists(self, case_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT case_id FROM cases WHERE case_id = ? LIMIT 1",
                (case_id,),
            ).fetchone()
        return row is not None

    def create_final_action(
        self,
        *,
        case_id: str,
        action_code: str,
        action_label: str | None,
        performed_by: str,
        notes: str,
    ) -> dict[str, Any]:
        if action_code not in _ALLOWED_ACTIONS:
            raise ValueError(f"Invalid action_code. Allowed: {sorted(_ALLOWED_ACTIONS)}")

        if not self.case_exists(case_id):
            raise LookupError("Case not found.")

        final_label = action_label.strip() if action_label and action_label.strip() else _ALLOWED_ACTIONS[action_code]
        performed_at = utc_now_iso()

        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO final_actions (
                    case_id, action_code, action_label, performed_by, notes, performed_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    action_code,
                    final_label,
                    performed_by,
                    notes,
                    performed_at,
                ),
            )

            # Update case status to reflect the latest operational action.
            status_map = {
                "thrombolysis_given_after_hub_approval": "final_action_thrombolysis_given",
                "thrombolysis_not_given": "final_action_thrombolysis_not_given",
                "transfer_initiated": "final_action_transfer_initiated",
                "repeat_ecg_done": "final_action_repeat_ecg_done",
                "observation_continued": "final_action_observation_continued",
                "case_closed": "closed",
            }
            conn.execute(
                """
                UPDATE cases
                SET status = ?, updated_at = ?
                WHERE case_id = ?
                """,
                (status_map[action_code], performed_at, case_id),
            )
            conn.commit()
            final_action_id = int(cursor.lastrowid)

        return self.get_latest_final_action(case_id) or {"final_action_id": final_action_id}

    def get_latest_final_action(self, case_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT final_action_id, case_id, action_code, action_label, performed_by, notes, performed_at
                FROM final_actions
                WHERE case_id = ?
                ORDER BY final_action_id DESC
                LIMIT 1
                """,
                (case_id,),
            ).fetchone()

        if row is None:
            return None

        return {
            "final_action_id": int(row["final_action_id"]),
            "case_id": row["case_id"],
            "action_code": row["action_code"],
            "action_label": row["action_label"],
            "performed_by": row["performed_by"],
            "notes": row["notes"],
            "performed_at": row["performed_at"],
        }

    def list_cases_by_bucket(self, bucket: str, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if bucket == "closed":
                rows = conn.execute(
                    """
                    SELECT case_id, status, created_at, updated_at
                    FROM cases
                    WHERE status = 'closed'
                    ORDER BY updated_at DESC
                    LIMIT ?
                    """,
                    (int(limit),),
                ).fetchall()
            elif bucket == "open":
                rows = conn.execute(
                    """
                    SELECT case_id, status, created_at, updated_at
                    FROM cases
                    WHERE status != 'closed'
                    ORDER BY updated_at DESC
                    LIMIT ?
                    """,
                    (int(limit),),
                ).fetchall()
            else:
                raise ValueError("bucket must be 'open' or 'closed'")

        return [
            {
                "case_id": row["case_id"],
                "status": row["status"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]


def get_store() -> FinalActionStore:
    db_path = Path(os.environ.get("STEMI_DB_PATH", str(DEFAULT_DB_PATH)))
    return FinalActionStore(db_path=db_path)


app = FastAPI(title=APP_TITLE)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "stemi-final-action-api",
        "db_path": os.environ.get("STEMI_DB_PATH", str(DEFAULT_DB_PATH)),
    }


@app.post("/cases/{case_id}/final-action")
def create_final_action(case_id: str, req: FinalActionRequest) -> dict[str, Any]:
    try:
        store = get_store()
        final_action = store.create_final_action(
            case_id=case_id,
            action_code=req.action_code,
            action_label=req.action_label,
            performed_by=req.performed_by,
            notes=req.notes,
        )
        return {"final_action": final_action}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/cases/{case_id}/final-action")
def get_final_action(case_id: str) -> dict[str, Any]:
    store = get_store()
    final_action = store.get_latest_final_action(case_id)
    if final_action is None:
        raise HTTPException(status_code=404, detail="Final action not found.")
    return {"final_action": final_action}


@app.get("/cases/open")
def get_open_cases(limit: int = 50) -> dict[str, Any]:
    store = get_store()
    items = store.list_cases_by_bucket("open", limit=limit)
    return {"items": items, "count": len(items)}


@app.get("/cases/closed")
def get_closed_cases(limit: int = 50) -> dict[str, Any]:
    store = get_store()
    items = store.list_cases_by_bucket("closed", limit=limit)
    return {"items": items, "count": len(items)}


def _http_get_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _ensure_reviewed_demo_case_exists() -> None:
    """
    Create a full reviewed case using the already-built persistent and hub APIs.
    This self-test uses real HTTP integration, not pretend miracles.
    """
    # Start / use persistent decision API
    decision_base = "http://127.0.0.1:8012"
    payload = {
        "case_id": "final_action_demo_case",
        "probable_stemi": True,
        "stemi_probability": 0.95,
        "symptom_onset_time": "2026-04-09T09:01:00",
        "ecg_time": "2026-04-09T09:25:00",
        "pulse_bpm": 108,
        "systolic_bp": 119,
        "diastolic_bp": 79,
        "spo2": 98,
        "primary_pci_available_within_target": False,
        "absolute_contraindications": [],
        "relative_contraindications": [],
        "missing_critical_data": [],
    }
    _http_post_json(f"{decision_base}/evaluate", payload)

    # Start / use hub review API to approve
    hub_base = "http://127.0.0.1:8013"
    review_payload = {
        "reviewer_name": "Dr. Harini",
        "reviewer_role": "Hub Cardiologist",
        "decision": "approve_thrombolysis",
        "remarks": "No contraindications captured. Proceed as per protocol.",
        "approved_thrombolysis": True,
    }
    _http_post_json(f"{hub_base}/hub/cases/final_action_demo_case/review", review_payload)


def _run_real_http_self_test() -> None:
    print("=" * 100)
    print("REAL FINAL ACTION HTTP SELF-TEST START")
    print(f"DB PATH: {os.environ.get('STEMI_DB_PATH', str(DEFAULT_DB_PATH))}")

    import uvicorn

    # Start persistent decision API
    persistent_config = uvicorn.Config(
        "stemi_decision_api_persistent:app",
        host="127.0.0.1",
        port=8012,
        log_level="warning",
        reload=False,
    )
    persistent_server = uvicorn.Server(persistent_config)
    persistent_thread = threading.Thread(target=persistent_server.run, daemon=True)
    persistent_thread.start()

    # Start hub review API
    hub_config = uvicorn.Config(
        "stemi_hub_review_api:app",
        host="127.0.0.1",
        port=8013,
        log_level="warning",
        reload=False,
    )
    hub_server = uvicorn.Server(hub_config)
    hub_thread = threading.Thread(target=hub_server.run, daemon=True)
    hub_thread.start()

    # Wait for both services
    for _ in range(50):
        try:
            _http_get_json("http://127.0.0.1:8012/health")
            _http_get_json("http://127.0.0.1:8013/health")
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Dependent APIs did not start in time.")

    _ensure_reviewed_demo_case_exists()

    # Start final action API
    final_config = uvicorn.Config(
        "stemi_final_action_api:app",
        host="127.0.0.1",
        port=8014,
        log_level="warning",
        reload=False,
    )
    final_server = uvicorn.Server(final_config)
    final_thread = threading.Thread(target=final_server.run, daemon=True)
    final_thread.start()

    final_base = "http://127.0.0.1:8014"
    for _ in range(50):
        try:
            health_json = _http_get_json(f"{final_base}/health")
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Final action API did not start in time.")

    print("-" * 100)
    print("HEALTH")
    print(json.dumps(health_json, indent=2, ensure_ascii=False))

    open_before = _http_get_json(f"{final_base}/cases/open")
    print("-" * 100)
    print("GET /cases/open")
    print(json.dumps(open_before, indent=2, ensure_ascii=False))

    action_payload = {
        "action_code": "thrombolysis_given_after_hub_approval",
        "performed_by": "Dr. Suman",
        "notes": "Thrombolysis administered after documented hub approval.",
    }
    acted = _http_post_json(f"{final_base}/cases/final_action_demo_case/final-action", action_payload)
    print("-" * 100)
    print("POST /cases/{case_id}/final-action")
    print(json.dumps(acted, indent=2, ensure_ascii=False))

    fetched_action = _http_get_json(f"{final_base}/cases/final_action_demo_case/final-action")
    print("-" * 100)
    print("GET /cases/{case_id}/final-action")
    print(json.dumps(fetched_action, indent=2, ensure_ascii=False))

    open_after = _http_get_json(f"{final_base}/cases/open")
    print("-" * 100)
    print("GET /cases/open (after final action)")
    print(json.dumps(open_after, indent=2, ensure_ascii=False))

    closed_cases = _http_get_json(f"{final_base}/cases/closed")
    print("-" * 100)
    print("GET /cases/closed")
    print(json.dumps(closed_cases, indent=2, ensure_ascii=False))

    final_server.should_exit = True
    hub_server.should_exit = True
    persistent_server.should_exit = True
    final_thread.join(timeout=3)
    hub_thread.join(timeout=3)
    persistent_thread.join(timeout=3)

    print("=" * 100)
    print("REAL FINAL ACTION HTTP SELF-TEST END")


if __name__ == "__main__":
    _run_real_http_self_test()

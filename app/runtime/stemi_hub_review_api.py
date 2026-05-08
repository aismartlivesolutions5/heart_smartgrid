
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


APP_TITLE = "STEMI Hub Review API"
DEFAULT_DB_PATH = BASE_DIR / "stemi_cases.sqlite3"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class HubReviewRequest(BaseModel):
    reviewer_name: str = Field(..., min_length=1)
    reviewer_role: str = Field(default="Cardiologist", min_length=1)
    decision: str = Field(
        ...,
        description="One of: approve_thrombolysis, reject_thrombolysis, repeat_ecg, transfer_immediately",
    )
    remarks: str = ""
    approved_thrombolysis: bool | None = None


_ALLOWED_DECISIONS = {
    "approve_thrombolysis",
    "reject_thrombolysis",
    "repeat_ecg",
    "transfer_immediately",
}


class HubReviewStore:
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
                CREATE TABLE IF NOT EXISTS hub_reviews (
                    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT NOT NULL,
                    reviewer_name TEXT NOT NULL,
                    reviewer_role TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    remarks TEXT NOT NULL,
                    approved_thrombolysis INTEGER,
                    reviewed_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_hub_reviews_case_id ON hub_reviews(case_id)"
            )
            conn.commit()

    def case_exists(self, case_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT case_id FROM cases WHERE case_id = ? LIMIT 1",
                (case_id,),
            ).fetchone()
        return row is not None

    def create_review(
        self,
        *,
        case_id: str,
        reviewer_name: str,
        reviewer_role: str,
        decision: str,
        remarks: str,
        approved_thrombolysis: bool | None,
    ) -> dict[str, Any]:
        if decision not in _ALLOWED_DECISIONS:
            raise ValueError(f"Invalid decision. Allowed: {sorted(_ALLOWED_DECISIONS)}")

        if not self.case_exists(case_id):
            raise LookupError("Case not found.")

        reviewed_at = utc_now_iso()
        approved_value = None if approved_thrombolysis is None else int(bool(approved_thrombolysis))

        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO hub_reviews (
                    case_id, reviewer_name, reviewer_role, decision,
                    remarks, approved_thrombolysis, reviewed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    reviewer_name,
                    reviewer_role,
                    decision,
                    remarks,
                    approved_value,
                    reviewed_at,
                ),
            )

            # Update case status for workflow visibility.
            if decision == "approve_thrombolysis":
                status = "hub_reviewed_approved"
            elif decision == "reject_thrombolysis":
                status = "hub_reviewed_rejected"
            elif decision == "repeat_ecg":
                status = "hub_requested_repeat_ecg"
            else:
                status = "hub_requested_immediate_transfer"

            conn.execute(
                """
                UPDATE cases
                SET status = ?, updated_at = ?
                WHERE case_id = ?
                """,
                (status, reviewed_at, case_id),
            )
            conn.commit()

            review_id = int(cursor.lastrowid)

        return self.get_latest_review(case_id) or {"review_id": review_id}

    def get_latest_review(self, case_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT review_id, case_id, reviewer_name, reviewer_role, decision,
                       remarks, approved_thrombolysis, reviewed_at
                FROM hub_reviews
                WHERE case_id = ?
                ORDER BY review_id DESC
                LIMIT 1
                """,
                (case_id,),
            ).fetchone()

        if row is None:
            return None

        return {
            "review_id": int(row["review_id"]),
            "case_id": row["case_id"],
            "reviewer_name": row["reviewer_name"],
            "reviewer_role": row["reviewer_role"],
            "decision": row["decision"],
            "remarks": row["remarks"],
            "approved_thrombolysis": None
            if row["approved_thrombolysis"] is None
            else bool(row["approved_thrombolysis"]),
            "reviewed_at": row["reviewed_at"],
        }

    def list_pending_cases(self, limit: int = 50) -> list[dict[str, Any]]:
        """
        Pending means:
        - case exists
        - latest evaluation says hub review is needed or post-approval eligibility exists
        - no hub review record exists yet
        """
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    c.case_id,
                    c.payload_json,
                    c.status,
                    c.created_at,
                    c.updated_at,
                    e.evaluation_id,
                    e.decision_code,
                    e.headline,
                    e.result_json
                FROM cases c
                JOIN evaluations e
                    ON e.evaluation_id = (
                        SELECT e2.evaluation_id
                        FROM evaluations e2
                        WHERE e2.case_id = c.case_id
                        ORDER BY e2.evaluation_id DESC
                        LIMIT 1
                    )
                LEFT JOIN hub_reviews hr
                    ON hr.case_id = c.case_id
                WHERE hr.review_id IS NULL
                  AND e.decision_code IN ('hub_review_required', 'eligible_after_hub_approval')
                ORDER BY c.updated_at DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()

        out: list[dict[str, Any]] = []
        for row in rows:
            result_json = json.loads(row["result_json"])
            out.append(
                {
                    "case_id": row["case_id"],
                    "payload": json.loads(row["payload_json"]),
                    "status": row["status"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "evaluation_id": int(row["evaluation_id"]),
                    "decision_code": row["decision_code"],
                    "headline": row["headline"],
                    "latest_result": result_json,
                }
            )
        return out


def get_store() -> HubReviewStore:
    db_path = Path(os.environ.get("STEMI_DB_PATH", str(DEFAULT_DB_PATH)))
    return HubReviewStore(db_path=db_path)


app = FastAPI(title=APP_TITLE)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "stemi-hub-review-api",
        "db_path": os.environ.get("STEMI_DB_PATH", str(DEFAULT_DB_PATH)),
    }


@app.post("/hub/cases/{case_id}/review")
def create_hub_review(case_id: str, req: HubReviewRequest) -> dict[str, Any]:
    try:
        store = get_store()
        review = store.create_review(
            case_id=case_id,
            reviewer_name=req.reviewer_name,
            reviewer_role=req.reviewer_role,
            decision=req.decision,
            remarks=req.remarks,
            approved_thrombolysis=req.approved_thrombolysis,
        )
        return {"hub_review": review}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/hub/cases/{case_id}/review")
def get_hub_review(case_id: str) -> dict[str, Any]:
    store = get_store()
    review = store.get_latest_review(case_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Hub review not found.")
    return {"hub_review": review}


@app.get("/hub/pending-cases")
def get_pending_cases(limit: int = 50) -> dict[str, Any]:
    store = get_store()
    items = store.list_pending_cases(limit=limit)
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


def _ensure_demo_case_exists(base: str) -> None:
    """
    Creates a pending case via the persistent decision API if it doesn't already exist.
    """
    payload = {
        "case_id": "hub_review_demo_case",
        "probable_stemi": True,
        "stemi_probability": 0.92,
        "symptom_onset_time": "2026-04-09T09:02:00",
        "ecg_time": "2026-04-09T09:26:00",
        "pulse_bpm": 104,
        "systolic_bp": 120,
        "diastolic_bp": 80,
        "spo2": 97,
        "primary_pci_available_within_target": False,
        "absolute_contraindications": [],
        "relative_contraindications": ["current_anticoagulant_use"],
        "missing_critical_data": [],
    }
    try:
        _http_post_json(f"{base}/evaluate", payload)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Failed creating demo case through persistent API: {e.read().decode('utf-8', 'ignore')}") from e


def _run_real_http_self_test() -> None:
    print("=" * 100)
    print("REAL HUB REVIEW HTTP SELF-TEST START")
    print(f"DB PATH: {os.environ.get('STEMI_DB_PATH', str(DEFAULT_DB_PATH))}")

    import uvicorn

    # Start persistent decision API first so the demo case can be created via real HTTP.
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

    decision_base = "http://127.0.0.1:8012"
    for _ in range(50):
        try:
            _http_get_json(f"{decision_base}/health")
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Persistent decision API did not start in time.")

    _ensure_demo_case_exists(decision_base)

    # Now start hub review API.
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

    hub_base = "http://127.0.0.1:8013"
    for _ in range(50):
        try:
            health_json = _http_get_json(f"{hub_base}/health")
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Hub review API did not start in time.")

    print("-" * 100)
    print("HEALTH")
    print(json.dumps(health_json, indent=2, ensure_ascii=False))

    pending = _http_get_json(f"{hub_base}/hub/pending-cases")
    print("-" * 100)
    print("GET /hub/pending-cases")
    print(json.dumps(pending, indent=2, ensure_ascii=False))

    review_payload = {
        "reviewer_name": "Dr. Meera Rao",
        "reviewer_role": "Hub Cardiologist",
        "decision": "reject_thrombolysis",
        "remarks": "Relative anticoagulant risk present. Review at hub and transfer immediately.",
        "approved_thrombolysis": False,
    }
    reviewed = _http_post_json(f"{hub_base}/hub/cases/hub_review_demo_case/review", review_payload)
    print("-" * 100)
    print("POST /hub/cases/{case_id}/review")
    print(json.dumps(reviewed, indent=2, ensure_ascii=False))

    fetched_review = _http_get_json(f"{hub_base}/hub/cases/hub_review_demo_case/review")
    print("-" * 100)
    print("GET /hub/cases/{case_id}/review")
    print(json.dumps(fetched_review, indent=2, ensure_ascii=False))

    pending_after = _http_get_json(f"{hub_base}/hub/pending-cases")
    print("-" * 100)
    print("GET /hub/pending-cases (after review)")
    print(json.dumps(pending_after, indent=2, ensure_ascii=False))

    hub_server.should_exit = True
    persistent_server.should_exit = True
    hub_thread.join(timeout=3)
    persistent_thread.join(timeout=3)

    print("=" * 100)
    print("REAL HUB REVIEW HTTP SELF-TEST END")


if __name__ == "__main__":
    _run_real_http_self_test()

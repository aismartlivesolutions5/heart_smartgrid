
from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException


# Ensure same-folder imports work if user runs from another CWD.
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


APP_TITLE = "STEMI Case Journey API"
DEFAULT_DB_PATH = BASE_DIR / "stemi_cases.sqlite3"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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


class CaseJourneyStore:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = str(db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _get_case_row(self, case_id: str) -> sqlite3.Row | None:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT case_id, payload_json, status, created_at, updated_at
                FROM cases
                WHERE case_id = ?
                LIMIT 1
                """,
                (case_id,),
            ).fetchone()

    def _get_latest_evaluation_row(self, case_id: str) -> sqlite3.Row | None:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT evaluation_id, case_id, decision_code, headline, result_json, created_at
                FROM evaluations
                WHERE case_id = ?
                ORDER BY evaluation_id DESC
                LIMIT 1
                """,
                (case_id,),
            ).fetchone()

    def _get_latest_hub_review_row(self, case_id: str) -> sqlite3.Row | None:
        with self._connect() as conn:
            return conn.execute(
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

    def _get_latest_final_action_row(self, case_id: str) -> sqlite3.Row | None:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT final_action_id, case_id, action_code, action_label,
                       performed_by, notes, performed_at
                FROM final_actions
                WHERE case_id = ?
                ORDER BY final_action_id DESC
                LIMIT 1
                """,
                (case_id,),
            ).fetchone()

    def get_case_journey(self, case_id: str) -> dict[str, Any] | None:
        case_row = self._get_case_row(case_id)
        if case_row is None:
            return None

        case_payload = json.loads(case_row["payload_json"])
        evaluation_row = self._get_latest_evaluation_row(case_id)
        hub_review_row = self._get_latest_hub_review_row(case_id)
        final_action_row = self._get_latest_final_action_row(case_id)

        latest_evaluation = None
        if evaluation_row is not None:
            latest_evaluation = {
                "evaluation_id": int(evaluation_row["evaluation_id"]),
                "case_id": evaluation_row["case_id"],
                "decision_code": evaluation_row["decision_code"],
                "headline": evaluation_row["headline"],
                "result": json.loads(evaluation_row["result_json"]),
                "created_at": evaluation_row["created_at"],
            }

        latest_hub_review = None
        if hub_review_row is not None:
            latest_hub_review = {
                "review_id": int(hub_review_row["review_id"]),
                "case_id": hub_review_row["case_id"],
                "reviewer_name": hub_review_row["reviewer_name"],
                "reviewer_role": hub_review_row["reviewer_role"],
                "decision": hub_review_row["decision"],
                "remarks": hub_review_row["remarks"],
                "approved_thrombolysis": None
                if hub_review_row["approved_thrombolysis"] is None
                else bool(hub_review_row["approved_thrombolysis"]),
                "reviewed_at": hub_review_row["reviewed_at"],
            }

        latest_final_action = None
        if final_action_row is not None:
            latest_final_action = {
                "final_action_id": int(final_action_row["final_action_id"]),
                "case_id": final_action_row["case_id"],
                "action_code": final_action_row["action_code"],
                "action_label": final_action_row["action_label"],
                "performed_by": final_action_row["performed_by"],
                "notes": final_action_row["notes"],
                "performed_at": final_action_row["performed_at"],
            }

        journey_stage = self._compute_journey_stage(
            case_status=case_row["status"],
            evaluation=latest_evaluation,
            hub_review=latest_hub_review,
            final_action=latest_final_action,
        )

        return {
            "case": {
                "case_id": case_row["case_id"],
                "payload": case_payload,
                "status": case_row["status"],
                "created_at": case_row["created_at"],
                "updated_at": case_row["updated_at"],
            },
            "latest_evaluation": latest_evaluation,
            "latest_hub_review": latest_hub_review,
            "latest_final_action": latest_final_action,
            "journey_stage": journey_stage,
        }

    def _compute_journey_stage(
        self,
        *,
        case_status: str,
        evaluation: dict[str, Any] | None,
        hub_review: dict[str, Any] | None,
        final_action: dict[str, Any] | None,
    ) -> str:
        if case_status == "closed":
            return "closed"

        if final_action is not None:
            action_code = final_action["action_code"]
            if action_code == "case_closed":
                return "closed"
            return "completed_not_closed"

        if evaluation is None:
            return "created_no_evaluation"

        decision_code = evaluation["decision_code"]

        if decision_code in {"hub_review_required", "eligible_after_hub_approval"}:
            if hub_review is None:
                return "awaiting_hub_review"
            return "awaiting_spoke_action"

        if decision_code in {"repeat_ecg_observe", "do_not_thrombolyse_at_spoke", "transfer_for_primary_pci"}:
            return "awaiting_spoke_action"

        return "in_progress"

    def get_full_timeline(self, case_id: str) -> list[dict[str, Any]] | None:
        if self._get_case_row(case_id) is None:
            return None

        events: list[dict[str, Any]] = []

        case_row = self._get_case_row(case_id)
        if case_row is not None:
            events.append(
                {
                    "event_type": "case_created",
                    "case_id": case_row["case_id"],
                    "status": case_row["status"],
                    "created_at": case_row["created_at"],
                    "updated_at": case_row["updated_at"],
                }
            )

        with self._connect() as conn:
            eval_rows = conn.execute(
                """
                SELECT evaluation_id, case_id, decision_code, headline, result_json, created_at
                FROM evaluations
                WHERE case_id = ?
                ORDER BY evaluation_id ASC
                """,
                (case_id,),
            ).fetchall()

            for row in eval_rows:
                events.append(
                    {
                        "event_type": "evaluation_saved",
                        "evaluation_id": int(row["evaluation_id"]),
                        "case_id": row["case_id"],
                        "decision_code": row["decision_code"],
                        "headline": row["headline"],
                        "created_at": row["created_at"],
                        "result": json.loads(row["result_json"]),
                    }
                )

            review_rows = conn.execute(
                """
                SELECT review_id, case_id, reviewer_name, reviewer_role, decision,
                       remarks, approved_thrombolysis, reviewed_at
                FROM hub_reviews
                WHERE case_id = ?
                ORDER BY review_id ASC
                """,
                (case_id,),
            ).fetchall()

            for row in review_rows:
                events.append(
                    {
                        "event_type": "hub_review_saved",
                        "review_id": int(row["review_id"]),
                        "case_id": row["case_id"],
                        "reviewer_name": row["reviewer_name"],
                        "reviewer_role": row["reviewer_role"],
                        "decision": row["decision"],
                        "remarks": row["remarks"],
                        "approved_thrombolysis": None
                        if row["approved_thrombolysis"] is None
                        else bool(row["approved_thrombolysis"]),
                        "created_at": row["reviewed_at"],
                    }
                )

            final_rows = conn.execute(
                """
                SELECT final_action_id, case_id, action_code, action_label,
                       performed_by, notes, performed_at
                FROM final_actions
                WHERE case_id = ?
                ORDER BY final_action_id ASC
                """,
                (case_id,),
            ).fetchall()

            for row in final_rows:
                events.append(
                    {
                        "event_type": "final_action_saved",
                        "final_action_id": int(row["final_action_id"]),
                        "case_id": row["case_id"],
                        "action_code": row["action_code"],
                        "action_label": row["action_label"],
                        "performed_by": row["performed_by"],
                        "notes": row["notes"],
                        "created_at": row["performed_at"],
                    }
                )

        events.sort(key=lambda x: (x.get("created_at") or "", x["event_type"]))
        return events

    def list_cases_by_stage(self, stage: str, limit: int = 50) -> list[dict[str, Any]]:
        if stage not in {
            "awaiting_hub_review",
            "awaiting_spoke_action",
            "completed_not_closed",
            "closed",
        }:
            raise ValueError("Invalid stage.")

        with self._connect() as conn:
            case_ids = [
                row["case_id"]
                for row in conn.execute(
                    """
                    SELECT case_id
                    FROM cases
                    ORDER BY updated_at DESC
                    LIMIT ?
                    """,
                    (max(int(limit) * 5, 50),),
                ).fetchall()
            ]

        out: list[dict[str, Any]] = []
        for case_id in case_ids:
            journey = self.get_case_journey(case_id)
            if not journey:
                continue
            if journey["journey_stage"] != stage:
                continue
            out.append(
                {
                    "case_id": journey["case"]["case_id"],
                    "status": journey["case"]["status"],
                    "journey_stage": journey["journey_stage"],
                    "created_at": journey["case"]["created_at"],
                    "updated_at": journey["case"]["updated_at"],
                    "payload": journey["case"].get("payload", {}),
                    "latest_evaluation": journey.get("latest_evaluation"),
                    "latest_decision_code": None
                    if journey["latest_evaluation"] is None
                    else journey["latest_evaluation"]["decision_code"],
                }
            )
            if len(out) >= int(limit):
                break

        return out


def get_store() -> CaseJourneyStore:
    db_path = Path(os.environ.get("STEMI_DB_PATH", str(DEFAULT_DB_PATH)))
    return CaseJourneyStore(db_path=db_path)


app = FastAPI(title=APP_TITLE)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "stemi-case-journey-api",
        "db_path": os.environ.get("STEMI_DB_PATH", str(DEFAULT_DB_PATH)),
    }


@app.get("/cases/{case_id}/journey")
def get_case_journey(case_id: str) -> dict[str, Any]:
    store = get_store()
    journey = store.get_case_journey(case_id)
    if journey is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    return journey


@app.get("/cases/{case_id}/full-timeline")
def get_case_full_timeline(case_id: str) -> dict[str, Any]:
    store = get_store()
    timeline = store.get_full_timeline(case_id)
    if timeline is None:
        raise HTTPException(status_code=404, detail="Timeline not found.")
    return {"timeline": timeline, "count": len(timeline)}


@app.get("/queues/{stage}")
def get_cases_by_stage(stage: str, limit: int = 50) -> dict[str, Any]:
    try:
        store = get_store()
        items = store.list_cases_by_stage(stage, limit=limit)
        return {"items": items, "count": len(items), "stage": stage}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


def _ensure_demo_data() -> None:
    """
    Create 4 real cases across the workflow using existing APIs:
    - awaiting_hub_review
    - awaiting_spoke_action
    - completed_not_closed
    - closed
    """
    decision_base = "http://127.0.0.1:8012"
    hub_base = "http://127.0.0.1:8013"
    final_base = "http://127.0.0.1:8014"

    # 1) awaiting_hub_review
    _http_post_json(
        f"{decision_base}/evaluate",
        {
            "case_id": "journey_awaiting_hub_case",
            "probable_stemi": True,
            "stemi_probability": 0.93,
            "symptom_onset_time": "2026-04-09T09:00:00",
            "ecg_time": "2026-04-09T09:22:00",
            "pulse_bpm": 102,
            "systolic_bp": 117,
            "diastolic_bp": 77,
            "spo2": 98,
            "primary_pci_available_within_target": False,
            "absolute_contraindications": [],
            "relative_contraindications": ["current_anticoagulant_use"],
            "missing_critical_data": [],
        },
    )

    # 2) awaiting_spoke_action
    _http_post_json(
        f"{decision_base}/evaluate",
        {
            "case_id": "journey_awaiting_spoke_case",
            "probable_stemi": True,
            "stemi_probability": 0.96,
            "symptom_onset_time": "2026-04-09T09:01:00",
            "ecg_time": "2026-04-09T09:23:00",
            "pulse_bpm": 104,
            "systolic_bp": 119,
            "diastolic_bp": 79,
            "spo2": 98,
            "primary_pci_available_within_target": False,
            "absolute_contraindications": [],
            "relative_contraindications": [],
            "missing_critical_data": [],
        },
    )
    _http_post_json(
        f"{hub_base}/hub/cases/journey_awaiting_spoke_case/review",
        {
            "reviewer_name": "Dr. Kavya",
            "reviewer_role": "Hub Cardiologist",
            "decision": "approve_thrombolysis",
            "remarks": "Proceed as per protocol.",
            "approved_thrombolysis": True,
        },
    )

    # 3) completed_not_closed
    _http_post_json(
        f"{decision_base}/evaluate",
        {
            "case_id": "journey_completed_case",
            "probable_stemi": True,
            "stemi_probability": 0.95,
            "symptom_onset_time": "2026-04-09T09:02:00",
            "ecg_time": "2026-04-09T09:24:00",
            "pulse_bpm": 106,
            "systolic_bp": 118,
            "diastolic_bp": 78,
            "spo2": 98,
            "primary_pci_available_within_target": False,
            "absolute_contraindications": [],
            "relative_contraindications": [],
            "missing_critical_data": [],
        },
    )
    _http_post_json(
        f"{hub_base}/hub/cases/journey_completed_case/review",
        {
            "reviewer_name": "Dr. Nisha",
            "reviewer_role": "Hub Cardiologist",
            "decision": "approve_thrombolysis",
            "remarks": "Proceed.",
            "approved_thrombolysis": True,
        },
    )
    _http_post_json(
        f"{final_base}/cases/journey_completed_case/final-action",
        {
            "action_code": "thrombolysis_given_after_hub_approval",
            "performed_by": "Dr. Ravi",
            "notes": "Given at spoke after documented approval.",
        },
    )

    # 4) closed
    _http_post_json(
        f"{decision_base}/evaluate",
        {
            "case_id": "journey_closed_case",
            "probable_stemi": False,
            "stemi_probability": 0.20,
            "symptom_onset_time": "2026-04-09T09:03:00",
            "ecg_time": "2026-04-09T09:30:00",
            "pulse_bpm": 90,
            "systolic_bp": 124,
            "diastolic_bp": 82,
            "spo2": 99,
            "primary_pci_available_within_target": False,
            "absolute_contraindications": [],
            "relative_contraindications": [],
            "missing_critical_data": [],
        },
    )
    _http_post_json(
        f"{final_base}/cases/journey_closed_case/final-action",
        {
            "action_code": "case_closed",
            "performed_by": "Dr. Aparna",
            "notes": "Case reviewed and closed.",
        },
    )


def _run_real_http_self_test() -> None:
    print("=" * 100)
    print("REAL CASE JOURNEY HTTP SELF-TEST START")
    print(f"DB PATH: {os.environ.get('STEMI_DB_PATH', str(DEFAULT_DB_PATH))}")

    import uvicorn

    # Start dependent services first.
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

    for _ in range(60):
        try:
            _http_get_json("http://127.0.0.1:8012/health")
            _http_get_json("http://127.0.0.1:8013/health")
            _http_get_json("http://127.0.0.1:8014/health")
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Dependent APIs did not start in time.")

    _ensure_demo_data()

    journey_config = uvicorn.Config(
        "stemi_case_journey_api:app",
        host="127.0.0.1",
        port=8015,
        log_level="warning",
        reload=False,
    )
    journey_server = uvicorn.Server(journey_config)
    journey_thread = threading.Thread(target=journey_server.run, daemon=True)
    journey_thread.start()

    base = "http://127.0.0.1:8015"
    for _ in range(60):
        try:
            health_json = _http_get_json(f"{base}/health")
            break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Journey API did not start in time.")

    print("-" * 100)
    print("HEALTH")
    print(json.dumps(health_json, indent=2, ensure_ascii=False))

    print("-" * 100)
    print("GET /cases/{case_id}/journey")
    journey_json = _http_get_json(f"{base}/cases/journey_completed_case/journey")
    print(json.dumps(journey_json, indent=2, ensure_ascii=False))

    print("-" * 100)
    print("GET /cases/{case_id}/full-timeline")
    timeline_json = _http_get_json(f"{base}/cases/journey_completed_case/full-timeline")
    print(json.dumps(timeline_json, indent=2, ensure_ascii=False))

    for stage in [
        "awaiting_hub_review",
        "awaiting_spoke_action",
        "completed_not_closed",
        "closed",
    ]:
        print("-" * 100)
        print(f"GET /queues/{stage}")
        stage_json = _http_get_json(f"{base}/queues/{stage}")
        print(json.dumps(stage_json, indent=2, ensure_ascii=False))

    journey_server.should_exit = True
    final_server.should_exit = True
    hub_server.should_exit = True
    persistent_server.should_exit = True
    journey_thread.join(timeout=3)
    final_thread.join(timeout=3)
    hub_thread.join(timeout=3)
    persistent_thread.join(timeout=3)

    print("=" * 100)
    print("REAL CASE JOURNEY HTTP SELF-TEST END")


if __name__ == "__main__":
    _run_real_http_self_test()

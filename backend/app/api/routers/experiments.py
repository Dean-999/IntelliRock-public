"""
Experiment management endpoints.
When PI_BASE_URL is set, start/stop/current proxy to Pi (two-node).
Otherwise use local ExperimentManager (single-node).
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
import time

from app.domain.schemas import (
    ExperimentCreateRequest,
    ExperimentResponse,
    ExperimentListResponse,
)
from app.services.experiments.experiment_manager import ExperimentManager
from app.api.deps import get_experiments
from app.core.pi_client import PiUnreachable
from app.core import pi_client
from app.api.pi_responses import pi_unreachable_response

router = APIRouter(prefix="/experiments", tags=["experiments"])


def _pi_run_to_response(pi_run: dict) -> Optional[ExperimentResponse]:
    """Map Pi run/current or run/start response to ExperimentResponse."""
    run_id = pi_run.get("run_id")
    if not run_id:
        return None
    run = pi_run.get("run") or pi_run
    return ExperimentResponse(
        id=run_id,
        rock_type=run.get("rock_type", ""),
        phase=run.get("phase", "BASELINE"),
        started_at=run.get("started_at", time.time()),
        samples_count=run.get("samples_count", 0),
        notes=run.get("notes"),
    )


@router.get(
    "",
    response_model=ExperimentListResponse,
    summary="List experiments",
    description="Returns a list of all experiments. In two-node mode, list comes from Pi (if Pi exposes GET /run); otherwise local.",
)
async def list_experiments(
    manager: ExperimentManager = Depends(get_experiments),
) -> ExperimentListResponse:
    """
    List all experiments.
    In two-node mode Pi may expose GET /run; for now we use local list when Pi does not provide list.
    """
    experiments = manager.list_experiments()
    return ExperimentListResponse(
        experiments=[
            ExperimentResponse(
                id=exp["id"],
                rock_type=exp["rock_type"],
                phase=exp["phase"],
                started_at=exp["started_at"],
                samples_count=exp.get("samples_count", 0),
                notes=exp.get("notes"),
            )
            for exp in experiments
        ],
        total=len(experiments),
    )


@router.post(
    "",
    response_model=ExperimentResponse,
    summary="Create experiment",
    description="Create a new experiment. In two-node mode, Pi generates run_id and persists.",
)
async def create_experiment(
    request: ExperimentCreateRequest,
    manager: ExperimentManager = Depends(get_experiments),
) -> ExperimentResponse:
    """
    Create a new experiment.
    When PI_BASE_URL is set: proxy to Pi POST /run/start; return Pi run_id and started_at.
    Otherwise: use local ExperimentManager.
    """
    try:
        result = pi_client.run_start(rock_type=request.rock_type, notes=request.notes)
        run_id = result.get("run_id")
        started_at = result.get("started_at", time.time())
        return ExperimentResponse(
            id=run_id,
            rock_type=request.rock_type,
            phase="BASELINE",
            started_at=started_at,
            samples_count=0,
            notes=request.notes,
        )
    except PiUnreachable as e:
        if "not configured" in str(e).lower():
            pass
        else:
            return pi_unreachable_response()
    try:
        experiment = manager.create_experiment(
            rock_type=request.rock_type,
            notes=request.notes,
        )
        return ExperimentResponse(
            id=experiment["id"],
            rock_type=experiment["rock_type"],
            phase=experiment["phase"],
            started_at=experiment["started_at"],
            samples_count=0,
            notes=experiment.get("notes"),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get(
    "/current",
    summary="Get current experiment",
    description="Returns the currently active experiment, if any. In two-node mode from Pi.",
)
async def get_current_experiment(
    manager: ExperimentManager = Depends(get_experiments),
) -> dict:
    """
    Get the currently running experiment.
    When PI_BASE_URL is set: proxy to Pi GET /run/current; on PiUnreachable return pi_unreachable flag.
    Otherwise: use local manager.
    """
    try:
        result = pi_client.run_current()
        run_id = result.get("run_id")
        if not run_id:
            return {"experiment": None, "is_running": False}
        resp = _pi_run_to_response({"run_id": run_id, "run": result.get("run") or result})
        if not resp:
            return {"experiment": None, "is_running": False}
        return {
            "experiment": resp,
            "is_running": True,
        }
    except PiUnreachable as e:
        if "not configured" in str(e).lower():
            pass
        else:
            return {"experiment": None, "is_running": False, "pi_unreachable": True}
    current = manager.get_current_experiment()
    if current is None:
        return {"experiment": None, "is_running": False}
    return {
        "experiment": ExperimentResponse(
            id=current["id"],
            rock_type=current["rock_type"],
            phase=current["phase"],
            started_at=current["started_at"],
            samples_count=current.get("samples_count", 0),
            notes=current.get("notes"),
        ),
        "is_running": True,
    }


@router.post(
    "/{experiment_id}/stop",
    summary="Stop experiment",
    description="Stop a running experiment. In two-node mode, Pi stops and finalizes run.",
)
async def stop_experiment(
    experiment_id: str,
    manager: ExperimentManager = Depends(get_experiments),
) -> dict:
    """
    Stop a running experiment.
    When PI_BASE_URL is set: proxy to Pi POST /run/stop; return Pi response.
    Otherwise: use local manager.
    """
    try:
        result = pi_client.run_stop(run_id=experiment_id)
        return {
            "message": result.get("message", f"Experiment {experiment_id} stopped"),
            "timestamp": time.time(),
            "run_id": result.get("run_id", experiment_id),
            "stopped_at": result.get("stopped_at", time.time()),
        }
    except PiUnreachable as e:
        if "not configured" in str(e).lower():
            pass
        else:
            return pi_unreachable_response()
    try:
        manager.stop_experiment(experiment_id)
        return {
            "message": f"Experiment {experiment_id} stopped",
            "timestamp": time.time(),
        }
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

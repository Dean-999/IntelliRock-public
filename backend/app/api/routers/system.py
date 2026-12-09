"""
System state endpoints.
In two-node mode (PI_BASE_URL set), proxies Pi GET /api/system/fsm and adapts to frontend shape.
Otherwise uses local StateStore.
"""
from fastapi import APIRouter, Depends
import time

from app.domain.schemas import SystemStateResponse
from app.domain.enums import SystemMode, BaselineStatus
from app.core.state_store import StateStore
from app.core.scheduler import SamplingScheduler, get_scheduler
from app.core import pi_client
from app.core.pi_client import PiUnreachable
from app.api.deps import get_store
from app.api.pi_responses import pi_unreachable_response

router = APIRouter(prefix="/system", tags=["system"])


def _pi_state_to_system_response(pi_state: dict) -> SystemStateResponse:
    """Adapt Pi /api/system/fsm to SystemStateResponse (mode, baseline, timestamp)."""
    mode_str = (pi_state.get("mode") or pi_state.get("fsm_state") or "IDLE").upper()
    baseline_str = (pi_state.get("baseline_status") or "UNKNOWN").upper()
    running_states = ("RUNNING", "BASELINE", "MEASUREMENT")
    mode = SystemMode.RUNNING if mode_str in running_states else SystemMode.IDLE
    return SystemStateResponse(
        mode=mode,
        baseline=BaselineStatus(baseline_str) if baseline_str in ("VALID", "INVALID", "UNKNOWN") else BaselineStatus.UNKNOWN,
        timestamp=float(pi_state.get("timestamp", time.time())),
    )


@router.get(
    "/state",
    response_model=SystemStateResponse,
    summary="Get system state",
    description="Returns the current system operating state. In two-node mode proxies Pi /api/system/fsm.",
)
async def get_system_state(
    store: StateStore = Depends(get_store),
):
    """
    Get the current system state.
    When PI_BASE_URL is set: proxy Pi GET /api/system/fsm and adapt to SystemStateResponse.
    Otherwise: use local StateStore.
    """
    try:
        pi_state = pi_client.get_state()
        return _pi_state_to_system_response(pi_state)
    except PiUnreachable as e:
        if "not configured" in str(e).lower():
            pass
        else:
            return pi_unreachable_response()
    state = store.get_system_state()
    return SystemStateResponse(
        mode=state.mode,
        baseline=state.baseline_status,
        timestamp=time.time(),
    )


@router.get(
    "/stats",
    summary="Get system statistics",
    description="Returns detailed system statistics."
)
async def get_system_stats(
    store: StateStore = Depends(get_store),
) -> dict:
    """
    Get detailed system statistics.
    
    Returns:
        Store and scheduler statistics.
    """
    scheduler = get_scheduler()
    
    return {
        "store": store.get_stats(),
        "scheduler": scheduler.get_stats(),
        "timestamp": time.time(),
    }


@router.post(
    "/mode/{mode}",
    summary="Set system mode",
    description="Change the system operating mode."
)
async def set_system_mode(
    mode: SystemMode,
    store: StateStore = Depends(get_store),
) -> dict:
    """
    Set the system mode.
    
    Args:
        mode: New mode (IDLE or RUNNING).
        
    Returns:
        Updated mode status.
    """
    store.set_mode(mode)
    
    return {
        "mode": mode.value,
        "message": f"Mode set to {mode.value}",
        "timestamp": time.time(),
    }

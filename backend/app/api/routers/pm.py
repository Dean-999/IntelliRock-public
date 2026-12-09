"""
PM (Particulate Matter) sensor endpoints.
In two-node mode (PI_BASE_URL set), derives PM from Pi GET /api/system/fsm (pm25).
Otherwise uses local StateStore.
"""
from fastapi import APIRouter, Depends
import time

from app.domain.schemas import PMResponse, PMValue
from app.core.state_store import StateStore
from app.core import pi_client
from app.core.pi_client import PiUnreachable
from app.api.deps import get_store
from app.api.pi_responses import pi_unreachable_response

router = APIRouter(prefix="/pm", tags=["pm"])


@router.get(
    "/current",
    response_model=PMResponse,
    summary="Get current PM2.5 reading",
    description="Returns the latest PM2.5 concentration reading. In two-node mode from Pi /api/system/fsm.",
)
async def get_current_pm(
    store: StateStore = Depends(get_store),
):
    """
    Get the current PM2.5 reading.
    When PI_BASE_URL is set: proxy Pi GET /api/system/fsm and use pm25, timestamp.
    Otherwise: use local StateStore.
    """
    try:
        pi_state = pi_client.get_state()
        pm25 = float(pi_state.get("pm25", 0.0))
        ts = float(pi_state.get("timestamp", time.time()))
        return PMResponse(
            pm25=PMValue(value=round(pm25, 1), unit="ug/m3"),
            timestamp=ts,
        )
    except PiUnreachable as e:
        if "not configured" in str(e).lower():
            pass
        else:
            return pi_unreachable_response()
    latest = store.get_latest()
    if latest is None:
        return PMResponse(
            pm25=PMValue(value=0.0, unit="ug/m3"),
            timestamp=time.time(),
        )
    return PMResponse(
        pm25=PMValue(value=round(latest.pm25, 1), unit="ug/m3"),
        timestamp=latest.timestamp,
    )


@router.get(
    "/history",
    summary="Get PM2.5 history",
    description="Returns recent PM2.5 readings within a time window."
)
async def get_pm_history(
    window_seconds: int = 60,
    store: StateStore = Depends(get_store),
) -> dict:
    """
    Get PM2.5 history within a time window.
    
    Args:
        window_seconds: How far back to look (default 60s).
        
    Returns:
        List of PM2.5 readings with timestamps.
    """
    samples = store.get_samples_in_window(window_seconds)
    
    return {
        "values": [
            {
                "pm25": round(s.pm25, 1),
                "timestamp": s.timestamp,
            }
            for s in samples
        ],
        "count": len(samples),
        "window_seconds": window_seconds,
    }

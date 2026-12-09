"""
Health check endpoints.
"""
from fastapi import APIRouter, Depends

from app.domain.schemas import HealthResponse
from app.core.state_store import StateStore
from app.services.sensor_manager import SensorManager
from app.api.deps import get_store, get_sensors

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Returns OK if the service is running."
)
async def health_check() -> HealthResponse:
    """Simple health check endpoint."""
    return HealthResponse(status="ok")


@router.get(
    "/health/detailed",
    summary="Detailed health check",
    description="Returns detailed health information about all subsystems."
)
async def detailed_health_check(
    store: StateStore = Depends(get_store),
    sensors: SensorManager = Depends(get_sensors),
) -> dict:
    """Detailed health check with subsystem status."""
    return {
        "status": "ok",
        "subsystems": {
            "sensors": {
                "initialized": sensors.is_initialized,
                "using_mock": sensors.using_mock_sensors,
                **sensors.get_sensor_info(),
            },
            "state_store": {
                "size": store.size,
                "max_size": store.max_size,
                **store.get_stats(),
            },
        }
    }

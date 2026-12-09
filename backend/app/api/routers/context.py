"""
Context state endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException
import time

from app.domain.schemas import (
    ContextResponse,
    EnvironmentContext,
    ParameterValue,
    OptionalParameterValue,
    LightContext,
    LightValue,
)
from app.domain.enums import StabilityStatus, LightStatus, IntegrityStatus
from app.services.analysis.context_analyzer import ContextAnalyzer
from app.api.deps import get_analyzer

router = APIRouter(prefix="/context", tags=["context"])


@router.get(
    "/current",
    response_model=ContextResponse,
    summary="Get current context state",
    description="Returns the current environmental context including stability states."
)
async def get_current_context(
    analyzer: ContextAnalyzer = Depends(get_analyzer),
) -> ContextResponse:
    """
    Get the current scientific context state.
    
    Returns:
        Current environment, light, and integrity status.
    """
    context = analyzer.analyze()
    
    if context is None:
        # Return default values when no data available
        return ContextResponse(
            environment=EnvironmentContext(
                temperature=ParameterValue(
                    value=0.0,
                    unit="C",
                    status=StabilityStatus.STABLE,
                ),
                humidity=ParameterValue(
                    value=0.0,
                    unit="%",
                    status=StabilityStatus.STABLE,
                ),
                pressure=OptionalParameterValue(
                    value=None,
                    unit="hPa",
                    status=StabilityStatus.STABLE,
                    optional=True,
                ),
            ),
            light=LightContext(
                lux=LightValue(value=0.0, unit="lux"),
                delta_lux=LightValue(value=0.0, unit="lux"),
                window_seconds=10,
                status=LightStatus.CONSISTENT,
            ),
            integrity=IntegrityStatus.VALID,
            timestamp=time.time(),
        )
    
    return ContextResponse(
        environment=EnvironmentContext(
            temperature=ParameterValue(
                value=round(context.temperature, 2),
                unit="C",
                status=StabilityStatus(context.temp_status),
            ),
            humidity=ParameterValue(
                value=round(context.humidity, 2),
                unit="%",
                status=StabilityStatus(context.humidity_status),
            ),
            pressure=OptionalParameterValue(
                value=round(context.pressure, 2) if context.pressure else None,
                unit="hPa",
                status=StabilityStatus(context.pressure_status),
                optional=True,
            ),
        ),
        light=LightContext(
            lux=LightValue(value=round(context.lux, 2), unit="lux"),
            delta_lux=LightValue(value=round(context.delta_lux, 2), unit="lux"),
            window_seconds=context.window_seconds,
            status=LightStatus(context.light_status),
        ),
        integrity=IntegrityStatus(context.integrity),
        timestamp=context.timestamp,
    )

"""
Config proxy endpoints.
In two-node mode (PI_BASE_URL set), proxies Pi GET /config/current,
POST /config/validate, PUT /config. When Pi not configured, returns 503.
"""
from fastapi import APIRouter
from typing import Any

from app.core import pi_client
from app.core.pi_client import PiUnreachable
from app.api.pi_responses import pi_unreachable_response

router = APIRouter(tags=["config"])


@router.get(
    "/current",
    summary="Get active config",
    description="Returns active config from Pi (config/current). In two-node mode only.",
)
async def get_config_current() -> dict[str, Any]:
    """
    Proxy Pi GET /config/current.
    When PI_BASE_URL not set: 503 pi_unreachable.
    """
    try:
        return pi_client.config_current()
    except PiUnreachable:
        return pi_unreachable_response()


@router.post(
    "/validate",
    summary="Validate config",
    description="Validate candidate config on Pi without applying.",
)
async def validate_config(body: dict[str, Any]) -> dict[str, Any]:
    """
    Proxy Pi POST /config/validate.
    When PI_BASE_URL not set: 503 pi_unreachable.
    """
    try:
        return pi_client.config_validate(body)
    except PiUnreachable:
        return pi_unreachable_response()


@router.put(
    "/",
    summary="Apply config",
    description="Apply and persist config on Pi.",
)
async def apply_config(body: dict[str, Any]) -> dict[str, Any]:
    """
    Proxy Pi PUT /config.
    When PI_BASE_URL not set: 503 pi_unreachable.
    """
    try:
        return pi_client.config_apply(body)
    except PiUnreachable:
        return pi_unreachable_response()

"""
Shared responses for Pi proxy endpoints.
When Pi is unreachable or not configured, return 503 with pi_unreachable flag.
"""
from fastapi.responses import JSONResponse


def pi_unreachable_response() -> JSONResponse:
    """Return 503 with detail and pi_unreachable: true."""
    return JSONResponse(
        status_code=503,
        content={"detail": "pi_unreachable", "pi_unreachable": True},
    )

"""
Feedback proxy endpoints.
In two-node mode (PI_BASE_URL set), proxies Pi POST /feedback/submit.
When Pi not configured, returns 503.
"""
from fastapi import APIRouter
from typing import Any, Optional
from pydantic import BaseModel, Field

from app.core import pi_client
from app.core.pi_client import PiUnreachable
from app.api.pi_responses import pi_unreachable_response

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackSubmitRequest(BaseModel):
    """Request body for POST /api/feedback/submit."""
    notes: str = Field(..., min_length=1, description="Feedback notes")
    label: Optional[str] = None
    flags: Optional[Any] = None
    run_id: Optional[str] = None


@router.post(
    "/submit",
    summary="Submit feedback",
    description="Persist feedback on Pi (run folder or logs). In two-node mode only.",
)
async def submit_feedback(body: FeedbackSubmitRequest) -> dict[str, Any]:
    """
    Proxy Pi POST /feedback/submit.
    When PI_BASE_URL not set: 503 pi_unreachable.
    """
    try:
        result = pi_client.feedback_submit(
            notes=body.notes,
            label=body.label,
            flags=body.flags,
            run_id=body.run_id,
        )
        return result
    except PiUnreachable:
        return pi_unreachable_response()

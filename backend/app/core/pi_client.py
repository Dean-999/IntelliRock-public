"""
Pi API client for two-node operation.
Dashboard backend uses this to call IntelliRock-Pi (Node B) over HTTP.
When PI_BASE_URL is not set, all methods return None or raise PiUnreachable.
See docs/PI_API_SPEC.md and DASHBOARD_TO_PI_MAPPING.md.
"""
from __future__ import annotations

import os
import httpx
from typing import Any, Optional

from app.logging_config import get_logger

logger = get_logger(__name__)

# Timeouts (seconds) per PI_API_SPEC / DASHBOARD_TO_PI_MAPPING
TIMEOUT_HEALTH = 5.0
TIMEOUT_STATE = 10.0
TIMEOUT_RUN = 30.0
TIMEOUT_CONFIG = 15.0
TIMEOUT_FEEDBACK = 10.0


class PiUnreachable(Exception):
    """Raised when Pi does not respond or returns 5xx."""
    pass


def _base() -> Optional[str]:
    """Pi base URL from env (runtime); None if not configured."""
    url = os.getenv("PI_BASE_URL")
    return (url.strip().rstrip("/") or None) if url else None


def _get(path: str, timeout: float = TIMEOUT_STATE) -> dict[str, Any]:
    base = _base()
    if not base:
        raise PiUnreachable("PI_BASE_URL not configured")
    url = f"{base.rstrip('/')}{path}"
    try:
        r = httpx.get(url, timeout=timeout)
        if r.status_code >= 500:
            logger.warning("Pi GET %s failed: %s %s", path, r.status_code, r.text)
            raise PiUnreachable(f"Pi returned {r.status_code}")
        r.raise_for_status()
        return r.json()
    except PiUnreachable:
        raise
    except httpx.HTTPStatusError:
        raise
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        logger.warning("Pi GET %s failed: %s", path, e)
        raise PiUnreachable(str(e)) from e


def _post(path: str, json: Optional[dict] = None, timeout: float = TIMEOUT_RUN) -> dict[str, Any]:
    base = _base()
    if not base:
        raise PiUnreachable("PI_BASE_URL not configured")
    url = f"{base.rstrip('/')}{path}"
    try:
        r = httpx.post(url, json=json or {}, timeout=timeout)
        if r.status_code >= 500:
            logger.warning("Pi POST %s failed: %s %s", path, r.status_code, r.text)
            raise PiUnreachable(f"Pi returned {r.status_code}")
        r.raise_for_status()
        return r.json()
    except PiUnreachable:
        raise
    except httpx.HTTPStatusError:
        raise
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        logger.warning("Pi POST %s failed: %s", path, e)
        raise PiUnreachable(str(e)) from e


def _put(path: str, json: Optional[dict] = None, timeout: float = TIMEOUT_CONFIG) -> dict[str, Any]:
    base = _base()
    if not base:
        raise PiUnreachable("PI_BASE_URL not configured")
    url = f"{base.rstrip('/')}{path}"
    try:
        r = httpx.put(url, json=json or {}, timeout=timeout)
        if r.status_code >= 500:
            logger.warning("Pi PUT %s failed: %s %s", path, r.status_code, r.text)
            raise PiUnreachable(f"Pi returned {r.status_code}")
        r.raise_for_status()
        return r.json()
    except PiUnreachable:
        raise
    except httpx.HTTPStatusError:
        raise
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        logger.warning("Pi PUT %s failed: %s", path, e)
        raise PiUnreachable(str(e)) from e


def is_configured() -> bool:
    """Return True if Pi base URL is set."""
    return _base() is not None


def health() -> dict[str, Any]:
    """GET /health (Pi liveness)."""
    return _get("/health", timeout=TIMEOUT_HEALTH)


def get_state() -> dict[str, Any]:
    """GET /api/system/fsm (Pi FSM state, PM, baseline)."""
    return _get("/api/system/fsm", timeout=TIMEOUT_STATE)


def run_start(rock_type: str, notes: Optional[str] = None) -> dict[str, Any]:
    """POST /api/runs/start."""
    return _post("/api/runs/start", json={"rock_type": rock_type, "notes": notes}, timeout=TIMEOUT_RUN)


def run_stop(run_id: Optional[str] = None) -> dict[str, Any]:
    """POST /api/runs/stop."""
    return _post("/api/runs/stop", json={"run_id": run_id} if run_id else {}, timeout=TIMEOUT_RUN)


def run_current() -> dict[str, Any]:
    """GET /api/runs/current."""
    return _get("/api/runs/current", timeout=TIMEOUT_STATE)


def run_summary(run_id: str) -> dict[str, Any]:
    """GET /api/runs/{run_id}/summary."""
    return _get(f"/api/runs/{run_id}/summary", timeout=TIMEOUT_STATE)


def config_current() -> dict[str, Any]:
    """GET /api/config/current."""
    return _get("/api/config/current", timeout=TIMEOUT_CONFIG)


def config_validate(candidate: dict[str, Any]) -> dict[str, Any]:
    """POST /api/config/validate."""
    return _post("/api/config/validate", json=candidate, timeout=TIMEOUT_CONFIG)


def config_apply(candidate: dict[str, Any]) -> dict[str, Any]:
    """PUT /api/config."""
    return _put("/api/config", json=candidate, timeout=TIMEOUT_CONFIG)


def feedback_submit(notes: str, label: Optional[str] = None, flags: Optional[Any] = None, run_id: Optional[str] = None) -> dict[str, Any]:
    """POST /api/feedback/submit."""
    body: dict[str, Any] = {"notes": notes}
    if label is not None:
        body["label"] = label
    if flags is not None:
        body["flags"] = flags
    if run_id is not None:
        body["run_id"] = run_id
    return _post("/api/feedback/submit", json=body, timeout=TIMEOUT_FEEDBACK)

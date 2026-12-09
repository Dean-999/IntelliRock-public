"""
Tests for two-node proxy: routing, methods, payloads, and Pi-unreachable handling.
When PI_BASE_URL is not set: config/feedback return 503; system/pm use local behavior.
When Pi is mocked: system/state and pm/current proxy and adapt; config and feedback proxy.
When Pi unreachable: 503 with detail and pi_unreachable: true.
"""
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.core.state_store import reset_state_store
from app.core.pi_client import PiUnreachable


@pytest.fixture
def client():
    """Test client. PI_BASE_URL is not set by default (single-node)."""
    reset_state_store()
    return TestClient(app)


# --- Single-node: config and feedback return 503 when Pi not configured ---

def test_config_current_503_when_pi_not_configured(client):
    """GET /api/config/current returns 503 when PI_BASE_URL not set."""
    r = client.get("/api/config/current")
    assert r.status_code == 503
    data = r.json()
    assert data.get("detail") == "pi_unreachable"
    assert data.get("pi_unreachable") is True


def test_config_validate_503_when_pi_not_configured(client):
    """POST /api/config/validate returns 503 when Pi not configured."""
    r = client.post("/api/config/validate", json={"param": 1})
    assert r.status_code == 503
    assert r.json().get("pi_unreachable") is True


def test_config_apply_503_when_pi_not_configured(client):
    """PUT /api/config returns 503 when Pi not configured."""
    r = client.put("/api/config", json={"param": 1})
    assert r.status_code == 503
    assert r.json().get("pi_unreachable") is True


def test_feedback_submit_503_when_pi_not_configured(client):
    """POST /api/feedback/submit returns 503 when Pi not configured."""
    r = client.post("/api/feedback/submit", json={"notes": "test"})
    assert r.status_code == 503
    assert r.json().get("pi_unreachable") is True


# --- Single-node: system/state and pm/current use local store ---

def test_system_state_local_when_pi_not_configured(client):
    """GET /api/system/state uses local StateStore when Pi not configured."""
    r = client.get("/api/system/state")
    assert r.status_code == 200
    data = r.json()
    assert "mode" in data
    assert "baseline" in data
    assert "timestamp" in data
    assert data["mode"] in ("IDLE", "RUNNING")
    assert data["baseline"] in ("VALID", "INVALID", "UNKNOWN")


def test_pm_current_local_when_pi_not_configured(client):
    """GET /api/pm/current uses local StateStore when Pi not configured."""
    r = client.get("/api/pm/current")
    assert r.status_code == 200
    data = r.json()
    assert "pm25" in data
    assert "timestamp" in data
    assert data["pm25"]["unit"] == "ug/m3"


# --- Two-node: system/state proxies Pi and adapts shape ---

def test_system_state_proxies_pi_when_configured(client):
    """GET /api/system/state proxies Pi /api/system/fsm and adapts to SystemStateResponse."""
    pi_state = {
        "fsm_state": "BASELINE",
        "mode": "RUNNING",
        "baseline_status": "VALID",
        "pm25": 12.3,
        "timestamp": 1706789012.0,
        "run_id": "r1",
    }
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.get_state", return_value=pi_state):
            r = client.get("/api/system/state")
    assert r.status_code == 200
    data = r.json()
    assert data["mode"] == "RUNNING"
    assert data["baseline"] == "VALID"
    assert data["timestamp"] == 1706789012.0


def test_system_state_503_when_pi_unreachable(client):
    """GET /api/system/state returns 503 with pi_unreachable when Pi unreachable."""
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.get_state", side_effect=PiUnreachable("timeout")):
            r = client.get("/api/system/state")
    assert r.status_code == 503
    data = r.json()
    assert data.get("detail") == "pi_unreachable"
    assert data.get("pi_unreachable") is True


# --- Two-node: pm/current derived from Pi state ---

def test_pm_current_from_pi_state_when_configured(client):
    """GET /api/pm/current uses Pi state (pm25, timestamp) when configured."""
    pi_state = {"pm25": 25.5, "timestamp": 1706789012.5}
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.get_state", return_value=pi_state):
            r = client.get("/api/pm/current")
    assert r.status_code == 200
    data = r.json()
    assert data["pm25"]["value"] == 25.5
    assert data["pm25"]["unit"] == "ug/m3"
    assert data["timestamp"] == 1706789012.5


def test_pm_current_503_when_pi_unreachable(client):
    """GET /api/pm/current returns 503 when Pi unreachable."""
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.get_state", side_effect=PiUnreachable("connection refused")):
            r = client.get("/api/pm/current")
    assert r.status_code == 503
    assert r.json().get("pi_unreachable") is True


# --- Two-node: config proxy methods and payloads ---

def test_config_current_proxies_pi(client):
    """GET /api/config/current proxies Pi GET /api/config/current."""
    pi_config = {"param": 42, "_meta": {"config_hash": "abc", "config_timestamp": 1706789000.0}}
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.config_current", return_value=pi_config):
            r = client.get("/api/config/current")
    assert r.status_code == 200
    data = r.json()
    assert data["param"] == 42
    assert data["_meta"]["config_hash"] == "abc"


def test_config_validate_proxies_pi(client):
    """POST /api/config/validate proxies Pi with body."""
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.config_validate", return_value={"valid": True}) as m:
            r = client.post("/api/config/validate", json={"grinding_duration": 60})
    assert r.status_code == 200
    assert r.json()["valid"] is True
    m.assert_called_once()
    call_arg = m.call_args[0][0]
    assert call_arg["grinding_duration"] == 60


def test_config_apply_proxies_pi(client):
    """PUT /api/config proxies Pi with body."""
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.config_apply", return_value={
            "accepted": True, "config_hash": "h1", "config_timestamp": 1706789000.0
        }) as m:
            r = client.put("/api/config", json={"threshold": 100})
    assert r.status_code == 200
    data = r.json()
    assert data["accepted"] is True
    assert data["config_hash"] == "h1"
    m.assert_called_once()
    assert m.call_args[0][0]["threshold"] == 100


def test_config_503_when_pi_unreachable(client):
    """Config endpoints return 503 when Pi unreachable."""
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.config_current", side_effect=PiUnreachable("timeout")):
            r = client.get("/api/config/current")
    assert r.status_code == 503
    assert r.json().get("pi_unreachable") is True


# --- Two-node: feedback proxy method and payload ---

def test_feedback_submit_proxies_pi(client):
    """POST /api/feedback/submit proxies Pi with notes, label, run_id."""
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.feedback_submit", return_value={
            "id": "fb1", "run_id": "r1", "recorded_at": 1706789012.0
        }) as m:
            r = client.post("/api/feedback/submit", json={
                "notes": "looks good",
                "label": "granite",
                "run_id": "r1",
            })
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == "fb1"
    assert data["run_id"] == "r1"
    m.assert_called_once()
    kwargs = m.call_args[1]
    assert kwargs["notes"] == "looks good"
    assert kwargs["label"] == "granite"
    assert kwargs["run_id"] == "r1"


def test_feedback_submit_503_when_pi_unreachable(client):
    """POST /api/feedback/submit returns 503 when Pi unreachable."""
    with patch("app.core.pi_client.is_configured", return_value=True):
        with patch("app.core.pi_client.feedback_submit", side_effect=PiUnreachable("timeout")):
            r = client.post("/api/feedback/submit", json={"notes": "test"})
    assert r.status_code == 503
    assert r.json().get("pi_unreachable") is True


def test_feedback_submit_validation_empty_notes(client):
    """POST /api/feedback/submit with empty notes returns 422 (validation)."""
    r = client.post("/api/feedback/submit", json={"notes": ""})
    assert r.status_code == 422

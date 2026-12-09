"""
Dashboard-side integration tests with mocked Pi API.
Verifies correct Pi client calls (method, path, body) and error handling.
See docs/DASHBOARD_TO_PI_MAPPING.md and PI_API_SPEC.md.
"""
import pytest
from unittest.mock import patch, MagicMock

from app.core.pi_client import (
    PiUnreachable,
    is_configured,
    health,
    get_state,
    run_start,
    run_stop,
    run_current,
    run_summary,
    config_current,
    config_validate,
    config_apply,
    feedback_submit,
)


@pytest.fixture
def pi_base_url():
    return "http://pi-test:8000"


@pytest.fixture
def mock_httpx_get():
    with patch("app.core.pi_client.httpx.get") as m:
        yield m


@pytest.fixture
def mock_httpx_post():
    with patch("app.core.pi_client.httpx.post") as m:
        yield m


@pytest.fixture
def mock_httpx_put():
    with patch("app.core.pi_client.httpx.put") as m:
        yield m


class TestPiClientConfigured:
    """When PI_BASE_URL is set, client is configured."""

    def test_is_configured_false_when_empty(self):
        with patch("app.core.pi_client._base", return_value=None):
            assert is_configured() is False

    def test_is_configured_true_when_set(self):
        with patch("app.core.pi_client._base", return_value="http://pi:8000"):
            assert is_configured() is True


class TestPiClientHealth:
    """GET /health: correct path and timeout."""

    def test_health_calls_get_health(self, mock_httpx_get, pi_base_url):
        with patch("app.core.pi_client._base", return_value=pi_base_url):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"status": "ok"}
            mock_resp.raise_for_status = MagicMock()
            mock_httpx_get.return_value = mock_resp

            result = health()
            assert result == {"status": "ok"}
            mock_httpx_get.assert_called_once()
            call_args = mock_httpx_get.call_args
            assert pi_base_url + "/health" in str(call_args[0][0])
            assert call_args[1]["timeout"] == 5.0


class TestPiClientGetState:
    """GET /api/system/fsm: correct path and schema."""

    def test_get_state_calls_get_fsm(self, mock_httpx_get, pi_base_url):
        with patch("app.core.pi_client._base", return_value=pi_base_url):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "fsm_state": "IDLE",
                "mode": "IDLE",
                "baseline_status": "UNKNOWN",
                "pm25": 0.0,
                "timestamp": 1706789012.0,
                "run_id": None,
            }
            mock_resp.raise_for_status = MagicMock()
            mock_httpx_get.return_value = mock_resp

            result = get_state()
            assert result["fsm_state"] == "IDLE"
            assert result["pm25"] == 0.0
            mock_httpx_get.assert_called_once()
            call_args = mock_httpx_get.call_args
            assert "/api/system/fsm" in str(call_args[0][0])
            assert call_args[1]["timeout"] == 10.0


class TestPiClientRunStart:
    """POST /api/runs/start: correct method, path, body."""

    def test_run_start_calls_post_with_body(self, mock_httpx_post, pi_base_url):
        with patch("app.core.pi_client._base", return_value=pi_base_url):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"run_id": "20250201_120000", "started_at": 1706789012.0, "message": "started"}
            mock_resp.raise_for_status = MagicMock()
            mock_httpx_post.return_value = mock_resp

            result = run_start(rock_type="granite", notes="test")
            assert result["run_id"] == "20250201_120000"
            mock_httpx_post.assert_called_once()
            call_args = mock_httpx_post.call_args
            assert "/api/runs/start" in str(call_args[0][0])
            assert call_args[1]["json"] == {"rock_type": "granite", "notes": "test"}
            assert call_args[1]["timeout"] == 30.0

    def test_run_start_raises_on_timeout(self, mock_httpx_post, pi_base_url):
        import httpx
        with patch("app.core.pi_client._base", return_value=pi_base_url):
            mock_httpx_post.side_effect = httpx.TimeoutException("timeout")
            with pytest.raises(PiUnreachable):
                run_start(rock_type="granite")


class TestPiClientRunStop:
    """POST /run/stop: correct body (optional run_id)."""

    def test_run_stop_with_run_id(self, mock_httpx_post, pi_base_url):
        with patch("app.core.pi_client._base", return_value=pi_base_url):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"run_id": "r1", "stopped_at": 1706789020.0, "message": "stopped"}
            mock_resp.raise_for_status = MagicMock()
            mock_httpx_post.return_value = mock_resp

            result = run_stop(run_id="r1")
            assert result["run_id"] == "r1"
            call_args = mock_httpx_post.call_args
            assert call_args[1]["json"] == {"run_id": "r1"}

    def test_run_stop_without_run_id(self, mock_httpx_post, pi_base_url):
        with patch("app.core.pi_client._base", return_value=pi_base_url):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"run_id": "r1", "stopped_at": 1706789020.0}
            mock_resp.raise_for_status = MagicMock()
            mock_httpx_post.return_value = mock_resp

            run_stop(run_id=None)
            call_args = mock_httpx_post.call_args
            assert call_args[1]["json"] == {}


class TestPiClientFeedbackSubmit:
    """POST /api/feedback/submit: correct body."""

    def test_feedback_submit_body(self, mock_httpx_post, pi_base_url):
        with patch("app.core.pi_client._base", return_value=pi_base_url):
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"id": "fb1", "run_id": "r1", "recorded_at": 1706789012.0}
            mock_resp.raise_for_status = MagicMock()
            mock_httpx_post.return_value = mock_resp

            result = feedback_submit(notes="note", label="granite", run_id="r1")
            assert result["id"] == "fb1"
            call_args = mock_httpx_post.call_args
            assert call_args[1]["json"]["notes"] == "note"
            assert call_args[1]["json"]["label"] == "granite"
            assert call_args[1]["json"]["run_id"] == "r1"
            assert "/api/feedback/submit" in str(call_args[0][0])


class TestPiClientUnreachable:
    """When Pi is not configured or HTTP fails, PiUnreachable is raised."""

    def test_health_raises_when_base_not_configured(self):
        with patch("app.core.pi_client._base", return_value=None):
            with pytest.raises(PiUnreachable):
                health()

    def test_get_state_raises_on_http_error(self, mock_httpx_get, pi_base_url):
        import httpx
        with patch("app.core.pi_client._base", return_value=pi_base_url):
            mock_httpx_get.side_effect = httpx.ConnectError("connection refused")
            with pytest.raises(PiUnreachable):
                get_state()

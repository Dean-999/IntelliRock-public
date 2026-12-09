"""
Tests for API contracts - ensures endpoints return required keys.
"""
import pytest
from fastapi.testclient import TestClient
import time

from app.main import app
from app.core.state_store import get_state_store, reset_state_store
from app.domain.models import RawSensorSample


@pytest.fixture
def client():
    """Create a test client."""
    # Reset state store for each test
    reset_state_store()
    return TestClient(app)


@pytest.fixture
def populated_store():
    """Populate the state store with test data."""
    store = get_state_store()
    base_time = time.time()
    
    for i in range(10):
        store.push(RawSensorSample(
            pm25=15.0 + i * 0.1,
            temperature=22.0 + i * 0.05,
            humidity=45.0 + i * 0.1,
            pressure=1013.0 + i * 0.01,
            lux=350.0 + i * 2,
            timestamp=base_time + i * 0.5,
        ))
    
    return store


class TestHealthEndpoint:
    """Tests for /api/health endpoint."""
    
    def test_health_returns_ok(self, client):
        """Health endpoint returns status ok."""
        response = client.get("/api/health")
        
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert data["status"] == "ok"
    
    def test_detailed_health(self, client):
        """Detailed health endpoint returns subsystem info."""
        response = client.get("/api/health/detailed")
        
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "subsystems" in data
        assert "sensors" in data["subsystems"]
        assert "state_store" in data["subsystems"]


class TestContextEndpoint:
    """Tests for /api/context/current endpoint."""
    
    def test_context_without_data(self, client):
        """Context endpoint returns default values without data."""
        response = client.get("/api/context/current")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check required top-level keys
        assert "environment" in data
        assert "light" in data
        assert "integrity" in data
        assert "timestamp" in data
    
    def test_context_with_data(self, client, populated_store):
        """Context endpoint returns proper structure with data."""
        response = client.get("/api/context/current")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check environment structure
        env = data["environment"]
        assert "temperature" in env
        assert "humidity" in env
        assert "pressure" in env
        
        # Check temperature structure
        temp = env["temperature"]
        assert "value" in temp
        assert "unit" in temp
        assert "status" in temp
        assert temp["unit"] == "C"
        assert temp["status"] in ["STABLE", "UNSTABLE"]
        
        # Check humidity structure
        humidity = env["humidity"]
        assert "value" in humidity
        assert "unit" in humidity
        assert "status" in humidity
        assert humidity["unit"] == "%"
        
        # Check pressure structure
        pressure = env["pressure"]
        assert "value" in pressure
        assert "unit" in pressure
        assert "status" in pressure
        assert pressure["unit"] == "hPa"
        assert "optional" in pressure
        
        # Check light structure
        light = data["light"]
        assert "lux" in light
        assert "delta_lux" in light
        assert "window_seconds" in light
        assert "status" in light
        assert light["status"] in ["CONSISTENT", "SHIFT_DETECTED"]
        
        # Check lux structure
        lux = light["lux"]
        assert "value" in lux
        assert "unit" in lux
        assert lux["unit"] == "lux"
        
        # Check integrity
        assert data["integrity"] in ["VALID", "COMPROMISED"]
        
        # Check timestamp is a float
        assert isinstance(data["timestamp"], float)


class TestPMEndpoint:
    """Tests for /api/pm/current endpoint."""
    
    def test_pm_without_data(self, client):
        """PM endpoint returns default values without data."""
        response = client.get("/api/pm/current")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "pm25" in data
        assert "timestamp" in data
    
    def test_pm_with_data(self, client, populated_store):
        """PM endpoint returns proper structure with data."""
        response = client.get("/api/pm/current")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check pm25 structure
        pm25 = data["pm25"]
        assert "value" in pm25
        assert "unit" in pm25
        assert pm25["unit"] == "ug/m3"
        assert isinstance(pm25["value"], float)
        
        # Check timestamp
        assert isinstance(data["timestamp"], float)
    
    def test_pm_history(self, client, populated_store):
        """PM history endpoint returns list of values."""
        response = client.get("/api/pm/history?window_seconds=60")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "values" in data
        assert "count" in data
        assert "window_seconds" in data
        assert isinstance(data["values"], list)


class TestSystemEndpoint:
    """Tests for /api/system/state endpoint."""
    
    def test_system_state(self, client):
        """System state endpoint returns required keys."""
        response = client.get("/api/system/state")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "mode" in data
        assert "baseline" in data
        assert "timestamp" in data
        
        assert data["mode"] in ["IDLE", "RUNNING"]
        assert data["baseline"] in ["VALID", "INVALID", "UNKNOWN"]
        assert isinstance(data["timestamp"], float)
    
    def test_system_stats(self, client, populated_store):
        """System stats endpoint returns store and scheduler info."""
        response = client.get("/api/system/stats")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "store" in data
        assert "scheduler" in data
        assert "timestamp" in data


class TestExperimentsEndpoint:
    """Tests for /api/experiments endpoints."""
    
    def test_list_experiments_empty(self, client):
        """Experiments list returns empty list initially."""
        response = client.get("/api/experiments")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "experiments" in data
        assert "total" in data
        assert isinstance(data["experiments"], list)
        assert data["total"] == 0
    
    def test_get_current_experiment_none(self, client):
        """Current experiment returns null when none running."""
        response = client.get("/api/experiments/current")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "experiment" in data
        assert "is_running" in data
        assert data["experiment"] is None
        assert data["is_running"] is False
    
    def test_create_experiment(self, client):
        """Can create a new experiment."""
        response = client.post(
            "/api/experiments",
            json={"rock_type": "granite", "notes": "Test experiment"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert "id" in data
        assert "rock_type" in data
        assert "phase" in data
        assert "started_at" in data
        assert data["rock_type"] == "granite"


class TestRootEndpoint:
    """Tests for root endpoint."""
    
    def test_root_returns_info(self, client):
        """Root endpoint returns API info."""
        response = client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "name" in data
        assert "version" in data
        assert "docs" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

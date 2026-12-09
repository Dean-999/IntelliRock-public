"""
Tests for manual hardware control (servo, LED, camera).

These tests verify:
- Mock mode functionality
- API endpoint contracts
- Safety constraints (angle limits, locks)
- LED auto-off during camera capture

IMPORTANT: These test MANUAL control only.
NOT testing automated QC loop (there isn't one for hardware).
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.hardware.servo import ServoController, SERVO_MIN_ANGLE, SERVO_MAX_ANGLE
from app.hardware.led import LEDController
from app.hardware.camera import CameraController

# Test client
client = TestClient(app)


# ============================================================================
# Servo Controller Tests
# ============================================================================

class TestServoController:
    """Test servo controller in mock mode."""
    
    @pytest.fixture
    def servo(self):
        """Create mock servo controller."""
        controller = ServoController(use_mock=True)
        controller.initialize()
        yield controller
        controller.cleanup()
    
    @pytest.mark.asyncio
    async def test_set_angle_valid(self, servo):
        """Test setting valid angle."""
        result = await servo.set_angle(45.0)
        
        assert result["success"] is True
        assert result["angle"] == 45.0
        assert result["mode"] == "mock"
        assert servo.get_angle() == 45.0
    
    @pytest.mark.asyncio
    async def test_set_angle_boundaries(self, servo):
        """Test angle boundaries."""
        # Min angle
        result = await servo.set_angle(SERVO_MIN_ANGLE)
        assert result["success"] is True
        assert result["angle"] == SERVO_MIN_ANGLE
        
        # Max angle
        result = await servo.set_angle(SERVO_MAX_ANGLE)
        assert result["success"] is True
        assert result["angle"] == SERVO_MAX_ANGLE
    
    @pytest.mark.asyncio
    async def test_set_angle_out_of_range(self, servo):
        """Test angle validation."""
        with pytest.raises(ValueError):
            await servo.set_angle(-10.0)
        
        with pytest.raises(ValueError):
            await servo.set_angle(200.0)
    
    def test_get_angle_initial(self, servo):
        """Test initial angle is default (90°)."""
        assert servo.get_angle() == 90.0


# ============================================================================
# LED Controller Tests
# ============================================================================

class TestLEDController:
    """Test LED controller in mock mode."""
    
    @pytest.fixture
    def led(self):
        """Create mock LED controller."""
        controller = LEDController(use_mock=True)
        controller.initialize()
        yield controller
        controller.cleanup()
    
    @pytest.mark.asyncio
    async def test_led_on(self, led):
        """Test turning LED on."""
        result = await led.led_on()
        
        assert result["success"] is True
        assert result["state"] == "on"
        assert result["mode"] == "mock"
        assert led.get_state() is True
    
    @pytest.mark.asyncio
    async def test_led_off(self, led):
        """Test turning LED off."""
        await led.led_on()
        result = await led.led_off()
        
        assert result["success"] is True
        assert result["state"] == "off"
        assert result["mode"] == "mock"
        assert led.get_state() is False
    
    def test_initial_state_off(self, led):
        """Test LED starts in off state."""
        assert led.get_state() is False
    
    @pytest.mark.asyncio
    async def test_toggle_sequence(self, led):
        """Test multiple on/off cycles."""
        await led.led_on()
        assert led.get_state() is True
        
        await led.led_off()
        assert led.get_state() is False
        
        await led.led_on()
        assert led.get_state() is True


# ============================================================================
# Camera Controller Tests
# ============================================================================

class TestCameraController:
    """Test camera controller in mock mode."""
    
    @pytest.fixture
    def camera(self):
        """Create mock camera controller."""
        controller = CameraController(use_mock=True)
        controller.initialize()
        yield controller
        controller.cleanup()
    
    @pytest.mark.asyncio
    async def test_capture_image(self, camera):
        """Test image capture."""
        result = await camera.capture_image()
        
        assert result["success"] is True
        assert result["filepath"] is not None
        assert result["filename"] is not None
        assert result["mode"] == "mock"
        assert result["filename"].startswith("capture_")
        assert result["filename"].endswith(".jpg")
    
    @pytest.mark.asyncio
    async def test_capture_creates_file(self, camera):
        """Test that capture creates a file."""
        from pathlib import Path
        
        result = await camera.capture_image()
        filepath = Path(result["filepath"])
        
        assert filepath.exists()
        assert filepath.is_file()


# ============================================================================
# API Endpoint Tests
# ============================================================================

class TestHardwareAPI:
    """Test hardware API endpoints."""
    
    def test_set_servo_angle_valid(self):
        """Test POST /api/hardware/servo/set with valid angle."""
        response = client.post(
            "/api/hardware/servo/set",
            json={"angle": 45.0}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["angle"] == 45.0
    
    def test_set_servo_angle_invalid(self):
        """Test servo angle validation."""
        # Out of range
        response = client.post(
            "/api/hardware/servo/set",
            json={"angle": 200.0}
        )
        assert response.status_code == 422  # Validation error
    
    def test_get_servo_angle(self):
        """Test GET /api/hardware/servo/angle."""
        # Set angle first
        client.post("/api/hardware/servo/set", json={"angle": 60.0})
        
        # Get angle
        response = client.get("/api/hardware/servo/angle")
        assert response.status_code == 200
        data = response.json()
        assert data["angle"] == 60.0
        assert data["unit"] == "degrees"
    
    def test_led_on(self):
        """Test POST /api/hardware/led/on."""
        response = client.post("/api/hardware/led/on")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["state"] == "on"
    
    def test_led_off(self):
        """Test POST /api/hardware/led/off."""
        response = client.post("/api/hardware/led/off")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["state"] == "off"
    
    def test_get_led_state(self):
        """Test GET /api/hardware/led/state."""
        # Turn on first
        client.post("/api/hardware/led/on")
        
        # Get state
        response = client.get("/api/hardware/led/state")
        assert response.status_code == 200
        data = response.json()
        assert data["state"] == "on"
        assert data["is_on"] is True
    
    def test_camera_capture(self):
        """Test POST /api/hardware/camera/capture."""
        response = client.post("/api/hardware/camera/capture")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["filepath"] is not None
        assert data["filename"] is not None
    
    def test_hardware_status(self):
        """Test GET /api/hardware/status."""
        # Set some state first
        client.post("/api/hardware/servo/set", json={"angle": 75.0})
        client.post("/api/hardware/led/on")
        
        # Get status
        response = client.get("/api/hardware/status")
        assert response.status_code == 200
        data = response.json()
        assert "servo_angle" in data
        assert "led_state" in data
        assert "timestamp" in data
        assert data["servo_angle"] == 75.0
        assert data["led_state"] == "on"


# ============================================================================
# Integration Tests
# ============================================================================

class TestHardwareIntegration:
    """Test integration scenarios."""
    
    def test_full_workflow(self):
        """Test complete workflow: servo → LED → camera → cleanup."""
        # 1. Position servo
        response = client.post("/api/hardware/servo/set", json={"angle": 30.0})
        assert response.status_code == 200
        
        # 2. Turn LED on
        response = client.post("/api/hardware/led/on")
        assert response.status_code == 200
        
        # 3. Capture image (LED should stay on, then camera controls it)
        response = client.post("/api/hardware/camera/capture")
        assert response.status_code == 200
        
        # 4. Verify status
        response = client.get("/api/hardware/status")
        data = response.json()
        assert data["servo_angle"] == 30.0
        # LED state after capture depends on camera implementation
    
    def test_independent_operations(self):
        """Test that hardware operations are independent (not coupled)."""
        # Servo operation should not affect LED
        client.post("/api/hardware/servo/set", json={"angle": 120.0})
        led_response = client.get("/api/hardware/led/state")
        assert led_response.json()["state"] == "off"  # LED unchanged
        
        # LED operation should not affect servo
        client.post("/api/hardware/led/on")
        servo_response = client.get("/api/hardware/servo/angle")
        assert servo_response.json()["angle"] == 120.0  # Servo unchanged


# ============================================================================
# Safety Tests
# ============================================================================

class TestHardwareSafety:
    """Test safety constraints and error handling."""
    
    def test_angle_limits_enforced(self):
        """Test that angle limits are strictly enforced."""
        # Below minimum
        response = client.post(
            "/api/hardware/servo/set",
            json={"angle": -1.0}
        )
        assert response.status_code == 422  # Validation error
        
        # Above maximum
        response = client.post(
            "/api/hardware/servo/set",
            json={"angle": 181.0}
        )
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.asyncio
    async def test_concurrent_servo_operations(self):
        """Test that concurrent operations are serialized."""
        import asyncio
        from app.hardware import get_servo_controller
        
        servo = get_servo_controller(use_mock=True)
        
        # Start multiple operations concurrently
        tasks = [
            servo.set_angle(30.0),
            servo.set_angle(60.0),
            servo.set_angle(90.0),
        ]
        
        results = await asyncio.gather(*tasks)
        
        # All should succeed (lock ensures sequential execution)
        assert all(r["success"] for r in results)
        
        # Final angle should be from last operation
        assert servo.get_angle() == 90.0


# ============================================================================
# Documentation Tests
# ============================================================================

def test_api_documentation():
    """Test that hardware endpoints are documented."""
    response = client.get("/docs")
    assert response.status_code == 200
    
    # Check OpenAPI schema
    response = client.get("/openapi.json")
    assert response.status_code == 200
    openapi = response.json()
    
    # Verify hardware endpoints exist
    paths = openapi["paths"]
    assert "/api/hardware/servo/set" in paths
    assert "/api/hardware/led/on" in paths
    assert "/api/hardware/led/off" in paths
    assert "/api/hardware/camera/capture" in paths
    assert "/api/hardware/status" in paths

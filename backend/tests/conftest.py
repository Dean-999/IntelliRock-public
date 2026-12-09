"""
Pytest configuration and shared fixtures.
"""
import pytest
import sys
from pathlib import Path

# Add the app directory to the path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))


@pytest.fixture(autouse=True)
def reset_global_state():
    """Reset global state before each test."""
    from app.core.state_store import reset_state_store
    from app.services.analysis.context_analyzer import reset_context_analyzer
    from app.services.experiments.experiment_manager import reset_experiment_manager
    from app.services.analysis.thresholds import reset_thresholds
    from app.core.clock import reset_clock
    from app.services.material.prior_library import reset_prior_library
    from app.services.material.vision_provider import reset_vision_service
    from app.services.material.consistency import reset_consistency_checker
    from app.services.material.db import reset_material_database
    from app.hardware.servo import cleanup_servo
    from app.hardware.led import cleanup_led
    from app.hardware.camera import cleanup_camera

    # Reset hardware singletons so servo/LED/camera state does not leak between tests.
    cleanup_servo()
    cleanup_led()
    cleanup_camera()

    yield

    # Cleanup after test
    reset_state_store()
    reset_context_analyzer()
    reset_experiment_manager()
    reset_thresholds()
    reset_clock()
    reset_prior_library()
    reset_vision_service()
    reset_consistency_checker()
    reset_material_database()
    cleanup_servo()
    cleanup_led()
    cleanup_camera()

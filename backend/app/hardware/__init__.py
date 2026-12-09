"""
Manual Hardware Control Module for IntelliRock

IMPORTANT:
- This module provides MANUAL-ONLY hardware control via API endpoints
- NOT part of automated QC loop
- NOT triggered by scheduler or PM2.5 thresholds
- All actions require explicit API calls from dashboard

Hardware components:
- Servo: Grinder angle control
- LED: Camera illumination
- Camera: Image capture

Safety:
- Mock fallback when hardware unavailable
- Angle/state limits enforced
- Concurrency protection via locks
"""

from app.hardware.servo import ServoController, get_servo_controller
from app.hardware.led import LEDController, get_led_controller
from app.hardware.camera import CameraController, get_camera_controller

__all__ = [
    'ServoController',
    'LEDController',
    'CameraController',
    'get_servo_controller',
    'get_led_controller',
    'get_camera_controller',
]

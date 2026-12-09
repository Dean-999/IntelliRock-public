"""
Servo Controller - Manual Grinder Angle Control

MANUAL CONTROL ONLY:
- This is NOT an automated control loop
- NOT triggered by QC logic or PM2.5 readings
- Requires explicit API call for each movement

Hardware:
- Standard hobby servo (0-180°)
- PWM control via GPIO pin
- Mock fallback when hardware unavailable

Safety:
- Angle limits: 0° - 180°
- State locking to prevent concurrent operations
- Graceful cleanup on shutdown
"""

import asyncio
from typing import Optional
from app.logging_config import get_logger
from app.hardware.hardware_config import default_config

logger = get_logger(__name__)

# Load configuration (with validation)
config = default_config.servo
SERVO_GPIO_PIN = config.gpio_pin
SERVO_MIN_ANGLE = config.min_angle
SERVO_MAX_ANGLE = config.max_angle
SERVO_DEFAULT_ANGLE = config.default_angle


class ServoController:
    """
    Manual servo controller for grinder angle.
    
    NOT AUTOMATED - Manual control only via API calls.
    """
    
    def __init__(self, use_mock: bool = False):
        """
        Initialize servo controller.
        
        Args:
            use_mock: If True, use mock servo (no hardware).
        """
        self._servo = None
        self._current_angle = SERVO_DEFAULT_ANGLE
        self._lock = asyncio.Lock()
        self._use_mock = use_mock
        self._initialized = False
        
        logger.info(f"ServoController initializing (mock={use_mock})")
    
    def initialize(self) -> bool:
        """
        Initialize servo hardware.
        
        Returns:
            True if initialization successful.
        """
        if self._initialized:
            logger.warning("Servo already initialized")
            return True
        
        if self._use_mock:
            logger.info("Using MOCK servo (no hardware)")
            self._initialized = True
            return True
        
        try:
            # Try to import and initialize real hardware
            from gpiozero import Servo
            from gpiozero.pins.pigpio import PiGPIOFactory
            
            # Use pigpio for precise PWM control
            factory = PiGPIOFactory()
            
            self._servo = Servo(
                SERVO_GPIO_PIN,
                min_pulse_width=config.min_pulse_width_ms/1000,  # Convert ms to seconds
                max_pulse_width=config.max_pulse_width_ms/1000,  # Convert ms to seconds
                pin_factory=factory
            )
            
            # Set to default position
            self._set_hardware_angle(SERVO_DEFAULT_ANGLE)
            
            logger.info(f"Real servo initialized on GPIO {SERVO_GPIO_PIN}")
            self._initialized = True
            return True
            
        except Exception as e:
            logger.warning(f"Failed to initialize real servo: {e}")
            logger.info("Falling back to MOCK servo")
            self._use_mock = True
            self._initialized = True
            return True
    
    def _angle_to_servo_value(self, angle: float) -> float:
        """
        Convert angle (0-180°) to servo value (-1 to 1).
        
        gpiozero Servo uses -1 (min) to 1 (max) range.
        """
        # Map 0-180° to -1 to 1
        return (angle / 180.0) * 2.0 - 1.0
    
    def _set_hardware_angle(self, angle: float) -> None:
        """Set hardware servo to angle (internal use only)."""
        if self._use_mock:
            # Mock: just update state
            self._current_angle = angle
            logger.debug(f"MOCK servo set to {angle}°")
        else:
            if self._servo is None:
                raise RuntimeError("Servo not initialized")
            
            servo_value = self._angle_to_servo_value(angle)
            self._servo.value = servo_value
            self._current_angle = angle
            logger.debug(f"Hardware servo set to {angle}° (value={servo_value:.3f})")
    
    async def set_angle(self, angle: float) -> dict:
        """
        Set servo to specified angle.
        
        MANUAL CONTROL ONLY - Called via API endpoint.
        NOT part of automated QC loop.
        
        Args:
            angle: Target angle in degrees (0-180).
            
        Returns:
            Status dict with angle and success.
            
        Raises:
            ValueError: If angle out of range.
        """
        # Validate angle
        if not SERVO_MIN_ANGLE <= angle <= SERVO_MAX_ANGLE:
            raise ValueError(
                f"Angle {angle}° out of range "
                f"[{SERVO_MIN_ANGLE}°, {SERVO_MAX_ANGLE}°]"
            )
        
        async with self._lock:
            if not self._initialized:
                raise RuntimeError("Servo not initialized")
            
            logger.info(f"MANUAL: Setting servo angle to {angle}°")
            
            try:
                self._set_hardware_angle(angle)
                
                # Delay for servo to reach position (configurable)
                await asyncio.sleep(config.movement_delay_sec)
                
                return {
                    "success": True,
                    "angle": angle,
                    "mode": "mock" if self._use_mock else "hardware",
                    "message": f"Servo set to {angle}°"
                }
                
            except Exception as e:
                logger.error(f"Failed to set servo angle: {e}")
                return {
                    "success": False,
                    "angle": self._current_angle,
                    "mode": "mock" if self._use_mock else "hardware",
                    "error": str(e)
                }
    
    def get_angle(self) -> float:
        """
        Get current servo angle.
        
        Returns:
            Current angle in degrees.
        """
        return self._current_angle
    
    def cleanup(self) -> None:
        """Clean up servo resources."""
        if self._servo is not None:
            try:
                # Return to neutral position
                self._set_hardware_angle(SERVO_DEFAULT_ANGLE)
                self._servo.close()
                logger.info("Servo cleaned up and returned to neutral")
            except Exception as e:
                logger.error(f"Error during servo cleanup: {e}")
            finally:
                self._servo = None
        
        self._initialized = False


# Global singleton instance
_servo_controller: Optional[ServoController] = None


def get_servo_controller(use_mock: bool = False) -> ServoController:
    """
    Get the global servo controller instance.
    
    Args:
        use_mock: Force mock mode (for testing or when hardware unavailable).
    """
    global _servo_controller
    
    if _servo_controller is None:
        # Auto-detect: use mock if not on Raspberry Pi
        from app.settings import is_raspberry_pi
        auto_mock = not is_raspberry_pi() or use_mock
        
        _servo_controller = ServoController(use_mock=auto_mock)
        _servo_controller.initialize()
    
    return _servo_controller


def cleanup_servo() -> None:
    """Clean up the global servo controller."""
    global _servo_controller
    if _servo_controller is not None:
        _servo_controller.cleanup()
        _servo_controller = None

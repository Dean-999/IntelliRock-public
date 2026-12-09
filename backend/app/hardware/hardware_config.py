"""
Hardware Configuration - Adjustable Parameters

IMPORTANT: Review and adjust these settings before deployment.

Safety Notes:
- GPIO pins must not conflict with sensor connections
- Servo specs vary by model - verify pulse widths
- LED requires appropriate current-limiting resistor
- Image storage requires disk space monitoring
"""

from pydantic import BaseModel, Field
from typing import Optional


class ServoConfig(BaseModel):
    """Servo configuration parameters."""
    
    gpio_pin: int = Field(
        default=17,
        description="GPIO pin (BCM numbering) - VERIFY NO CONFLICT with sensors"
    )
    
    pwm_frequency: int = Field(
        default=50,
        ge=50,
        le=100,
        description="PWM frequency in Hz (typically 50Hz for hobby servos)"
    )
    
    min_pulse_width_ms: float = Field(
        default=0.5,
        ge=0.5,
        le=1.0,
        description="Minimum pulse width in milliseconds (0° position)"
    )
    
    max_pulse_width_ms: float = Field(
        default=2.5,
        ge=2.0,
        le=3.0,
        description="Maximum pulse width in milliseconds (180° position)"
    )
    
    min_angle: float = Field(
        default=0.0,
        description="Minimum safe angle in degrees"
    )
    
    max_angle: float = Field(
        default=180.0,
        description="Maximum safe angle in degrees"
    )
    
    default_angle: float = Field(
        default=90.0,
        description="Default/neutral position in degrees"
    )
    
    movement_delay_sec: float = Field(
        default=0.5,
        ge=0.1,
        le=2.0,
        description="Delay after movement for servo to stabilize"
    )


class LEDConfig(BaseModel):
    """LED configuration parameters."""
    
    gpio_pin: int = Field(
        default=18,
        description="GPIO pin (BCM numbering) - VERIFY NO CONFLICT with sensors"
    )
    
    use_pwm: bool = Field(
        default=False,
        description="Use PWM for brightness control (future enhancement)"
    )
    
    default_brightness: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Default brightness (0.0-1.0, only if use_pwm=True)"
    )


class CameraConfig(BaseModel):
    """Camera configuration parameters."""
    
    image_format: str = Field(
        default="jpg",
        description="Image format (jpg, png)"
    )
    
    jpeg_quality: int = Field(
        default=95,
        ge=50,
        le=100,
        description="JPEG quality (0-100, higher = better quality)"
    )
    
    image_width: Optional[int] = Field(
        default=None,
        description="Image width in pixels (None = camera default)"
    )
    
    image_height: Optional[int] = Field(
        default=None,
        description="Image height in pixels (None = camera default)"
    )
    
    captures_directory: str = Field(
        default="app/storage/captures",
        description="Directory for captured images"
    )
    
    max_captures: Optional[int] = Field(
        default=1000,
        description="Maximum number of images to keep (None = unlimited)"
    )
    
    led_on_delay_sec: float = Field(
        default=0.5,
        ge=0.1,
        le=2.0,
        description="Delay after LED on for exposure stabilization"
    )
    
    auto_cleanup: bool = Field(
        default=True,
        description="Automatically delete oldest images when max_captures reached"
    )


class HardwareConfig(BaseModel):
    """Master hardware configuration."""
    
    servo: ServoConfig = Field(default_factory=ServoConfig)
    led: LEDConfig = Field(default_factory=LEDConfig)
    camera: CameraConfig = Field(default_factory=CameraConfig)
    
    enable_hardware: bool = Field(
        default=True,
        description="Enable hardware control (set False to force mock mode)"
    )


# Default configuration instance
default_config = HardwareConfig()


# Hardware conflict check
def check_pin_conflicts() -> list[str]:
    """
    Check for potential GPIO pin conflicts.
    
    Returns:
        List of warning messages (empty if no conflicts).
    """
    warnings = []
    
    # Known sensor pins (from sensor configuration)
    # TODO: Import from actual sensor config when available
    KNOWN_SENSOR_PINS = {
        # I2C sensors use GPIO 2 (SDA) and GPIO 3 (SCL)
        2: "I2C SDA (BME280/TSL2591)",
        3: "I2C SCL (BME280/TSL2591)",
        # UART for PMS5003 uses GPIO 14 (TX) and GPIO 15 (RX)
        14: "UART TX (PMS5003)",
        15: "UART RX (PMS5003)",
    }
    
    config = default_config
    
    # Check servo pin
    if config.servo.gpio_pin in KNOWN_SENSOR_PINS:
        warnings.append(
            f"⚠️  CONFLICT: Servo pin {config.servo.gpio_pin} is used by "
            f"{KNOWN_SENSOR_PINS[config.servo.gpio_pin]}"
        )
    
    # Check LED pin
    if config.led.gpio_pin in KNOWN_SENSOR_PINS:
        warnings.append(
            f"⚠️  CONFLICT: LED pin {config.led.gpio_pin} is used by "
            f"{KNOWN_SENSOR_PINS[config.led.gpio_pin]}"
        )
    
    # Check if servo and LED use same pin
    if config.servo.gpio_pin == config.led.gpio_pin:
        warnings.append(
            f"⚠️  CONFLICT: Servo and LED both use GPIO {config.servo.gpio_pin}"
        )
    
    return warnings


def validate_configuration() -> tuple[bool, list[str]]:
    """
    Validate hardware configuration.
    
    Returns:
        Tuple of (is_valid, warning_messages).
    """
    warnings = []
    
    # Check pin conflicts
    pin_warnings = check_pin_conflicts()
    warnings.extend(pin_warnings)
    
    # Check servo angle range
    config = default_config
    if config.servo.default_angle < config.servo.min_angle or \
       config.servo.default_angle > config.servo.max_angle:
        warnings.append(
            f"⚠️  Default angle {config.servo.default_angle}° is outside "
            f"safe range [{config.servo.min_angle}°, {config.servo.max_angle}°]"
        )
    
    # Check pulse widths
    if config.servo.min_pulse_width_ms >= config.servo.max_pulse_width_ms:
        warnings.append(
            f"⚠️  Invalid servo pulse widths: min={config.servo.min_pulse_width_ms}ms "
            f"must be < max={config.servo.max_pulse_width_ms}ms"
        )
    
    # Configuration is valid if no critical errors (pin conflicts are critical)
    is_valid = len(pin_warnings) == 0
    
    return is_valid, warnings


# Validate on import
_is_valid, _warnings = validate_configuration()

if _warnings:
    import warnings as py_warnings
    for warning in _warnings:
        py_warnings.warn(warning, UserWarning)

if not _is_valid:
    raise RuntimeError(
        "Hardware configuration has conflicts. "
        "Review app/hardware/hardware_config.py and adjust GPIO pins."
    )

"""
Hardware Control API Endpoints

CRITICAL: MANUAL CONTROL ONLY
==============================
These endpoints provide MANUAL-TRIGGER hardware control for:
- Servo (grinder angle)
- LED (camera illumination)
- Camera (image capture)

NOT AUTOMATED:
- NOT part of QC pipeline
- NOT triggered by PM2.5 thresholds
- NOT part of scheduler loop
- NO feedback control
- NO decision logic

All actions require explicit API calls from dashboard.

Safety:
- Angle validation (0-180°)
- Concurrent operation protection (locks)
- Mock fallback when hardware unavailable
- Graceful error handling
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import Optional

from app.hardware import (
    get_servo_controller,
    get_led_controller,
    get_camera_controller,
)
from app.logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/hardware", tags=["hardware"])


# ============================================================================
# Request/Response Models
# ============================================================================

class ServoSetRequest(BaseModel):
    """Request to set servo angle."""
    angle: float = Field(
        ..., 
        ge=0.0, 
        le=180.0,
        description="Target angle in degrees (0-180)"
    )


class ServoResponse(BaseModel):
    """Servo state response."""
    success: bool = Field(..., description="Whether operation succeeded")
    angle: float = Field(..., description="Current angle in degrees")
    mode: str = Field(..., description="Hardware mode (mock/hardware)")
    message: Optional[str] = Field(None, description="Status message")
    error: Optional[str] = Field(None, description="Error message if failed")


class LEDResponse(BaseModel):
    """LED state response."""
    success: bool = Field(..., description="Whether operation succeeded")
    state: str = Field(..., description="LED state (on/off)")
    mode: str = Field(..., description="Hardware mode (mock/hardware)")
    message: Optional[str] = Field(None, description="Status message")
    error: Optional[str] = Field(None, description="Error message if failed")


class CameraResponse(BaseModel):
    """Camera capture response."""
    success: bool = Field(..., description="Whether capture succeeded")
    filepath: Optional[str] = Field(None, description="Path to captured image")
    filename: Optional[str] = Field(None, description="Captured image filename")
    mode: str = Field(..., description="Hardware mode (mock/hardware)")
    message: Optional[str] = Field(None, description="Status message")
    error: Optional[str] = Field(None, description="Error message if failed")


class HardwareStatusResponse(BaseModel):
    """Overall hardware status."""
    servo_angle: float = Field(..., description="Current servo angle")
    led_state: str = Field(..., description="LED state (on/off)")
    timestamp: float = Field(..., description="Unix timestamp")


# ============================================================================
# SERVO ENDPOINTS
# ============================================================================

@router.post(
    "/servo/set",
    response_model=ServoResponse,
    summary="Set servo angle (MANUAL ONLY)",
    description=(
        "Set grinder servo angle to specified position. "
        "MANUAL CONTROL ONLY - Not part of automated QC loop."
    )
)
async def set_servo_angle(request: ServoSetRequest) -> ServoResponse:
    """
    Set servo to specified angle.
    
    MANUAL CONTROL ONLY:
    - Called explicitly from dashboard
    - NOT triggered by QC or PM2.5 logic
    - NOT part of automated control loop
    
    Args:
        request: Servo angle to set (0-180°).
        
    Returns:
        Servo state with success status.
        
    Raises:
        HTTPException: If servo operation fails.
    """
    logger.info(f"API: Manual servo control requested - angle={request.angle}°")
    
    try:
        servo = get_servo_controller()
        result = await servo.set_angle(request.angle)
        
        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "Servo operation failed")
            )
        
        return ServoResponse(**result)
        
    except ValueError as e:
        # Validation error (angle out of range)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Servo control error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Servo control failed: {str(e)}"
        )


@router.get(
    "/servo/angle",
    response_model=dict,
    summary="Get current servo angle",
    description="Get the current servo angle position."
)
async def get_servo_angle() -> dict:
    """
    Get current servo angle.
    
    Returns:
        Current angle in degrees.
    """
    try:
        servo = get_servo_controller()
        angle = servo.get_angle()
        
        return {
            "angle": angle,
            "unit": "degrees",
            "range": [0.0, 180.0]
        }
        
    except Exception as e:
        logger.error(f"Failed to get servo angle: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get servo angle: {str(e)}"
        )


# ============================================================================
# LED ENDPOINTS
# ============================================================================

@router.post(
    "/led/on",
    response_model=LEDResponse,
    summary="Turn LED on (MANUAL ONLY)",
    description=(
        "Turn camera illumination LED on. "
        "MANUAL CONTROL ONLY - Not part of automated vision loop."
    )
)
async def turn_led_on() -> LEDResponse:
    """
    Turn LED on for camera illumination.
    
    MANUAL CONTROL ONLY:
    - Called explicitly from dashboard
    - NOT triggered by QC or vision processing
    - NOT part of automated control loop
    
    Returns:
        LED state with success status.
        
    Raises:
        HTTPException: If LED operation fails.
    """
    logger.info("API: Manual LED ON requested")
    
    try:
        led = get_led_controller()
        result = await led.led_on()
        
        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "LED operation failed")
            )
        
        return LEDResponse(**result)
        
    except Exception as e:
        logger.error(f"LED control error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"LED control failed: {str(e)}"
        )


@router.post(
    "/led/off",
    response_model=LEDResponse,
    summary="Turn LED off (MANUAL ONLY)",
    description=(
        "Turn camera illumination LED off. "
        "MANUAL CONTROL ONLY - Not part of automated vision loop."
    )
)
async def turn_led_off() -> LEDResponse:
    """
    Turn LED off.
    
    MANUAL CONTROL ONLY:
    - Called explicitly from dashboard
    - NOT triggered by QC or vision processing
    - NOT part of automated control loop
    
    Returns:
        LED state with success status.
        
    Raises:
        HTTPException: If LED operation fails.
    """
    logger.info("API: Manual LED OFF requested")
    
    try:
        led = get_led_controller()
        result = await led.led_off()
        
        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "LED operation failed")
            )
        
        return LEDResponse(**result)
        
    except Exception as e:
        logger.error(f"LED control error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"LED control failed: {str(e)}"
        )


@router.get(
    "/led/state",
    response_model=dict,
    summary="Get LED state",
    description="Get the current LED on/off state."
)
async def get_led_state() -> dict:
    """
    Get current LED state.
    
    Returns:
        LED state (on/off).
    """
    try:
        led = get_led_controller()
        is_on = led.get_state()
        
        return {
            "state": "on" if is_on else "off",
            "is_on": is_on
        }
        
    except Exception as e:
        logger.error(f"Failed to get LED state: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get LED state: {str(e)}"
        )


# ============================================================================
# CAMERA ENDPOINT
# ============================================================================

@router.post(
    "/camera/capture",
    response_model=CameraResponse,
    summary="Capture image with LED (MANUAL ONLY)",
    description=(
        "Capture image with automatic LED illumination. "
        "LED is turned on before capture and off after. "
        "MANUAL CONTROL ONLY - Not part of automated vision loop."
    )
)
async def capture_image() -> CameraResponse:
    """
    Capture image with automatic LED illumination.
    
    MANUAL CONTROL ONLY:
    - Called explicitly from dashboard
    - NOT triggered by QC or vision processing
    - NOT part of automated control loop
    
    Process:
    1. LED on
    2. Wait for exposure stabilization
    3. Capture image
    4. LED off
    5. Return filepath
    
    Returns:
        Camera capture status with filepath.
        
    Raises:
        HTTPException: If capture fails.
    """
    logger.info("API: Manual camera capture requested")
    
    try:
        camera = get_camera_controller()
        result = await camera.capture_image()
        
        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=result.get("error", "Image capture failed")
            )
        
        return CameraResponse(**result)
        
    except Exception as e:
        logger.error(f"Camera capture error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Camera capture failed: {str(e)}"
        )


# ============================================================================
# STATUS ENDPOINT
# ============================================================================

@router.get(
    "/status",
    response_model=HardwareStatusResponse,
    summary="Get hardware status",
    description="Get the current state of all hardware components."
)
async def get_hardware_status() -> HardwareStatusResponse:
    """
    Get current hardware status.
    
    Returns:
        Status of servo, LED, and timestamp.
    """
    import time
    
    try:
        servo = get_servo_controller()
        led = get_led_controller()
        
        return HardwareStatusResponse(
            servo_angle=servo.get_angle(),
            led_state="on" if led.get_state() else "off",
            timestamp=time.time()
        )
        
    except Exception as e:
        logger.error(f"Failed to get hardware status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get hardware status: {str(e)}"
        )

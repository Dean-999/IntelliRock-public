"""
Camera Controller - Manual Image Capture with LED Illumination

MANUAL CONTROL ONLY:
- This is NOT an automated control loop
- NOT triggered by QC logic or vision processing
- Requires explicit API call for each capture

Hardware:
- Raspberry Pi Camera Module (via picamera2)
- Automatic LED illumination during capture
- Mock fallback when hardware unavailable

Safety:
- State locking to prevent concurrent captures
- LED auto-off after capture (even if capture fails)
- Graceful cleanup on shutdown

File Management:
- Images saved to app/storage/captures/
- Timestamped filenames
- Returns filepath on success
"""

import asyncio
from typing import Optional
from pathlib import Path
import time
from datetime import datetime

from app.logging_config import get_logger
from app.hardware.led import get_led_controller
from app.hardware.hardware_config import default_config

logger = get_logger(__name__)

# Load configuration (with validation)
config = default_config.camera
CAPTURES_DIRECTORY = config.captures_directory
IMAGE_FORMAT = config.image_format
IMAGE_QUALITY = config.jpeg_quality


class CameraController:
    """
    Manual camera controller with LED illumination.
    
    NOT AUTOMATED - Manual control only via API calls.
    """
    
    def __init__(self, use_mock: bool = False):
        """
        Initialize camera controller.
        
        Args:
            use_mock: If True, use mock camera (no hardware).
        """
        self._camera = None
        self._lock = asyncio.Lock()
        self._use_mock = use_mock
        self._initialized = False
        self._led_controller = None
        
        # Ensure captures directory exists
        self._captures_dir = Path(CAPTURES_DIRECTORY)
        self._captures_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"CameraController initializing (mock={use_mock})")
    
    def initialize(self) -> bool:
        """
        Initialize camera hardware.
        
        Returns:
            True if initialization successful.
        """
        if self._initialized:
            logger.warning("Camera already initialized")
            return True
        
        # Get LED controller (for illumination during capture)
        self._led_controller = get_led_controller()
        
        if self._use_mock:
            logger.info("Using MOCK camera (no hardware)")
            self._initialized = True
            return True
        
        try:
            # Try to import and initialize real hardware
            from picamera2 import Picamera2
            
            self._camera = Picamera2()
            
            # Configure for still capture
            config = self._camera.create_still_configuration()
            self._camera.configure(config)
            
            # Start camera (required before capture)
            self._camera.start()
            
            logger.info("Real camera initialized (Picamera2)")
            self._initialized = True
            return True
            
        except Exception as e:
            logger.warning(f"Failed to initialize real camera: {e}")
            logger.info("Falling back to MOCK camera")
            self._use_mock = True
            self._initialized = True
            return True
    
    def _generate_filename(self) -> str:
        """Generate timestamped filename for capture."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # milliseconds
        return f"capture_{timestamp}.{IMAGE_FORMAT}"
    
    def _create_mock_image(self, filepath: Path) -> None:
        """Create a mock image file (for testing)."""
        try:
            from PIL import Image, ImageDraw, ImageFont
            
            # Create a simple placeholder image
            img = Image.new('RGB', (1920, 1080), color='lightgray')
            draw = ImageDraw.Draw(img)
            
            # Add text
            text = f"MOCK CAPTURE\n{datetime.now().isoformat()}"
            draw.text((960, 540), text, fill='black', anchor='mm')
            
            # Save
            img.save(filepath, quality=IMAGE_QUALITY)
            logger.debug(f"Created mock image: {filepath}")
            
        except ImportError:
            # If PIL not available, create empty file
            filepath.touch()
            logger.debug(f"Created empty mock image: {filepath}")
    
    async def capture_image(self) -> dict:
        """
        Capture image with automatic LED illumination.
        
        MANUAL CONTROL ONLY - Called via API endpoint.
        NOT part of automated QC or vision loop.
        
        Process:
        1. Turn LED on
        2. Wait for exposure stabilization
        3. Capture image
        4. Turn LED off (even if capture fails)
        5. Return filepath
        
        Returns:
            Status dict with filepath and success.
        """
        async with self._lock:
            if not self._initialized:
                raise RuntimeError("Camera not initialized")
            
            logger.info("MANUAL: Starting image capture with LED illumination")
            
            filepath = None
            led_was_on = False
            
            try:
                # Step 1: Turn LED on for illumination
                if self._led_controller:
                    led_was_on = self._led_controller.get_state()
                    if not led_was_on:
                        await self._led_controller.led_on()
                        logger.debug("LED turned on for capture")
                        # Wait for exposure to stabilize (configurable)
                        await asyncio.sleep(config.led_on_delay_sec)
                
                # Step 2: Generate filename
                filename = self._generate_filename()
                filepath = self._captures_dir / filename
                
                # Step 3: Capture image
                if self._use_mock:
                    # Mock: create placeholder image
                    logger.debug("MOCK camera capture")
                    await asyncio.sleep(0.2)  # Simulate capture time
                    self._create_mock_image(filepath)
                else:
                    # Real: capture using picamera2
                    if self._camera is None:
                        raise RuntimeError("Camera hardware not available")
                    
                    logger.debug("Hardware camera capture")
                    # Note: capture_file is synchronous, run in executor if needed
                    self._camera.capture_file(str(filepath))
                
                logger.info(f"Image captured: {filepath}")
                
                return {
                    "success": True,
                    "filepath": str(filepath),
                    "filename": filename,
                    "mode": "mock" if self._use_mock else "hardware",
                    "message": f"Image captured: {filename}"
                }
                
            except Exception as e:
                logger.error(f"Failed to capture image: {e}")
                return {
                    "success": False,
                    "filepath": str(filepath) if filepath else None,
                    "mode": "mock" if self._use_mock else "hardware",
                    "error": str(e)
                }
                
            finally:
                # Step 4: Turn LED off (cleanup, always execute)
                if self._led_controller and not led_was_on:
                    try:
                        await self._led_controller.led_off()
                        logger.debug("LED turned off after capture")
                    except Exception as e:
                        logger.error(f"Failed to turn LED off after capture: {e}")
    
    def cleanup(self) -> None:
        """Clean up camera resources."""
        if self._camera is not None:
            try:
                self._camera.stop()
                self._camera.close()
                logger.info("Camera cleaned up")
            except Exception as e:
                logger.error(f"Error during camera cleanup: {e}")
            finally:
                self._camera = None
        
        self._initialized = False


# Global singleton instance
_camera_controller: Optional[CameraController] = None


def get_camera_controller(use_mock: bool = False) -> CameraController:
    """
    Get the global camera controller instance.
    
    Args:
        use_mock: Force mock mode (for testing or when hardware unavailable).
    """
    global _camera_controller
    
    if _camera_controller is None:
        # Auto-detect: use mock if not on Raspberry Pi
        from app.settings import is_raspberry_pi
        auto_mock = not is_raspberry_pi() or use_mock
        
        _camera_controller = CameraController(use_mock=auto_mock)
        _camera_controller.initialize()
    
    return _camera_controller


def cleanup_camera() -> None:
    """Clean up the global camera controller."""
    global _camera_controller
    if _camera_controller is not None:
        _camera_controller.cleanup()
        _camera_controller = None

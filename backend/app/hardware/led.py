"""
LED Controller - Manual Camera Illumination

MANUAL CONTROL ONLY:
- This is NOT an automated control loop
- NOT triggered by QC logic or vision processing
- Requires explicit API call for each state change

Hardware:
- Simple GPIO-controlled LED
- On/Off control
- Mock fallback when hardware unavailable

Safety:
- State locking to prevent concurrent operations
- Graceful cleanup on shutdown (LED off)
"""

import asyncio
from typing import Optional
from app.logging_config import get_logger
from app.hardware.hardware_config import default_config

logger = get_logger(__name__)

# Load configuration (with validation)
config = default_config.led
LED_GPIO_PIN = config.gpio_pin


class LEDController:
    """
    Manual LED controller for camera illumination.
    
    NOT AUTOMATED - Manual control only via API calls.
    """
    
    def __init__(self, use_mock: bool = False):
        """
        Initialize LED controller.
        
        Args:
            use_mock: If True, use mock LED (no hardware).
        """
        self._led = None
        self._is_on = False
        self._lock = asyncio.Lock()
        self._use_mock = use_mock
        self._initialized = False
        
        logger.info(f"LEDController initializing (mock={use_mock})")
    
    def initialize(self) -> bool:
        """
        Initialize LED hardware.
        
        Returns:
            True if initialization successful.
        """
        if self._initialized:
            logger.warning("LED already initialized")
            return True
        
        if self._use_mock:
            logger.info("Using MOCK LED (no hardware)")
            self._initialized = True
            return True
        
        try:
            # Try to import and initialize real hardware
            from gpiozero import LED
            
            self._led = LED(LED_GPIO_PIN)
            
            # Ensure LED starts in off state
            self._led.off()
            self._is_on = False
            
            logger.info(f"Real LED initialized on GPIO {LED_GPIO_PIN}")
            self._initialized = True
            return True
            
        except Exception as e:
            logger.warning(f"Failed to initialize real LED: {e}")
            logger.info("Falling back to MOCK LED")
            self._use_mock = True
            self._initialized = True
            return True
    
    async def led_on(self) -> dict:
        """
        Turn LED on.
        
        MANUAL CONTROL ONLY - Called via API endpoint.
        NOT part of automated QC or vision loop.
        
        Returns:
            Status dict with LED state.
        """
        async with self._lock:
            if not self._initialized:
                raise RuntimeError("LED not initialized")
            
            logger.info("MANUAL: Turning LED ON")
            
            try:
                if self._use_mock:
                    # Mock: just update state
                    self._is_on = True
                    logger.debug("MOCK LED turned ON")
                else:
                    if self._led is None:
                        raise RuntimeError("LED hardware not available")
                    
                    self._led.on()
                    self._is_on = True
                    logger.debug("Hardware LED turned ON")
                
                return {
                    "success": True,
                    "state": "on",
                    "mode": "mock" if self._use_mock else "hardware",
                    "message": "LED turned on"
                }
                
            except Exception as e:
                logger.error(f"Failed to turn LED on: {e}")
                return {
                    "success": False,
                    "state": "on" if self._is_on else "off",
                    "mode": "mock" if self._use_mock else "hardware",
                    "error": str(e)
                }
    
    async def led_off(self) -> dict:
        """
        Turn LED off.
        
        MANUAL CONTROL ONLY - Called via API endpoint.
        NOT part of automated QC or vision loop.
        
        Returns:
            Status dict with LED state.
        """
        async with self._lock:
            if not self._initialized:
                raise RuntimeError("LED not initialized")
            
            logger.info("MANUAL: Turning LED OFF")
            
            try:
                if self._use_mock:
                    # Mock: just update state
                    self._is_on = False
                    logger.debug("MOCK LED turned OFF")
                else:
                    if self._led is None:
                        raise RuntimeError("LED hardware not available")
                    
                    self._led.off()
                    self._is_on = False
                    logger.debug("Hardware LED turned OFF")
                
                return {
                    "success": True,
                    "state": "off",
                    "mode": "mock" if self._use_mock else "hardware",
                    "message": "LED turned off"
                }
                
            except Exception as e:
                logger.error(f"Failed to turn LED off: {e}")
                return {
                    "success": False,
                    "state": "on" if self._is_on else "off",
                    "mode": "mock" if self._use_mock else "hardware",
                    "error": str(e)
                }
    
    def get_state(self) -> bool:
        """
        Get current LED state.
        
        Returns:
            True if LED is on, False if off.
        """
        return self._is_on
    
    def cleanup(self) -> None:
        """Clean up LED resources (turns LED off)."""
        if self._led is not None:
            try:
                self._led.off()
                self._led.close()
                logger.info("LED cleaned up (turned off)")
            except Exception as e:
                logger.error(f"Error during LED cleanup: {e}")
            finally:
                self._led = None
        
        self._is_on = False
        self._initialized = False


# Global singleton instance
_led_controller: Optional[LEDController] = None


def get_led_controller(use_mock: bool = False) -> LEDController:
    """
    Get the global LED controller instance.
    
    Args:
        use_mock: Force mock mode (for testing or when hardware unavailable).
    """
    global _led_controller
    
    if _led_controller is None:
        # Auto-detect: use mock if not on Raspberry Pi
        from app.settings import is_raspberry_pi
        auto_mock = not is_raspberry_pi() or use_mock
        
        _led_controller = LEDController(use_mock=auto_mock)
        _led_controller.initialize()
    
    return _led_controller


def cleanup_led() -> None:
    """Clean up the global LED controller."""
    global _led_controller
    if _led_controller is not None:
        _led_controller.cleanup()
        _led_controller = None

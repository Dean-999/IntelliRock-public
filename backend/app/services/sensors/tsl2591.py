"""
TSL2591 light sensor implementation for Raspberry Pi.

TODO: Complete hardware implementation when deploying to Raspberry Pi.
This module provides a safe placeholder that won't crash if the sensor
library is not available.
"""
from typing import Optional

from app.services.sensors.base import BaseLightSensor
from app.domain.models import LightReading
from app.logging_config import get_logger

logger = get_logger(__name__)

# Try to import the sensor library
_TSL2591_AVAILABLE = False
_tsl2591_module = None
_board_module = None

try:
    import board
    import adafruit_tsl2591
    _board_module = board
    _tsl2591_module = adafruit_tsl2591
    _TSL2591_AVAILABLE = True
    logger.info("TSL2591 library available")
except ImportError:
    logger.warning("TSL2591/board libraries not available - sensor will not work")


class TSL2591Sensor(BaseLightSensor):
    """
    TSL2591 high-dynamic-range light sensor.
    
    Measures lux, visible, IR, and full spectrum light.
    Connects via I2C on Raspberry Pi.
    
    TODO: Configure gain and integration time if needed.
    """
    
    def __init__(self):
        self._sensor = None
        self._initialized = False
    
    @property
    def name(self) -> str:
        return "TSL2591"
    
    @property
    def is_available(self) -> bool:
        return _TSL2591_AVAILABLE and self._initialized
    
    def initialize(self) -> bool:
        """Initialize the TSL2591 sensor."""
        if not _TSL2591_AVAILABLE:
            logger.error("Cannot initialize TSL2591: libraries not available")
            return False
        
        try:
            i2c = _board_module.I2C()
            self._sensor = _tsl2591_module.TSL2591(i2c)
            
            # Configure sensor (optional - use defaults or customize)
            # self._sensor.gain = _tsl2591_module.GAIN_MED
            # self._sensor.integration_time = _tsl2591_module.INTEGRATIONTIME_100MS
            
            self._initialized = True
            logger.info(f"{self.name} initialized")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize TSL2591: {e}")
            self._initialized = False
            return False
    
    def cleanup(self) -> None:
        """Clean up sensor resources."""
        # TSL2591 doesn't require explicit cleanup
        self._sensor = None
        self._initialized = False
        logger.info(f"{self.name} cleaned up")
    
    def read(self) -> Optional[LightReading]:
        """Read light values from sensor."""
        if not self.is_available or self._sensor is None:
            return None
        
        try:
            lux = self._sensor.lux
            visible = self._sensor.visible
            infrared = self._sensor.infrared
            full_spectrum = self._sensor.full_spectrum
            
            # Handle potential None/overflow values
            if lux is None or lux < 0:
                lux = 0.0
            
            return LightReading(
                lux=round(float(lux), 2),
                visible=int(visible) if visible else 0,
                infrared=int(infrared) if infrared else 0,
                full_spectrum=int(full_spectrum) if full_spectrum else 0,
            )
        except Exception as e:
            logger.warning(f"Error reading TSL2591: {e}")
            return None


def is_available() -> bool:
    """Check if TSL2591 sensor library is available."""
    return _TSL2591_AVAILABLE

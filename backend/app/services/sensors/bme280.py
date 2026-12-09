"""
BME280 environment sensor implementation for Raspberry Pi.

TODO: Complete hardware implementation when deploying to Raspberry Pi.
This module provides a safe placeholder that won't crash if the sensor
library is not available.
"""
from typing import Optional

from app.services.sensors.base import BaseEnvironmentSensor
from app.domain.models import EnvironmentReading
from app.logging_config import get_logger

logger = get_logger(__name__)

# Try to import the sensor library
_BME280_AVAILABLE = False
_bme280 = None
_smbus2 = None

try:
    import smbus2
    import bme280 as bme280_lib
    _smbus2 = smbus2
    _bme280 = bme280_lib
    _BME280_AVAILABLE = True
    logger.info("BME280 library available")
except ImportError:
    logger.warning("BME280/smbus2 libraries not available - sensor will not work")


class BME280Sensor(BaseEnvironmentSensor):
    """
    BME280 temperature/humidity/pressure sensor.
    
    Connects via I2C on Raspberry Pi.
    Default I2C address is 0x76 or 0x77.
    
    TODO: Configure I2C address in settings if needed.
    """
    
    def __init__(self, i2c_address: int = 0x76, i2c_bus: int = 1):
        self._i2c_address = i2c_address
        self._i2c_bus = i2c_bus
        self._bus = None
        self._calibration_params = None
        self._initialized = False
    
    @property
    def name(self) -> str:
        return "BME280"
    
    @property
    def is_available(self) -> bool:
        return _BME280_AVAILABLE and self._initialized
    
    def initialize(self) -> bool:
        """Initialize the BME280 sensor."""
        if not _BME280_AVAILABLE:
            logger.error("Cannot initialize BME280: libraries not available")
            return False
        
        try:
            self._bus = _smbus2.SMBus(self._i2c_bus)
            self._calibration_params = _bme280.load_calibration_params(
                self._bus, 
                self._i2c_address
            )
            self._initialized = True
            logger.info(f"{self.name} initialized on I2C bus {self._i2c_bus}, address 0x{self._i2c_address:02x}")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize BME280: {e}")
            self._initialized = False
            return False
    
    def cleanup(self) -> None:
        """Clean up sensor resources."""
        if self._bus is not None:
            try:
                self._bus.close()
            except Exception as e:
                logger.warning(f"Error closing I2C bus: {e}")
        self._bus = None
        self._calibration_params = None
        self._initialized = False
        logger.info(f"{self.name} cleaned up")
    
    def read(self) -> Optional[EnvironmentReading]:
        """Read environmental values from sensor."""
        if not self.is_available or self._bus is None:
            return None
        
        try:
            data = _bme280.sample(
                self._bus, 
                self._i2c_address, 
                self._calibration_params
            )
            return EnvironmentReading(
                temperature=round(data.temperature, 2),
                humidity=round(data.humidity, 2),
                pressure=round(data.pressure, 2),
            )
        except Exception as e:
            logger.warning(f"Error reading BME280: {e}")
            return None


def is_available() -> bool:
    """Check if BME280 sensor library is available."""
    return _BME280_AVAILABLE

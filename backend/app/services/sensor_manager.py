"""
Sensor manager that handles sensor selection and fallback to mock sensors.
"""
from typing import Optional
import time

from app.domain.models import RawSensorSample, PMReading, EnvironmentReading, LightReading
from app.services.sensors.base import BasePMSensor, BaseEnvironmentSensor, BaseLightSensor
from app.services.sensors.mock import MockPMSensor, MockEnvironmentSensor, MockLightSensor
from app.services.sensors import pms5003, bme280, tsl2591
from app.settings import settings, is_raspberry_pi
from app.logging_config import get_logger

logger = get_logger(__name__)


class SensorManager:
    """
    Manages all sensors with automatic fallback to mock sensors.
    
    On Raspberry Pi: Attempts to use real sensors, falls back to mock if unavailable.
    On other platforms: Uses mock sensors by default.
    """
    
    def __init__(self):
        self._pm_sensor: Optional[BasePMSensor] = None
        self._env_sensor: Optional[BaseEnvironmentSensor] = None
        self._light_sensor: Optional[BaseLightSensor] = None
        self._initialized = False
        self._using_mock = True
    
    @property
    def is_initialized(self) -> bool:
        return self._initialized
    
    @property
    def using_mock_sensors(self) -> bool:
        return self._using_mock
    
    def initialize(self) -> bool:
        """
        Initialize all sensors, with automatic fallback to mock sensors.
        
        Returns:
            True if initialization successful (even with mock sensors).
        """
        use_real_sensors = is_raspberry_pi() and not settings.FORCE_MOCK_SENSORS
        
        if use_real_sensors:
            logger.info("Running on Raspberry Pi - attempting to use real sensors")
            self._using_mock = not self._try_real_sensors()
        else:
            logger.info("Not on Raspberry Pi or mock forced - using mock sensors")
            self._using_mock = True
        
        if self._using_mock:
            self._initialize_mock_sensors()
        
        self._initialized = True
        logger.info(f"SensorManager initialized (mock={self._using_mock})")
        return True
    
    def _try_real_sensors(self) -> bool:
        """
        Attempt to initialize real sensors.
        
        Returns:
            True if ALL real sensors initialized successfully.
        """
        all_success = True
        
        # Try PM sensor
        if pms5003.is_available():
            pm_sensor = pms5003.PMS5003Sensor()
            if pm_sensor.initialize():
                self._pm_sensor = pm_sensor
            else:
                all_success = False
        else:
            all_success = False
        
        # Try environment sensor
        if bme280.is_available():
            env_sensor = bme280.BME280Sensor()
            if env_sensor.initialize():
                self._env_sensor = env_sensor
            else:
                all_success = False
        else:
            all_success = False
        
        # Try light sensor
        if tsl2591.is_available():
            light_sensor = tsl2591.TSL2591Sensor()
            if light_sensor.initialize():
                self._light_sensor = light_sensor
            else:
                all_success = False
        else:
            all_success = False
        
        if not all_success:
            logger.warning("Some real sensors failed - cleaning up and falling back to mock")
            self._cleanup_sensors()
        
        return all_success
    
    def _initialize_mock_sensors(self) -> None:
        """Initialize mock sensors."""
        self._pm_sensor = MockPMSensor()
        self._env_sensor = MockEnvironmentSensor()
        self._light_sensor = MockLightSensor()
        
        self._pm_sensor.initialize()
        self._env_sensor.initialize()
        self._light_sensor.initialize()
        
        logger.info("Mock sensors initialized")
    
    def _cleanup_sensors(self) -> None:
        """Clean up any initialized sensors."""
        if self._pm_sensor:
            self._pm_sensor.cleanup()
            self._pm_sensor = None
        if self._env_sensor:
            self._env_sensor.cleanup()
            self._env_sensor = None
        if self._light_sensor:
            self._light_sensor.cleanup()
            self._light_sensor = None
    
    def cleanup(self) -> None:
        """Clean up all sensors."""
        self._cleanup_sensors()
        self._initialized = False
        logger.info("SensorManager cleaned up")
    
    def read_all(self) -> Optional[RawSensorSample]:
        """
        Read from all sensors and return a combined sample.
        
        Returns:
            RawSensorSample if all reads successful, None otherwise.
        """
        if not self._initialized:
            logger.warning("SensorManager not initialized")
            return None
        
        pm_reading = self._pm_sensor.read() if self._pm_sensor else None
        env_reading = self._env_sensor.read() if self._env_sensor else None
        light_reading = self._light_sensor.read() if self._light_sensor else None
        
        if pm_reading is None or env_reading is None or light_reading is None:
            logger.warning("Failed to read from one or more sensors")
            return None
        
        return RawSensorSample(
            pm25=pm_reading.pm25,
            temperature=env_reading.temperature,
            humidity=env_reading.humidity,
            pressure=env_reading.pressure,
            lux=light_reading.lux,
            timestamp=time.time(),
        )
    
    def read_pm(self) -> Optional[PMReading]:
        """Read PM sensor only."""
        if self._pm_sensor:
            return self._pm_sensor.read()
        return None
    
    def read_environment(self) -> Optional[EnvironmentReading]:
        """Read environment sensor only."""
        if self._env_sensor:
            return self._env_sensor.read()
        return None
    
    def read_light(self) -> Optional[LightReading]:
        """Read light sensor only."""
        if self._light_sensor:
            return self._light_sensor.read()
        return None
    
    def get_sensor_info(self) -> dict:
        """Get information about active sensors."""
        return {
            "pm_sensor": self._pm_sensor.name if self._pm_sensor else None,
            "env_sensor": self._env_sensor.name if self._env_sensor else None,
            "light_sensor": self._light_sensor.name if self._light_sensor else None,
            "using_mock": self._using_mock,
            "initialized": self._initialized,
        }


# Global sensor manager instance
_sensor_manager: Optional[SensorManager] = None


def get_sensor_manager() -> SensorManager:
    """Get the global sensor manager instance."""
    global _sensor_manager
    if _sensor_manager is None:
        _sensor_manager = SensorManager()
    return _sensor_manager


def initialize_sensors() -> SensorManager:
    """Initialize and return the global sensor manager."""
    manager = get_sensor_manager()
    if not manager.is_initialized:
        manager.initialize()
    return manager


def cleanup_sensors() -> None:
    """Clean up the global sensor manager."""
    global _sensor_manager
    if _sensor_manager is not None:
        _sensor_manager.cleanup()
        _sensor_manager = None

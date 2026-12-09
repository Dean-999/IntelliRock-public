"""
Mock sensor implementations for development and testing.
Produces plausible values with realistic noise.
"""
import random
import math
import time
from typing import Optional

from app.services.sensors.base import (
    BasePMSensor,
    BaseEnvironmentSensor,
    BaseLightSensor,
)
from app.domain.models import PMReading, EnvironmentReading, LightReading
from app.logging_config import get_logger

logger = get_logger(__name__)


class MockPMSensor(BasePMSensor):
    """Mock PM2.5 sensor with realistic fluctuations."""
    
    def __init__(self):
        self._initialized = False
        self._base_pm25 = 15.0  # Typical indoor value
        self._start_time = time.time()
    
    @property
    def name(self) -> str:
        return "MockPMS5003"
    
    @property
    def is_available(self) -> bool:
        return self._initialized
    
    def initialize(self) -> bool:
        self._initialized = True
        self._start_time = time.time()
        logger.info(f"{self.name} initialized (mock)")
        return True
    
    def cleanup(self) -> None:
        self._initialized = False
        logger.info(f"{self.name} cleaned up")
    
    def read(self) -> Optional[PMReading]:
        if not self._initialized:
            return None
        
        # Generate realistic PM2.5 with slow drift and noise
        elapsed = time.time() - self._start_time
        drift = 3.0 * math.sin(elapsed / 120)  # Slow sinusoidal drift
        noise = random.gauss(0, 1.5)  # Random noise
        
        pm25 = max(0.0, self._base_pm25 + drift + noise)
        pm10 = pm25 * 1.3 + random.gauss(0, 2)  # PM10 typically higher
        pm1 = pm25 * 0.7 + random.gauss(0, 1)  # PM1 typically lower
        
        return PMReading(
            pm25=round(pm25, 1),
            pm10=round(max(0, pm10), 1),
            pm1=round(max(0, pm1), 1),
        )


class MockEnvironmentSensor(BaseEnvironmentSensor):
    """Mock BME280-like environment sensor."""
    
    def __init__(self):
        self._initialized = False
        self._base_temp = 22.5  # Typical indoor temp (°C)
        self._base_humidity = 45.0  # Typical indoor humidity (%)
        self._base_pressure = 1013.25  # Standard pressure (hPa)
        self._start_time = time.time()
    
    @property
    def name(self) -> str:
        return "MockBME280"
    
    @property
    def is_available(self) -> bool:
        return self._initialized
    
    def initialize(self) -> bool:
        self._initialized = True
        self._start_time = time.time()
        logger.info(f"{self.name} initialized (mock)")
        return True
    
    def cleanup(self) -> None:
        self._initialized = False
        logger.info(f"{self.name} cleaned up")
    
    def read(self) -> Optional[EnvironmentReading]:
        if not self._initialized:
            return None
        
        elapsed = time.time() - self._start_time
        
        # Temperature: slow drift with small noise
        temp_drift = 0.5 * math.sin(elapsed / 300)
        temp = self._base_temp + temp_drift + random.gauss(0, 0.1)
        
        # Humidity: slight inverse correlation with temp
        humidity_drift = -0.3 * temp_drift + 2.0 * math.sin(elapsed / 400)
        humidity = self._base_humidity + humidity_drift + random.gauss(0, 0.5)
        humidity = max(20, min(80, humidity))  # Clamp to realistic range
        
        # Pressure: very slow drift
        pressure_drift = 2.0 * math.sin(elapsed / 1000)
        pressure = self._base_pressure + pressure_drift + random.gauss(0, 0.2)
        
        return EnvironmentReading(
            temperature=round(temp, 2),
            humidity=round(humidity, 2),
            pressure=round(pressure, 2),
        )


class MockLightSensor(BaseLightSensor):
    """Mock TSL2591-like light sensor."""
    
    def __init__(self):
        self._initialized = False
        self._base_lux = 350.0  # Typical indoor lighting
        self._start_time = time.time()
    
    @property
    def name(self) -> str:
        return "MockTSL2591"
    
    @property
    def is_available(self) -> bool:
        return self._initialized
    
    def initialize(self) -> bool:
        self._initialized = True
        self._start_time = time.time()
        logger.info(f"{self.name} initialized (mock)")
        return True
    
    def cleanup(self) -> None:
        self._initialized = False
        logger.info(f"{self.name} cleaned up")
    
    def read(self) -> Optional[LightReading]:
        if not self._initialized:
            return None
        
        elapsed = time.time() - self._start_time
        
        # Light: more variable than other params
        drift = 30.0 * math.sin(elapsed / 60)
        noise = random.gauss(0, 10)
        
        lux = max(0.0, self._base_lux + drift + noise)
        
        # Generate raw values (simulated)
        visible = int(lux * 2.5 + random.randint(-50, 50))
        infrared = int(lux * 0.8 + random.randint(-20, 20))
        full_spectrum = visible + infrared
        
        return LightReading(
            lux=round(lux, 2),
            visible=max(0, visible),
            infrared=max(0, infrared),
            full_spectrum=max(0, full_spectrum),
        )

"""
Domain models for internal data representation.
"""
from dataclasses import dataclass, field
from typing import Optional
import time


@dataclass
class RawSensorSample:
    """Raw sensor reading from all sensors."""
    pm25: float  # µg/m³
    temperature: float  # °C
    humidity: float  # %
    pressure: Optional[float]  # hPa (optional, some sensors don't have this)
    lux: float  # lux
    timestamp: float = field(default_factory=time.time)
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "pm25": self.pm25,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "pressure": self.pressure,
            "lux": self.lux,
            "timestamp": self.timestamp,
        }


@dataclass
class PMReading:
    """PM2.5 sensor reading."""
    pm25: float  # µg/m³
    pm10: Optional[float] = None  # µg/m³
    pm1: Optional[float] = None  # µg/m³
    timestamp: float = field(default_factory=time.time)


@dataclass
class EnvironmentReading:
    """Environmental sensor reading (BME280)."""
    temperature: float  # °C
    humidity: float  # %
    pressure: Optional[float] = None  # hPa
    timestamp: float = field(default_factory=time.time)


@dataclass
class LightReading:
    """Light sensor reading (TSL2591)."""
    lux: float  # lux
    visible: Optional[int] = None  # raw visible
    infrared: Optional[int] = None  # raw IR
    full_spectrum: Optional[int] = None  # raw full spectrum
    timestamp: float = field(default_factory=time.time)


@dataclass
class ContextState:
    """Derived context state from analysis."""
    temp_status: str  # STABLE/UNSTABLE
    humidity_status: str  # STABLE/UNSTABLE
    pressure_status: str  # STABLE/UNSTABLE
    light_status: str  # CONSISTENT/SHIFT_DETECTED
    integrity: str  # VALID/COMPROMISED
    
    # Values
    temperature: float
    humidity: float
    pressure: Optional[float]
    lux: float
    delta_lux: float
    
    # Metadata
    window_seconds: int
    timestamp: float = field(default_factory=time.time)


@dataclass
class SystemState:
    """Current system state."""
    mode: str  # IDLE/RUNNING
    baseline_status: str  # VALID/INVALID/UNKNOWN
    current_experiment_id: Optional[str] = None
    samples_collected: int = 0
    timestamp: float = field(default_factory=time.time)

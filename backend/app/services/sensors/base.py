"""
Base sensor interface.
"""
from abc import ABC, abstractmethod
from typing import Optional
from app.domain.models import PMReading, EnvironmentReading, LightReading


class BaseSensor(ABC):
    """Abstract base class for all sensors."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Return sensor name."""
        pass
    
    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Check if sensor is available and ready."""
        pass
    
    @abstractmethod
    def initialize(self) -> bool:
        """
        Initialize the sensor hardware.
        
        Returns:
            True if initialization successful, False otherwise.
        """
        pass
    
    @abstractmethod
    def cleanup(self) -> None:
        """Clean up sensor resources."""
        pass


class BasePMSensor(BaseSensor):
    """Base class for PM (particulate matter) sensors."""
    
    @abstractmethod
    def read(self) -> Optional[PMReading]:
        """
        Read PM values from sensor.
        
        Returns:
            PMReading if successful, None if read failed.
        """
        pass


class BaseEnvironmentSensor(BaseSensor):
    """Base class for environment sensors (temp/humidity/pressure)."""
    
    @abstractmethod
    def read(self) -> Optional[EnvironmentReading]:
        """
        Read environmental values from sensor.
        
        Returns:
            EnvironmentReading if successful, None if read failed.
        """
        pass


class BaseLightSensor(BaseSensor):
    """Base class for light sensors."""
    
    @abstractmethod
    def read(self) -> Optional[LightReading]:
        """
        Read light values from sensor.
        
        Returns:
            LightReading if successful, None if read failed.
        """
        pass

"""
Application settings loaded from environment variables.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os


class Settings(BaseSettings):
    """Application configuration with environment variable support."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    # Application
    APP_NAME: str = "IntelliRock Dashboard Backend"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Sampling
    SAMPLING_FREQUENCY_HZ: float = 2.0  # 2 Hz default
    RING_BUFFER_SIZE: int = 600  # 5 minutes at 2 Hz
    
    # Analysis windows (seconds)
    ENV_STABILITY_WINDOW_SECONDS: int = 30
    LIGHT_STABILITY_WINDOW_SECONDS: int = 10
    
    # Sensor mode
    FORCE_MOCK_SENSORS: bool = False
    
    # Storage
    RUNS_DIRECTORY: str = "runs"
    
    # Logging
    LOG_LEVEL: str = "INFO"
    
    # Material Database settings
    MATERIAL_DB_PATH: str = "app/storage/materials/materials.db"
    MATERIAL_SEED_VERSION: int = 2
    
    # Vision Side-Valve settings
    VISION_MODE: str = "manual"  # manual | mock | real
    VISION_MANUAL_LABEL: str = "granite"  # Material label for manual mode
    VISION_CONFIDENCE: float = 0.85  # Confidence for manual mode (0.0-1.0)
    VISION_OVERRIDE_EXPIRES_MINUTES: int = 30  # Override expiration time
    
    # Consistency checker thresholds
    CONSISTENCY_MIN_CONF: float = 0.60  # Minimum confidence for consistency check
    CONSISTENCY_DELTA_RATIO: float = 0.15  # Delta ratio for medium/high dust materials
    CONSISTENCY_ZERO_BASELINE_EPSILON: float = 1.0  # Epsilon for zero baseline handling

    # Two-node: IntelliRock-Pi base URL (empty = single-node / local only)
    PI_BASE_URL: str = ""


# Global settings instance
settings = Settings()


def is_raspberry_pi() -> bool:
    """Detect if running on Raspberry Pi."""
    try:
        with open("/proc/cpuinfo", "r") as f:
            cpuinfo = f.read()
            return "Raspberry Pi" in cpuinfo or "BCM" in cpuinfo
    except FileNotFoundError:
        return False


def get_sampling_interval() -> float:
    """Get sampling interval in seconds."""
    return 1.0 / settings.SAMPLING_FREQUENCY_HZ

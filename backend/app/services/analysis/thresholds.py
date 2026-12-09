"""
Configurable thresholds for context analysis.

All threshold values are centralized here to avoid magic numbers
scattered throughout the codebase.
"""
from dataclasses import dataclass
from typing import Optional

from app.settings import settings


@dataclass
class EnvironmentThresholds:
    """Thresholds for environment parameter stability."""
    
    # Temperature stability threshold (°C)
    # If delta within window exceeds this, marked as UNSTABLE
    temperature_delta_max: float = 1.0
    
    # Humidity stability threshold (%)
    humidity_delta_max: float = 5.0
    
    # Pressure stability threshold (hPa)
    pressure_delta_max: float = 2.0
    
    # Minimum samples required for stability analysis
    min_samples: int = 5


@dataclass
class LightThresholds:
    """Thresholds for light condition analysis."""
    
    # Lux change threshold for shift detection
    # If delta_lux within window exceeds this, marked as SHIFT_DETECTED
    lux_delta_max: float = 50.0
    
    # Sudden change threshold (single sample to sample)
    lux_sudden_change: float = 100.0
    
    # Minimum samples required for light analysis
    min_samples: int = 3


@dataclass
class PMThresholds:
    """Thresholds for PM sensor readings."""
    
    # PM2.5 baseline validity threshold (µg/m³)
    # Baseline considered valid if below this
    pm25_baseline_max: float = 50.0
    
    # PM2.5 anomaly threshold (deviation from baseline)
    pm25_anomaly_threshold: float = 20.0
    
    # Minimum samples for baseline establishment
    min_baseline_samples: int = 30


@dataclass
class IntegrityThresholds:
    """Thresholds for integrity determination."""
    
    # Maximum number of unstable parameters before compromised
    max_unstable_params: int = 0  # Any instability = compromised
    
    # Whether light shift alone compromises integrity
    light_shift_compromises: bool = True


@dataclass
class AnalysisConfig:
    """Complete analysis configuration."""
    
    environment: EnvironmentThresholds
    light: LightThresholds
    pm: PMThresholds
    integrity: IntegrityThresholds
    
    # Window sizes (in seconds)
    env_window_seconds: int = 30
    light_window_seconds: int = 10


# Default configuration
_default_config: Optional[AnalysisConfig] = None


def get_default_thresholds() -> AnalysisConfig:
    """Get the default analysis configuration."""
    global _default_config
    
    if _default_config is None:
        _default_config = AnalysisConfig(
            environment=EnvironmentThresholds(),
            light=LightThresholds(),
            pm=PMThresholds(),
            integrity=IntegrityThresholds(),
            env_window_seconds=settings.ENV_STABILITY_WINDOW_SECONDS,
            light_window_seconds=settings.LIGHT_STABILITY_WINDOW_SECONDS,
        )
    
    return _default_config


def set_thresholds(config: AnalysisConfig) -> None:
    """Set custom analysis thresholds (for testing/calibration)."""
    global _default_config
    _default_config = config


def reset_thresholds() -> None:
    """Reset to default thresholds."""
    global _default_config
    _default_config = None


# Convenience accessors
def get_env_thresholds() -> EnvironmentThresholds:
    """Get environment thresholds."""
    return get_default_thresholds().environment


def get_light_thresholds() -> LightThresholds:
    """Get light thresholds."""
    return get_default_thresholds().light


def get_pm_thresholds() -> PMThresholds:
    """Get PM thresholds."""
    return get_default_thresholds().pm


def get_integrity_thresholds() -> IntegrityThresholds:
    """Get integrity thresholds."""
    return get_default_thresholds().integrity

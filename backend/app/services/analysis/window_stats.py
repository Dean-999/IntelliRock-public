"""
Statistical calculations for windowed sensor data.
"""
from typing import List, Optional, Tuple
from dataclasses import dataclass
import statistics

from app.domain.models import RawSensorSample
from app.core.exceptions import InsufficientDataError


@dataclass
class WindowStatistics:
    """Statistics calculated over a time window."""
    count: int
    mean: float
    std_dev: float
    min_val: float
    max_val: float
    delta: float  # max - min
    first_value: float
    last_value: float
    trend: float  # last - first (positive = increasing)


def calculate_window_stats(values: List[float]) -> WindowStatistics:
    """
    Calculate statistics for a list of values.
    
    Args:
        values: List of numeric values.
        
    Returns:
        WindowStatistics with computed values.
        
    Raises:
        InsufficientDataError: If fewer than 2 values provided.
    """
    if len(values) < 2:
        raise InsufficientDataError(
            f"Need at least 2 values for statistics, got {len(values)}"
        )
    
    return WindowStatistics(
        count=len(values),
        mean=statistics.mean(values),
        std_dev=statistics.stdev(values),
        min_val=min(values),
        max_val=max(values),
        delta=max(values) - min(values),
        first_value=values[0],
        last_value=values[-1],
        trend=values[-1] - values[0],
    )


def extract_temperature_values(samples: List[RawSensorSample]) -> List[float]:
    """Extract temperature values from samples."""
    return [s.temperature for s in samples]


def extract_humidity_values(samples: List[RawSensorSample]) -> List[float]:
    """Extract humidity values from samples."""
    return [s.humidity for s in samples]


def extract_pressure_values(samples: List[RawSensorSample]) -> List[float]:
    """Extract pressure values from samples (only non-None values)."""
    return [s.pressure for s in samples if s.pressure is not None]


def extract_lux_values(samples: List[RawSensorSample]) -> List[float]:
    """Extract lux values from samples."""
    return [s.lux for s in samples]


def extract_pm25_values(samples: List[RawSensorSample]) -> List[float]:
    """Extract PM2.5 values from samples."""
    return [s.pm25 for s in samples]


def compute_delta_from_samples(
    samples: List[RawSensorSample],
    extractor: callable
) -> Optional[float]:
    """
    Compute the delta (max - min) for a given parameter.
    
    Args:
        samples: List of sensor samples.
        extractor: Function to extract the parameter values.
        
    Returns:
        Delta value, or None if insufficient data.
    """
    values = extractor(samples)
    if len(values) < 2:
        return None
    return max(values) - min(values)


def compute_stats_from_samples(
    samples: List[RawSensorSample],
    extractor: callable
) -> Optional[WindowStatistics]:
    """
    Compute full statistics for a given parameter.
    
    Args:
        samples: List of sensor samples.
        extractor: Function to extract the parameter values.
        
    Returns:
        WindowStatistics, or None if insufficient data.
    """
    values = extractor(samples)
    if len(values) < 2:
        return None
    return calculate_window_stats(values)


def moving_average(values: List[float], window: int) -> List[float]:
    """
    Calculate moving average of values.
    
    Args:
        values: Input values.
        window: Window size for averaging.
        
    Returns:
        List of averaged values (shorter by window-1).
    """
    if len(values) < window:
        return values.copy()
    
    result = []
    for i in range(len(values) - window + 1):
        window_values = values[i:i + window]
        result.append(sum(window_values) / len(window_values))
    return result


def detect_sudden_change(
    values: List[float],
    threshold: float,
    lookback: int = 5
) -> Tuple[bool, Optional[float]]:
    """
    Detect if there was a sudden change in recent values.
    
    Args:
        values: List of values (newest last).
        threshold: Change threshold to trigger detection.
        lookback: Number of recent values to check.
        
    Returns:
        Tuple of (change_detected, max_change_magnitude).
    """
    if len(values) < 2:
        return False, None
    
    recent = values[-lookback:] if len(values) >= lookback else values
    
    max_change = 0.0
    for i in range(1, len(recent)):
        change = abs(recent[i] - recent[i-1])
        max_change = max(max_change, change)
    
    return max_change >= threshold, max_change

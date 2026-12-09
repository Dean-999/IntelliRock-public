"""
Formatting utilities.
"""
from datetime import datetime
from typing import Optional


def format_timestamp(
    timestamp: float,
    fmt: str = "%Y-%m-%d %H:%M:%S"
) -> str:
    """
    Format a Unix timestamp to a string.
    
    Args:
        timestamp: Unix timestamp.
        fmt: strftime format string.
        
    Returns:
        Formatted date/time string.
    """
    return datetime.fromtimestamp(timestamp).strftime(fmt)


def format_duration(seconds: float) -> str:
    """
    Format a duration in seconds to a human-readable string.
    
    Args:
        seconds: Duration in seconds.
        
    Returns:
        Formatted duration string (e.g., "2h 15m 30s").
    """
    if seconds < 0:
        return "0s"
    
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    parts = []
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if secs > 0 or not parts:
        parts.append(f"{secs}s")
    
    return " ".join(parts)


def format_pm25(value: float) -> str:
    """
    Format PM2.5 value with unit.
    
    Args:
        value: PM2.5 value in µg/m³.
        
    Returns:
        Formatted string with unit.
    """
    return f"{value:.1f} µg/m³"


def format_temperature(value: float, unit: str = "C") -> str:
    """
    Format temperature value with unit.
    
    Args:
        value: Temperature value.
        unit: Temperature unit ('C' or 'F').
        
    Returns:
        Formatted string with unit.
    """
    return f"{value:.1f}°{unit}"


def format_humidity(value: float) -> str:
    """
    Format humidity value with unit.
    
    Args:
        value: Humidity value in percent.
        
    Returns:
        Formatted string with unit.
    """
    return f"{value:.1f}%"


def format_pressure(value: float) -> str:
    """
    Format pressure value with unit.
    
    Args:
        value: Pressure value in hPa.
        
    Returns:
        Formatted string with unit.
    """
    return f"{value:.1f} hPa"


def format_lux(value: float) -> str:
    """
    Format light value with unit.
    
    Args:
        value: Light value in lux.
        
    Returns:
        Formatted string with unit.
    """
    if value >= 1000:
        return f"{value/1000:.1f}k lux"
    return f"{value:.0f} lux"


def truncate(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """
    Truncate a string to a maximum length.
    
    Args:
        text: The text to truncate.
        max_length: Maximum length including suffix.
        suffix: Suffix to add if truncated.
        
    Returns:
        Truncated string.
    """
    if len(text) <= max_length:
        return text
    
    return text[:max_length - len(suffix)] + suffix

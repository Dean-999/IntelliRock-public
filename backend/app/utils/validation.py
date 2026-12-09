"""
Validation utilities.
"""
from typing import Optional, Any
import re


def is_valid_rock_type(rock_type: str) -> bool:
    """
    Validate a rock type name.
    
    Args:
        rock_type: The rock type to validate.
        
    Returns:
        True if valid, False otherwise.
    """
    if not rock_type or not isinstance(rock_type, str):
        return False
    
    # Must be between 2 and 50 characters
    if len(rock_type) < 2 or len(rock_type) > 50:
        return False
    
    # Must only contain alphanumeric, spaces, hyphens, underscores
    pattern = r"^[a-zA-Z0-9\s\-_]+$"
    return bool(re.match(pattern, rock_type))


def is_valid_experiment_id(experiment_id: str) -> bool:
    """
    Validate an experiment ID.
    
    Args:
        experiment_id: The ID to validate.
        
    Returns:
        True if valid, False otherwise.
    """
    if not experiment_id or not isinstance(experiment_id, str):
        return False
    
    # Must be between 10 and 100 characters
    if len(experiment_id) < 10 or len(experiment_id) > 100:
        return False
    
    # Must only contain alphanumeric, underscores, hyphens
    pattern = r"^[a-zA-Z0-9_\-]+$"
    return bool(re.match(pattern, experiment_id))


def validate_range(
    value: float,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    name: str = "value"
) -> float:
    """
    Validate a numeric value is within a range.
    
    Args:
        value: The value to validate.
        min_val: Minimum allowed value (inclusive).
        max_val: Maximum allowed value (inclusive).
        name: Name of the value for error messages.
        
    Returns:
        The validated value.
        
    Raises:
        ValueError: If value is outside the allowed range.
    """
    if min_val is not None and value < min_val:
        raise ValueError(f"{name} must be >= {min_val}, got {value}")
    
    if max_val is not None and value > max_val:
        raise ValueError(f"{name} must be <= {max_val}, got {value}")
    
    return value


def clamp(value: float, min_val: float, max_val: float) -> float:
    """
    Clamp a value to a range.
    
    Args:
        value: The value to clamp.
        min_val: Minimum allowed value.
        max_val: Maximum allowed value.
        
    Returns:
        The clamped value.
    """
    return max(min_val, min(max_val, value))


def safe_float(value: Any, default: float = 0.0) -> float:
    """
    Safely convert a value to float.
    
    Args:
        value: The value to convert.
        default: Default value if conversion fails.
        
    Returns:
        The float value or default.
    """
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

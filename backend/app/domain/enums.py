"""
Enumerations for domain types.
"""
from enum import Enum


class StabilityStatus(str, Enum):
    """Environment parameter stability status."""
    STABLE = "STABLE"
    UNSTABLE = "UNSTABLE"


class LightStatus(str, Enum):
    """Light condition status."""
    CONSISTENT = "CONSISTENT"
    SHIFT_DETECTED = "SHIFT_DETECTED"


class IntegrityStatus(str, Enum):
    """Overall measurement integrity status."""
    VALID = "VALID"
    COMPROMISED = "COMPROMISED"


class SystemMode(str, Enum):
    """System operating mode."""
    IDLE = "IDLE"
    RUNNING = "RUNNING"


class BaselineStatus(str, Enum):
    """Baseline calibration status."""
    VALID = "VALID"
    INVALID = "INVALID"
    UNKNOWN = "UNKNOWN"


class SensorType(str, Enum):
    """Types of sensors."""
    PM_SENSOR = "PM_SENSOR"
    ENV_SENSOR = "ENV_SENSOR"
    LIGHT_SENSOR = "LIGHT_SENSOR"


class ExperimentPhase(str, Enum):
    """Experiment execution phase."""
    IDLE = "IDLE"
    BASELINE = "BASELINE"
    MEASUREMENT = "MEASUREMENT"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ConsistencyStatus(str, Enum):
    """
    Vision side-valve consistency status.
    
    Does NOT override PM QC ACCEPT/REJECT decisions.
    Only flags whether the PM stats match the expected material priors.
    """
    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    UNKNOWN = "UNKNOWN"


class VisionMode(str, Enum):
    """
    Vision provider operating mode.
    
    - manual: Uses VISION_MANUAL_LABEL and VISION_CONFIDENCE env vars
    - mock: Returns deterministic top3 for testing
    - real: Actual vision model (stubbed with NotImplemented for now)
    """
    MANUAL = "manual"
    MOCK = "mock"
    REAL = "real"


class DustTendency(str, Enum):
    """Expected dust generation tendency for a material."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

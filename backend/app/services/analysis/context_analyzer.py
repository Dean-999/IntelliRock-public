"""
Context analyzer for deriving scientific context states from sensor data.
"""
from typing import Optional, List
import time

from app.domain.models import RawSensorSample, ContextState
from app.domain.enums import StabilityStatus, LightStatus, IntegrityStatus
from app.core.state_store import StateStore, get_state_store
from app.services.analysis.thresholds import (
    get_default_thresholds,
    get_env_thresholds,
    get_light_thresholds,
    get_integrity_thresholds,
    AnalysisConfig,
)
from app.services.analysis.window_stats import (
    compute_delta_from_samples,
    extract_temperature_values,
    extract_humidity_values,
    extract_pressure_values,
    extract_lux_values,
)
from app.logging_config import get_logger

logger = get_logger(__name__)


class ContextAnalyzer:
    """
    Analyzes sensor data to derive context states.
    
    Evaluates:
    - Temperature stability (STABLE/UNSTABLE)
    - Humidity stability (STABLE/UNSTABLE)
    - Pressure stability (STABLE/UNSTABLE)
    - Light consistency (CONSISTENT/SHIFT_DETECTED)
    - Overall integrity (VALID/COMPROMISED)
    """
    
    def __init__(
        self,
        state_store: Optional[StateStore] = None,
        config: Optional[AnalysisConfig] = None
    ):
        """
        Initialize the context analyzer.
        
        Args:
            state_store: State store to read samples from.
            config: Analysis configuration (uses defaults if not provided).
        """
        self._store = state_store or get_state_store()
        self._config = config or get_default_thresholds()
    
    def analyze(self) -> Optional[ContextState]:
        """
        Analyze current sensor state and return context.
        
        Returns:
            ContextState with all derived states, or None if insufficient data.
        """
        # Get latest sample for current values
        latest = self._store.get_latest()
        if latest is None:
            logger.debug("No samples available for analysis")
            return None
        
        # Get samples for environment window
        env_samples = self._store.get_samples_in_window(
            self._config.env_window_seconds
        )
        
        # Get samples for light window
        light_samples = self._store.get_samples_in_window(
            self._config.light_window_seconds
        )
        
        # Analyze environment stability
        temp_status = self._analyze_temperature(env_samples)
        humidity_status = self._analyze_humidity(env_samples)
        pressure_status = self._analyze_pressure(env_samples)
        
        # Analyze light consistency
        light_status, delta_lux = self._analyze_light(light_samples)
        
        # Determine overall integrity
        integrity = self._determine_integrity(
            temp_status, humidity_status, pressure_status, light_status
        )
        
        return ContextState(
            temp_status=temp_status.value,
            humidity_status=humidity_status.value,
            pressure_status=pressure_status.value,
            light_status=light_status.value,
            integrity=integrity.value,
            temperature=latest.temperature,
            humidity=latest.humidity,
            pressure=latest.pressure,
            lux=latest.lux,
            delta_lux=delta_lux,
            window_seconds=self._config.light_window_seconds,
            timestamp=time.time(),
        )
    
    def _analyze_temperature(
        self, 
        samples: List[RawSensorSample]
    ) -> StabilityStatus:
        """Analyze temperature stability."""
        thresholds = get_env_thresholds()
        
        if len(samples) < thresholds.min_samples:
            # Not enough data - assume stable
            return StabilityStatus.STABLE
        
        delta = compute_delta_from_samples(samples, extract_temperature_values)
        if delta is None:
            return StabilityStatus.STABLE
        
        if abs(delta) > thresholds.temperature_delta_max:
            return StabilityStatus.UNSTABLE
        
        return StabilityStatus.STABLE
    
    def _analyze_humidity(
        self, 
        samples: List[RawSensorSample]
    ) -> StabilityStatus:
        """Analyze humidity stability."""
        thresholds = get_env_thresholds()
        
        if len(samples) < thresholds.min_samples:
            return StabilityStatus.STABLE
        
        delta = compute_delta_from_samples(samples, extract_humidity_values)
        if delta is None:
            return StabilityStatus.STABLE
        
        if abs(delta) > thresholds.humidity_delta_max:
            return StabilityStatus.UNSTABLE
        
        return StabilityStatus.STABLE
    
    def _analyze_pressure(
        self, 
        samples: List[RawSensorSample]
    ) -> StabilityStatus:
        """Analyze pressure stability."""
        thresholds = get_env_thresholds()
        
        if len(samples) < thresholds.min_samples:
            return StabilityStatus.STABLE
        
        delta = compute_delta_from_samples(samples, extract_pressure_values)
        if delta is None:
            return StabilityStatus.STABLE
        
        if abs(delta) > thresholds.pressure_delta_max:
            return StabilityStatus.UNSTABLE
        
        return StabilityStatus.STABLE
    
    def _analyze_light(
        self, 
        samples: List[RawSensorSample]
    ) -> tuple[LightStatus, float]:
        """
        Analyze light consistency.
        
        Returns:
            Tuple of (status, delta_lux).
        """
        thresholds = get_light_thresholds()
        
        if len(samples) < thresholds.min_samples:
            return LightStatus.CONSISTENT, 0.0
        
        delta = compute_delta_from_samples(samples, extract_lux_values)
        if delta is None:
            return LightStatus.CONSISTENT, 0.0
        
        if abs(delta) > thresholds.lux_delta_max:
            return LightStatus.SHIFT_DETECTED, delta
        
        return LightStatus.CONSISTENT, delta
    
    def _determine_integrity(
        self,
        temp_status: StabilityStatus,
        humidity_status: StabilityStatus,
        pressure_status: StabilityStatus,
        light_status: LightStatus,
    ) -> IntegrityStatus:
        """
        Determine overall measurement integrity.
        
        Integrity is VALID only if all environment parameters are stable
        and light is consistent.
        """
        thresholds = get_integrity_thresholds()
        
        # Count unstable parameters
        unstable_count = sum([
            temp_status == StabilityStatus.UNSTABLE,
            humidity_status == StabilityStatus.UNSTABLE,
            pressure_status == StabilityStatus.UNSTABLE,
        ])
        
        # Check if any instability compromises integrity
        if unstable_count > thresholds.max_unstable_params:
            return IntegrityStatus.COMPROMISED
        
        # Check light status
        if (
            thresholds.light_shift_compromises and 
            light_status == LightStatus.SHIFT_DETECTED
        ):
            return IntegrityStatus.COMPROMISED
        
        return IntegrityStatus.VALID


# Global analyzer instance
_analyzer: Optional[ContextAnalyzer] = None


def get_context_analyzer() -> ContextAnalyzer:
    """Get the global context analyzer instance."""
    global _analyzer
    if _analyzer is None:
        _analyzer = ContextAnalyzer()
    return _analyzer


def reset_context_analyzer() -> None:
    """Reset the global context analyzer (for testing)."""
    global _analyzer
    _analyzer = None

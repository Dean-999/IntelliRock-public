"""
Material Consistency Checker for Vision Side-Valve.

Compares PM accepted-window statistics to material priors.
Does NOT override PM QC ACCEPT/REJECT decisions.
Only adds MATCH/MISMATCH/UNKNOWN flags.
"""
from dataclasses import dataclass
from typing import Optional, Literal
import time

from app.domain.enums import ConsistencyStatus, DustTendency, IntegrityStatus
from app.settings import settings
from app.services.material.prior_library import PriorLibrary, MaterialPrior, get_prior_library
from app.services.material.vision_provider import VisionResult, VisionService, get_vision_service
from app.logging_config import get_logger

logger = get_logger(__name__)


# Type alias for PM validity status
PMValidity = Literal["ACCEPT", "REJECT", "unknown"]


@dataclass
class ConsistencyInput:
    """
    Input data for consistency checking.
    
    Matches the spec:
    - pm_validity: "ACCEPT"|"REJECT"|"unknown"
    - baseline_mean: float|None
    - window_mean: float|None
    - window_std: float|None (optional, for zero baseline handling)
    - material_label: str|None
    - confidence: float|None
    """
    pm_validity: PMValidity = "unknown"
    baseline_mean: Optional[float] = None
    window_mean: Optional[float] = None
    window_std: Optional[float] = None
    material_label: Optional[str] = None
    confidence: Optional[float] = None


@dataclass 
class ConsistencyResult:
    """
    Result of consistency check.
    
    status: MATCH|MISMATCH|UNKNOWN
    reason: short string explaining the status
    suggested_action: recommended action
    """
    status: ConsistencyStatus
    reason: str
    suggested_action: str
    timestamp: float
    
    # Additional context for debugging/display
    material_label: Optional[str] = None
    confidence: Optional[float] = None
    dust_tendency: Optional[str] = None
    window_mean: Optional[float] = None
    baseline_mean: Optional[float] = None
    evidence_level: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "status": self.status.value,
            "reason": self.reason,
            "suggested_action": self.suggested_action,
            "timestamp": self.timestamp,
            "material_label": self.material_label,
            "confidence": self.confidence,
            "dust_tendency": self.dust_tendency,
            "window_mean": self.window_mean,
            "baseline_mean": self.baseline_mean,
            "evidence_level": self.evidence_level,
        }


class ConsistencyChecker:
    """
    Checks consistency between PM window stats and material priors.
    
    Rules (implemented exactly per spec):
    1. If pm_validity != "ACCEPT" OR baseline_mean/window_mean missing -> UNKNOWN
    2. If confidence is None or < CONSISTENCY_MIN_CONF -> UNKNOWN
    3. If dust_tendency in {"medium","high"}:
       - MISMATCH if window_mean <= baseline_mean*(1+DELTA_RATIO)
       - else MATCH
    4. If dust_tendency == "low":
       - MISMATCH if window_mean > baseline_mean*(1+0.50)
       - else MATCH
    5. If baseline_mean is 0 (or extremely small):
       - Use absolute delta check with epsilon from window_std or constant
    """
    
    def __init__(
        self,
        prior_library: Optional[PriorLibrary] = None,
        vision_service: Optional[VisionService] = None,
        min_confidence: Optional[float] = None,
        delta_ratio: Optional[float] = None,
        zero_baseline_epsilon: Optional[float] = None,
    ):
        """
        Initialize consistency checker.
        
        Args:
            prior_library: Prior library instance.
            vision_service: Vision service instance.
            min_confidence: Minimum confidence for check.
            delta_ratio: Delta ratio for medium/high dust.
            zero_baseline_epsilon: Epsilon for zero baseline handling.
        """
        self._library = prior_library or get_prior_library()
        self._vision = vision_service or get_vision_service()
        self._min_confidence = min_confidence if min_confidence is not None else settings.CONSISTENCY_MIN_CONF
        self._delta_ratio = delta_ratio if delta_ratio is not None else settings.CONSISTENCY_DELTA_RATIO
        self._zero_epsilon = zero_baseline_epsilon if zero_baseline_epsilon is not None else settings.CONSISTENCY_ZERO_BASELINE_EPSILON
        
        self._current_result: Optional[ConsistencyResult] = None
    
    def check(self, input_data: ConsistencyInput) -> ConsistencyResult:
        """
        Check consistency between PM stats and material priors.
        
        Args:
            input_data: ConsistencyInput with all required data.
            
        Returns:
            ConsistencyResult with status and reason.
        """
        now = time.time()
        
        # Rule 1: Check PM validity and stats availability
        if input_data.pm_validity != "ACCEPT":
            result = ConsistencyResult(
                status=ConsistencyStatus.UNKNOWN,
                reason="No valid window for comparison",
                suggested_action="Collect a valid baseline/window first",
                timestamp=now,
            )
            self._current_result = result
            return result
        
        if input_data.baseline_mean is None or input_data.window_mean is None:
            result = ConsistencyResult(
                status=ConsistencyStatus.UNKNOWN,
                reason="No valid window for comparison",
                suggested_action="Collect a valid baseline/window first",
                timestamp=now,
                baseline_mean=input_data.baseline_mean,
                window_mean=input_data.window_mean,
            )
            self._current_result = result
            return result
        
        # Rule 2: Check confidence
        if input_data.confidence is None or input_data.confidence < self._min_confidence:
            conf_str = f"{input_data.confidence:.0%}" if input_data.confidence else "None"
            result = ConsistencyResult(
                status=ConsistencyStatus.UNKNOWN,
                reason="Low vision confidence",
                suggested_action="Retake image / verify label",
                timestamp=now,
                material_label=input_data.material_label,
                confidence=input_data.confidence,
                window_mean=input_data.window_mean,
                baseline_mean=input_data.baseline_mean,
            )
            self._current_result = result
            return result
        
        # Get material prior
        material_label = input_data.material_label
        if not material_label:
            result = ConsistencyResult(
                status=ConsistencyStatus.UNKNOWN,
                reason="No material label provided",
                suggested_action="Run vision classification or set manual mode",
                timestamp=now,
                confidence=input_data.confidence,
                window_mean=input_data.window_mean,
                baseline_mean=input_data.baseline_mean,
            )
            self._current_result = result
            return result
        
        material = self._library.get_material(material_label)
        if material is None:
            result = ConsistencyResult(
                status=ConsistencyStatus.UNKNOWN,
                reason=f"Material '{material_label}' not in prior library",
                suggested_action="Add material to library or verify classification",
                timestamp=now,
                material_label=material_label,
                confidence=input_data.confidence,
                window_mean=input_data.window_mean,
                baseline_mean=input_data.baseline_mean,
            )
            self._current_result = result
            return result
        
        dust_tendency = material.dust_tendency
        baseline_mean = input_data.baseline_mean
        window_mean = input_data.window_mean
        
        # Rule 5: Handle zero/small baseline
        if baseline_mean <= 0 or baseline_mean < self._zero_epsilon:
            # Use absolute delta check
            epsilon = input_data.window_std if input_data.window_std else self._zero_epsilon
            
            if dust_tendency in (DustTendency.MEDIUM, DustTendency.HIGH):
                # Expect increase
                if window_mean > epsilon:
                    result = self._create_match_result(
                        material, input_data, now,
                        reason_suffix=" (zero baseline, absolute delta check)"
                    )
                else:
                    result = ConsistencyResult(
                        status=ConsistencyStatus.MISMATCH,
                        reason=f"Expected {dust_tendency.value} dust increase, but window mean ({window_mean:.1f}) below epsilon ({epsilon:.1f})",
                        suggested_action="Verify material classification matches actual sample",
                        timestamp=now,
                        material_label=material_label,
                        confidence=input_data.confidence,
                        dust_tendency=dust_tendency.value,
                        window_mean=window_mean,
                        baseline_mean=baseline_mean,
                        evidence_level=material.evidence_level,
                    )
            else:  # LOW dust
                # Expect minimal increase
                if window_mean <= epsilon * 2:
                    result = self._create_match_result(
                        material, input_data, now,
                        reason_suffix=" (zero baseline, absolute delta check)"
                    )
                else:
                    result = ConsistencyResult(
                        status=ConsistencyStatus.MISMATCH,
                        reason=f"Expected low dust, but window mean ({window_mean:.1f}) exceeds threshold ({epsilon * 2:.1f})",
                        suggested_action="Verify material classification or check for contamination",
                        timestamp=now,
                        material_label=material_label,
                        confidence=input_data.confidence,
                        dust_tendency=dust_tendency.value,
                        window_mean=window_mean,
                        baseline_mean=baseline_mean,
                        evidence_level=material.evidence_level,
                    )
            
            self._current_result = result
            return result
        
        # Rules 3 & 4: Normal baseline comparison
        if dust_tendency in (DustTendency.MEDIUM, DustTendency.HIGH):
            # Rule 3: medium/high dust
            threshold = baseline_mean * (1 + self._delta_ratio)
            
            if window_mean <= threshold:
                result = ConsistencyResult(
                    status=ConsistencyStatus.MISMATCH,
                    reason=f"Expected {dust_tendency.value} dust, but PM increase ({window_mean:.1f}) below threshold ({threshold:.1f})",
                    suggested_action="Verify material classification matches actual sample",
                    timestamp=now,
                    material_label=material_label,
                    confidence=input_data.confidence,
                    dust_tendency=dust_tendency.value,
                    window_mean=window_mean,
                    baseline_mean=baseline_mean,
                    evidence_level=material.evidence_level,
                )
            else:
                result = self._create_match_result(material, input_data, now)
                
        else:  # DustTendency.LOW
            # Rule 4: low dust
            threshold = baseline_mean * (1 + 0.50)
            
            if window_mean > threshold:
                result = ConsistencyResult(
                    status=ConsistencyStatus.MISMATCH,
                    reason=f"Expected low dust, but PM increase ({window_mean:.1f}) exceeds threshold ({threshold:.1f})",
                    suggested_action="Verify material classification or check for contamination",
                    timestamp=now,
                    material_label=material_label,
                    confidence=input_data.confidence,
                    dust_tendency=dust_tendency.value,
                    window_mean=window_mean,
                    baseline_mean=baseline_mean,
                    evidence_level=material.evidence_level,
                )
            else:
                result = self._create_match_result(material, input_data, now)
        
        self._current_result = result
        return result
    
    def _create_match_result(
        self,
        material: MaterialPrior,
        input_data: ConsistencyInput,
        timestamp: float,
        reason_suffix: str = "",
    ) -> ConsistencyResult:
        """Create a MATCH consistency result."""
        return ConsistencyResult(
            status=ConsistencyStatus.MATCH,
            reason=f"PM behavior consistent with {material.dust_tendency.value} dust material{reason_suffix}",
            suggested_action="Continue with measurement",
            timestamp=timestamp,
            material_label=input_data.material_label,
            confidence=input_data.confidence,
            dust_tendency=material.dust_tendency.value,
            window_mean=input_data.window_mean,
            baseline_mean=input_data.baseline_mean,
            evidence_level=material.evidence_level,
        )
    
    def check_simple(
        self,
        pm_validity: PMValidity,
        baseline_mean: Optional[float],
        window_mean: Optional[float],
        material_label: Optional[str],
        confidence: Optional[float],
        window_std: Optional[float] = None,
    ) -> ConsistencyResult:
        """
        Simplified check method with individual parameters.
        
        Convenience wrapper around check() for easier calling.
        """
        input_data = ConsistencyInput(
            pm_validity=pm_validity,
            baseline_mean=baseline_mean,
            window_mean=window_mean,
            window_std=window_std,
            material_label=material_label,
            confidence=confidence,
        )
        return self.check(input_data)
    
    def get_current_result(self) -> Optional[ConsistencyResult]:
        """Get the most recent consistency check result."""
        return self._current_result
    
    def check_with_vision(
        self,
        pm_validity: PMValidity,
        baseline_mean: Optional[float],
        window_mean: Optional[float],
        window_std: Optional[float] = None,
    ) -> ConsistencyResult:
        """
        Check consistency using current vision service state.
        
        Automatically gets material_label and confidence from vision service.
        """
        vision_result = self._vision.get_current_material()
        
        material_label = None
        confidence = None
        
        if vision_result:
            material_label = vision_result.label
            confidence = vision_result.confidence
        
        return self.check_simple(
            pm_validity=pm_validity,
            baseline_mean=baseline_mean,
            window_mean=window_mean,
            material_label=material_label,
            confidence=confidence,
            window_std=window_std,
        )


# Legacy compatibility aliases
@dataclass
class WindowStats:
    """Legacy window stats structure for backward compatibility."""
    window_mean: float
    window_std: Optional[float] = None
    sample_count: int = 0
    is_valid: bool = True


@dataclass
class BaselineStats:
    """Legacy baseline stats structure for backward compatibility."""
    baseline_mean: float
    baseline_std: Optional[float] = None


# Global consistency checker instance
_consistency_checker: Optional[ConsistencyChecker] = None


def get_consistency_checker() -> ConsistencyChecker:
    """Get the global consistency checker instance."""
    global _consistency_checker
    if _consistency_checker is None:
        _consistency_checker = ConsistencyChecker()
    return _consistency_checker


def reset_consistency_checker() -> None:
    """Reset the global consistency checker (for testing)."""
    global _consistency_checker
    _consistency_checker = None

"""
Vision Provider for material classification.

Supports three modes:
- manual: Uses environment variables for label/confidence
- mock: Returns deterministic top3 for testing
- real: Actual vision model (stubbed with NotImplemented)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
import time

from app.domain.enums import VisionMode
from app.settings import settings
from app.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class VisionResult:
    """Result from vision classification."""
    label: Optional[str]
    confidence: Optional[float]
    mode: str
    timestamp: float
    top3: List[Tuple[str, float]] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "label": self.label,
            "confidence": self.confidence,
            "mode": self.mode,
            "timestamp": self.timestamp,
            "top3": [{"label": l, "confidence": c} for l, c in self.top3],
        }


class VisionProvider(ABC):
    """Abstract base class for vision providers."""
    
    @abstractmethod
    def classify(self) -> VisionResult:
        """
        Classify the current material.
        
        Returns:
            VisionResult with classification data.
        """
        pass
    
    @abstractmethod
    def get_mode(self) -> VisionMode:
        """Get the provider's mode."""
        pass


class ManualVisionProvider(VisionProvider):
    """
    Manual vision provider using environment variables.
    
    Uses VISION_MANUAL_LABEL and VISION_CONFIDENCE from settings.
    """
    
    def __init__(self, label: Optional[str] = None, confidence: Optional[float] = None):
        """
        Initialize manual provider.
        
        Args:
            label: Override label (uses settings if not provided).
            confidence: Override confidence (uses settings if not provided).
        """
        self._label = label or settings.VISION_MANUAL_LABEL
        self._confidence = confidence if confidence is not None else settings.VISION_CONFIDENCE
    
    def classify(self) -> VisionResult:
        """Return manual classification based on settings."""
        return VisionResult(
            label=self._label.lower(),
            confidence=self._confidence,
            mode=VisionMode.MANUAL.value,
            timestamp=time.time(),
            top3=[(self._label.lower(), self._confidence)],
        )
    
    def get_mode(self) -> VisionMode:
        return VisionMode.MANUAL
    
    def set_label(self, label: str) -> None:
        """Update the manual label."""
        self._label = label.lower()
    
    def set_confidence(self, confidence: float) -> None:
        """Update the manual confidence."""
        self._confidence = max(0.0, min(1.0, confidence))


class MockVisionProvider(VisionProvider):
    """
    Mock vision provider for testing.
    
    Returns deterministic top3 predictions.
    """
    
    # Deterministic mock predictions for testing
    MOCK_TOP3: List[Tuple[str, float]] = [
        ("granite", 0.78),
        ("quartzite", 0.15),
        ("basalt", 0.05),
    ]
    
    def classify(self) -> VisionResult:
        """Return deterministic mock classification."""
        top3 = self.MOCK_TOP3
        return VisionResult(
            label=top3[0][0],
            confidence=top3[0][1],
            mode=VisionMode.MOCK.value,
            timestamp=time.time(),
            top3=top3,
        )
    
    def get_mode(self) -> VisionMode:
        return VisionMode.MOCK


class RealVisionProvider(VisionProvider):
    """
    Real vision provider using actual model.
    
    INTENTIONAL PLACEHOLDER:
    This provider returns a safe stub response with null classification data.
    Real vision inference requires implementing the image capture and model
    inference pipeline, which is not enabled in this deployment.
    
    To implement real vision:
    1. Add image capture from connected camera
    2. Integrate a trained material classification model
    3. Override the classify() method to return actual predictions
    
    The stub ensures the API remains functional in all modes without crashes,
    returning UNKNOWN consistency status with an explanatory reason.
    """
    
    # Reason message for consistency checker
    STUB_REASON = "Real vision inference not enabled in this deployment"
    STUB_ACTION = "Enable image capture and model inference"
    
    def classify(self) -> VisionResult:
        """
        Return a safe stub classification result.
        
        This is an intentional placeholder that returns null classification
        data instead of raising an exception. The consistency checker will
        handle this gracefully by returning UNKNOWN status.
        
        Returns:
            VisionResult with label=None, confidence=None, empty top3.
        """
        logger.info(
            "Real vision mode active but inference not implemented. "
            "Returning stub result with null classification."
        )
        
        return VisionResult(
            label=None,
            confidence=None,
            mode=VisionMode.REAL.value,
            timestamp=time.time(),
            top3=[],
        )
    
    def get_mode(self) -> VisionMode:
        return VisionMode.REAL


@dataclass
class MaterialOverride:
    """Temporary material override for testing."""
    label: str
    confidence: float
    created_at: float
    expires_at: float


class VisionService:
    """
    Vision service that manages the current vision provider.
    
    Stores the current material context in memory for API access.
    Supports temporary overrides that expire after a configurable time.
    """
    
    def __init__(self):
        self._provider: Optional[VisionProvider] = None
        self._current_result: Optional[VisionResult] = None
        self._override: Optional[MaterialOverride] = None
        self._initialize_provider()
    
    def _initialize_provider(self) -> None:
        """Initialize the vision provider based on settings."""
        mode_str = settings.VISION_MODE.lower()
        
        try:
            mode = VisionMode(mode_str)
        except ValueError:
            logger.warning(f"Invalid VISION_MODE '{mode_str}', defaulting to manual")
            mode = VisionMode.MANUAL
        
        if mode == VisionMode.MANUAL:
            self._provider = ManualVisionProvider()
        elif mode == VisionMode.MOCK:
            self._provider = MockVisionProvider()
        elif mode == VisionMode.REAL:
            self._provider = RealVisionProvider()
        
        logger.info(f"Vision service initialized in {mode.value} mode")
    
    def get_current_material(self) -> Optional[VisionResult]:
        """
        Get the current material classification.
        
        Returns override if set and not expired, otherwise current classification.
        """
        # Check override first
        if self._override:
            if time.time() < self._override.expires_at:
                return VisionResult(
                    label=self._override.label,
                    confidence=self._override.confidence,
                    mode="override",
                    timestamp=self._override.created_at,
                    top3=[(self._override.label, self._override.confidence)],
                )
            else:
                # Override expired
                logger.info("Material override expired")
                self._override = None
        
        return self._current_result
    
    def classify(self) -> VisionResult:
        """
        Perform classification and update current result.
        
        Returns:
            VisionResult with classification.
            
        Raises:
            NotImplementedError: If using real mode (not yet implemented).
        """
        if self._provider is None:
            raise RuntimeError("Vision provider not initialized")
        
        result = self._provider.classify()
        self._current_result = result
        
        # Handle null values from real mode stub
        if result.label is not None and result.confidence is not None:
            logger.debug(f"Classified material: {result.label} ({result.confidence:.2%})")
        else:
            logger.debug(f"Classification returned: label={result.label}, confidence={result.confidence}, mode={result.mode}")
        
        return result
    
    def set_override(self, label: str, confidence: float) -> VisionResult:
        """
        Set a temporary override for testing.
        
        Args:
            label: Override material label.
            confidence: Override confidence (0.0-1.0).
            
        Returns:
            The override VisionResult.
        """
        now = time.time()
        expires_minutes = settings.VISION_OVERRIDE_EXPIRES_MINUTES
        
        self._override = MaterialOverride(
            label=label.lower(),
            confidence=max(0.0, min(1.0, confidence)),
            created_at=now,
            expires_at=now + (expires_minutes * 60),
        )
        
        logger.info(
            f"Set vision override: {label} ({confidence:.2%}), "
            f"expires in {expires_minutes} minutes"
        )
        
        return VisionResult(
            label=self._override.label,
            confidence=self._override.confidence,
            mode="override",
            timestamp=self._override.created_at,
            top3=[(self._override.label, self._override.confidence)],
        )
    
    def clear_override(self) -> None:
        """Clear the temporary override."""
        self._override = None
        logger.info("Cleared vision override")
    
    def has_active_override(self) -> bool:
        """Check if there is an active (non-expired) override."""
        if self._override and time.time() < self._override.expires_at:
            return True
        return False
    
    def get_override_info(self) -> Optional[dict]:
        """Get information about the current override."""
        if not self._override:
            return None
        
        now = time.time()
        if now >= self._override.expires_at:
            return None
        
        return {
            "label": self._override.label,
            "confidence": self._override.confidence,
            "created_at": self._override.created_at,
            "expires_at": self._override.expires_at,
            "remaining_seconds": self._override.expires_at - now,
        }
    
    def get_mode(self) -> VisionMode:
        """Get the current provider mode."""
        if self._provider is None:
            return VisionMode.MANUAL
        return self._provider.get_mode()
    
    def update_manual_settings(
        self, 
        label: Optional[str] = None, 
        confidence: Optional[float] = None
    ) -> None:
        """
        Update manual provider settings.
        
        Only works if current provider is ManualVisionProvider.
        """
        if isinstance(self._provider, ManualVisionProvider):
            if label is not None:
                self._provider.set_label(label)
            if confidence is not None:
                self._provider.set_confidence(confidence)
            # Re-classify with new settings
            self.classify()


# Global vision service instance
_vision_service: Optional[VisionService] = None


def get_vision_service() -> VisionService:
    """Get the global vision service instance."""
    global _vision_service
    if _vision_service is None:
        _vision_service = VisionService()
    return _vision_service


def reset_vision_service() -> None:
    """Reset the global vision service (for testing)."""
    global _vision_service
    _vision_service = None

"""
Tests for vision providers including real mode safe stub.
"""
import pytest
import time
from unittest.mock import patch

from app.domain.enums import VisionMode
from app.services.material.vision_provider import (
    VisionResult,
    ManualVisionProvider,
    MockVisionProvider,
    RealVisionProvider,
    VisionService,
    get_vision_service,
    reset_vision_service,
)


class TestVisionResult:
    """Tests for VisionResult dataclass."""
    
    def test_vision_result_with_values(self):
        """Test VisionResult with actual values."""
        result = VisionResult(
            label="granite",
            confidence=0.85,
            mode="manual",
            timestamp=time.time(),
            top3=[("granite", 0.85), ("basalt", 0.10)],
        )
        
        assert result.label == "granite"
        assert result.confidence == 0.85
        assert result.mode == "manual"
        assert len(result.top3) == 2
    
    def test_vision_result_with_null_values(self):
        """Test VisionResult with null label and confidence (real mode stub)."""
        result = VisionResult(
            label=None,
            confidence=None,
            mode="real",
            timestamp=time.time(),
            top3=[],
        )
        
        assert result.label is None
        assert result.confidence is None
        assert result.mode == "real"
        assert result.top3 == []
    
    def test_vision_result_to_dict(self):
        """Test VisionResult.to_dict() conversion."""
        ts = time.time()
        result = VisionResult(
            label="granite",
            confidence=0.85,
            mode="manual",
            timestamp=ts,
            top3=[("granite", 0.85)],
        )
        
        result_dict = result.to_dict()
        
        assert result_dict["label"] == "granite"
        assert result_dict["confidence"] == 0.85
        assert result_dict["mode"] == "manual"
        assert result_dict["timestamp"] == ts
        assert len(result_dict["top3"]) == 1
    
    def test_vision_result_to_dict_with_nulls(self):
        """Test VisionResult.to_dict() with null values."""
        result = VisionResult(
            label=None,
            confidence=None,
            mode="real",
            timestamp=time.time(),
            top3=[],
        )
        
        result_dict = result.to_dict()
        
        assert result_dict["label"] is None
        assert result_dict["confidence"] is None
        assert result_dict["mode"] == "real"
        assert result_dict["top3"] == []


class TestManualVisionProvider:
    """Tests for ManualVisionProvider."""
    
    def test_classify_returns_configured_values(self):
        """Test that manual provider returns configured values."""
        provider = ManualVisionProvider(label="limestone", confidence=0.90)
        
        result = provider.classify()
        
        assert result.label == "limestone"
        assert result.confidence == 0.90
        assert result.mode == "manual"
    
    def test_get_mode_returns_manual(self):
        """Test that get_mode returns MANUAL."""
        provider = ManualVisionProvider()
        
        assert provider.get_mode() == VisionMode.MANUAL


class TestMockVisionProvider:
    """Tests for MockVisionProvider."""
    
    def test_classify_returns_deterministic_top3(self):
        """Test that mock provider returns deterministic values."""
        provider = MockVisionProvider()
        
        result = provider.classify()
        
        assert result.label == "granite"
        assert result.confidence == 0.78
        assert result.mode == "mock"
        assert len(result.top3) == 3
    
    def test_classify_is_consistent(self):
        """Test that mock provider returns same values each time."""
        provider = MockVisionProvider()
        
        result1 = provider.classify()
        result2 = provider.classify()
        
        assert result1.label == result2.label
        assert result1.confidence == result2.confidence
    
    def test_get_mode_returns_mock(self):
        """Test that get_mode returns MOCK."""
        provider = MockVisionProvider()
        
        assert provider.get_mode() == VisionMode.MOCK


class TestRealVisionProvider:
    """Tests for RealVisionProvider safe stub."""
    
    def test_classify_does_not_raise(self):
        """Test that real mode does NOT raise NotImplementedError."""
        provider = RealVisionProvider()
        
        # Should NOT raise - this is the key test
        result = provider.classify()
        
        assert result is not None
    
    def test_classify_returns_null_label(self):
        """Test that real mode returns label=None."""
        provider = RealVisionProvider()
        
        result = provider.classify()
        
        assert result.label is None
    
    def test_classify_returns_null_confidence(self):
        """Test that real mode returns confidence=None."""
        provider = RealVisionProvider()
        
        result = provider.classify()
        
        assert result.confidence is None
    
    def test_classify_returns_mode_real(self):
        """Test that real mode returns mode='real'."""
        provider = RealVisionProvider()
        
        result = provider.classify()
        
        assert result.mode == "real"
    
    def test_classify_returns_empty_top3(self):
        """Test that real mode returns empty top3 list."""
        provider = RealVisionProvider()
        
        result = provider.classify()
        
        assert result.top3 == []
    
    def test_classify_returns_valid_timestamp(self):
        """Test that real mode returns valid timestamp."""
        before = time.time()
        provider = RealVisionProvider()
        
        result = provider.classify()
        
        after = time.time()
        assert before <= result.timestamp <= after
    
    def test_get_mode_returns_real(self):
        """Test that get_mode returns REAL."""
        provider = RealVisionProvider()
        
        assert provider.get_mode() == VisionMode.REAL
    
    def test_real_provider_has_stub_reason_constant(self):
        """Test that RealVisionProvider has STUB_REASON constant."""
        assert hasattr(RealVisionProvider, 'STUB_REASON')
        assert "not enabled" in RealVisionProvider.STUB_REASON.lower()
    
    def test_real_provider_has_stub_action_constant(self):
        """Test that RealVisionProvider has STUB_ACTION constant."""
        assert hasattr(RealVisionProvider, 'STUB_ACTION')
        assert "enable" in RealVisionProvider.STUB_ACTION.lower()


class TestVisionServiceRealMode:
    """Tests for VisionService in real mode."""
    
    def test_real_mode_classify_does_not_raise(self):
        """Test that classify in real mode does not raise."""
        # Directly create a service with real provider
        service = VisionService()
        service._provider = RealVisionProvider()
        
        # Should NOT raise
        result = service.classify()
        
        assert result is not None
    
    def test_real_mode_returns_null_classification(self):
        """Test that real mode returns null label/confidence."""
        service = VisionService()
        service._provider = RealVisionProvider()
        
        result = service.classify()
        
        assert result.label is None
        assert result.confidence is None
    
    def test_real_mode_get_mode(self):
        """Test get_mode returns REAL."""
        service = VisionService()
        service._provider = RealVisionProvider()
        
        assert service.get_mode() == VisionMode.REAL


class TestConsistencyWithRealMode:
    """Tests for consistency checker behavior with real mode stub."""
    
    def test_consistency_returns_unknown_for_null_label(self):
        """Test that consistency checker returns UNKNOWN when label is None."""
        from app.services.material.consistency import ConsistencyChecker, ConsistencyInput
        from app.domain.enums import ConsistencyStatus
        
        checker = ConsistencyChecker()
        
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label=None,  # Real mode returns None
            confidence=None,  # Real mode returns None
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
    
    def test_consistency_returns_unknown_for_null_confidence(self):
        """Test that consistency checker returns UNKNOWN when confidence is None."""
        from app.services.material.consistency import ConsistencyChecker, ConsistencyInput
        from app.domain.enums import ConsistencyStatus
        
        checker = ConsistencyChecker()
        
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=None,  # Real mode returns None
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
        assert "confidence" in result.reason.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

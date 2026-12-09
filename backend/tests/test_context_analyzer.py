"""
Tests for the context analyzer.
"""
import pytest
import time

from app.core.state_store import StateStore
from app.domain.models import RawSensorSample
from app.domain.enums import StabilityStatus, LightStatus, IntegrityStatus
from app.services.analysis.context_analyzer import ContextAnalyzer
from app.services.analysis.thresholds import (
    AnalysisConfig,
    EnvironmentThresholds,
    LightThresholds,
    PMThresholds,
    IntegrityThresholds,
)


@pytest.fixture
def store():
    """Create a fresh state store for each test."""
    return StateStore(max_size=100)


@pytest.fixture
def config():
    """Create test configuration with smaller windows."""
    return AnalysisConfig(
        environment=EnvironmentThresholds(
            temperature_delta_max=1.0,
            humidity_delta_max=5.0,
            pressure_delta_max=2.0,
            min_samples=3,
        ),
        light=LightThresholds(
            lux_delta_max=50.0,
            lux_sudden_change=100.0,
            min_samples=3,
        ),
        pm=PMThresholds(),
        integrity=IntegrityThresholds(),
        env_window_seconds=60,
        light_window_seconds=30,
    )


@pytest.fixture
def analyzer(store, config):
    """Create analyzer with test configuration."""
    return ContextAnalyzer(state_store=store, config=config)


def create_sample(
    pm25=15.0,
    temp=22.0,
    humidity=45.0,
    pressure=1013.0,
    lux=350.0,
    timestamp=None
) -> RawSensorSample:
    """Helper to create a sensor sample."""
    return RawSensorSample(
        pm25=pm25,
        temperature=temp,
        humidity=humidity,
        pressure=pressure,
        lux=lux,
        timestamp=timestamp or time.time(),
    )


class TestContextAnalyzer:
    """Tests for ContextAnalyzer."""
    
    def test_analyze_no_data_returns_none(self, analyzer):
        """Analyzer returns None when no data available."""
        result = analyzer.analyze()
        assert result is None
    
    def test_stable_temperature(self, store, analyzer):
        """Temperature marked STABLE when delta within threshold."""
        base_time = time.time()
        
        # Add samples with minimal temperature variation (< 1.0°C)
        for i in range(5):
            store.push(create_sample(
                temp=22.0 + (i * 0.1),  # 22.0, 22.1, 22.2, 22.3, 22.4
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.temp_status == StabilityStatus.STABLE.value
    
    def test_unstable_temperature(self, store, analyzer):
        """Temperature marked UNSTABLE when delta exceeds threshold."""
        base_time = time.time()
        
        # Add samples with large temperature variation (> 1.0°C)
        for i in range(5):
            store.push(create_sample(
                temp=20.0 + (i * 0.5),  # 20.0, 20.5, 21.0, 21.5, 22.0 = 2.0 delta
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.temp_status == StabilityStatus.UNSTABLE.value
    
    def test_stable_humidity(self, store, analyzer):
        """Humidity marked STABLE when delta within threshold."""
        base_time = time.time()
        
        # Add samples with minimal humidity variation (< 5.0%)
        for i in range(5):
            store.push(create_sample(
                humidity=45.0 + (i * 0.5),
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.humidity_status == StabilityStatus.STABLE.value
    
    def test_unstable_humidity(self, store, analyzer):
        """Humidity marked UNSTABLE when delta exceeds threshold."""
        base_time = time.time()
        
        # Add samples with large humidity variation (> 5.0%)
        for i in range(5):
            store.push(create_sample(
                humidity=40.0 + (i * 2.0),  # 40, 42, 44, 46, 48 = 8% delta
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.humidity_status == StabilityStatus.UNSTABLE.value
    
    def test_consistent_light(self, store, analyzer):
        """Light marked CONSISTENT when delta within threshold."""
        base_time = time.time()
        
        # Add samples with minimal lux variation (< 50 lux)
        for i in range(5):
            store.push(create_sample(
                lux=350.0 + (i * 5.0),
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.light_status == LightStatus.CONSISTENT.value
    
    def test_shift_detected_light(self, store, analyzer):
        """Light marked SHIFT_DETECTED when delta exceeds threshold."""
        base_time = time.time()
        
        # Add samples with large lux variation (> 50 lux)
        for i in range(5):
            store.push(create_sample(
                lux=300.0 + (i * 20.0),  # 300, 320, 340, 360, 380 = 80 delta
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.light_status == LightStatus.SHIFT_DETECTED.value
    
    def test_integrity_valid_when_all_stable(self, store, analyzer):
        """Integrity is VALID when all parameters are stable."""
        base_time = time.time()
        
        # Add stable samples
        for i in range(5):
            store.push(create_sample(
                temp=22.0,
                humidity=45.0,
                pressure=1013.0,
                lux=350.0,
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.integrity == IntegrityStatus.VALID.value
    
    def test_integrity_compromised_with_unstable_temp(self, store, analyzer):
        """Integrity is COMPROMISED when temperature is unstable."""
        base_time = time.time()
        
        # Add samples with unstable temperature
        for i in range(5):
            store.push(create_sample(
                temp=20.0 + (i * 0.5),  # > 1.0 delta
                humidity=45.0,
                lux=350.0,
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.integrity == IntegrityStatus.COMPROMISED.value
    
    def test_integrity_compromised_with_light_shift(self, store, analyzer):
        """Integrity is COMPROMISED when light shift detected."""
        base_time = time.time()
        
        # Add samples with light shift
        for i in range(5):
            store.push(create_sample(
                temp=22.0,
                humidity=45.0,
                lux=300.0 + (i * 20.0),  # > 50 delta
                timestamp=base_time + i,
            ))
        
        result = analyzer.analyze()
        
        assert result is not None
        assert result.integrity == IntegrityStatus.COMPROMISED.value
    
    def test_returns_latest_values(self, store, analyzer):
        """Analyzer returns the latest sensor values."""
        base_time = time.time()
        
        store.push(create_sample(
            pm25=10.0,
            temp=20.0,
            humidity=40.0,
            lux=300.0,
            timestamp=base_time,
        ))
        store.push(create_sample(
            pm25=15.0,
            temp=22.5,
            humidity=45.0,
            lux=350.0,
            timestamp=base_time + 1,
        ))
        store.push(create_sample(
            pm25=20.0,
            temp=25.0,
            humidity=50.0,
            lux=400.0,
            timestamp=base_time + 2,
        ))
        
        result = analyzer.analyze()
        
        assert result is not None
        # Should have latest values
        assert result.temperature == 25.0
        assert result.humidity == 50.0
        assert result.lux == 400.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

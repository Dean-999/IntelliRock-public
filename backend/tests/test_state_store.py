"""
Tests for the state store ring buffer.
"""
import pytest
import time

from app.core.state_store import StateStore
from app.domain.models import RawSensorSample
from app.domain.enums import SystemMode, BaselineStatus


@pytest.fixture
def store():
    """Create a fresh state store for each test."""
    return StateStore(max_size=10)


def create_sample(timestamp=None) -> RawSensorSample:
    """Helper to create a sensor sample."""
    return RawSensorSample(
        pm25=15.0,
        temperature=22.0,
        humidity=45.0,
        pressure=1013.0,
        lux=350.0,
        timestamp=timestamp or time.time(),
    )


class TestStateStore:
    """Tests for StateStore ring buffer behavior."""
    
    def test_initial_state_empty(self, store):
        """Store starts empty."""
        assert store.size == 0
        assert store.get_latest() is None
        assert store.total_samples == 0
    
    def test_push_single_sample(self, store):
        """Can push a single sample."""
        sample = create_sample()
        store.push(sample)
        
        assert store.size == 1
        assert store.total_samples == 1
        
        latest = store.get_latest()
        assert latest is not None
        assert latest.pm25 == sample.pm25
    
    def test_push_multiple_samples(self, store):
        """Can push multiple samples."""
        for i in range(5):
            sample = create_sample()
            sample.pm25 = float(i)
            store.push(sample)
        
        assert store.size == 5
        assert store.total_samples == 5
        
        latest = store.get_latest()
        assert latest.pm25 == 4.0
    
    def test_ring_buffer_overflow(self, store):
        """Buffer evicts oldest samples when full."""
        # Store has max_size=10
        for i in range(15):
            sample = create_sample()
            sample.pm25 = float(i)
            store.push(sample)
        
        # Size should be capped at max_size
        assert store.size == 10
        # But total samples should track all pushes
        assert store.total_samples == 15
        
        # Oldest samples should be evicted
        # Should have samples 5-14
        latest = store.get_latest()
        assert latest.pm25 == 14.0
    
    def test_is_full(self, store):
        """is_full correctly reports buffer state."""
        assert not store.is_full
        
        for i in range(10):
            store.push(create_sample())
        
        assert store.is_full
    
    def test_get_recent(self, store):
        """get_recent returns the N most recent samples."""
        for i in range(5):
            sample = create_sample()
            sample.pm25 = float(i)
            store.push(sample)
        
        recent = store.get_recent(3)
        
        assert len(recent) == 3
        # Should be in chronological order (oldest first)
        assert recent[0].pm25 == 2.0
        assert recent[1].pm25 == 3.0
        assert recent[2].pm25 == 4.0
    
    def test_get_recent_more_than_available(self, store):
        """get_recent returns all samples if fewer than requested."""
        for i in range(3):
            store.push(create_sample())
        
        recent = store.get_recent(10)
        assert len(recent) == 3
    
    def test_get_samples_in_window(self, store):
        """get_samples_in_window returns samples within time window."""
        base_time = time.time()
        
        # Add samples at different times
        for i in range(5):
            sample = create_sample(timestamp=base_time + i)
            sample.pm25 = float(i)
            store.push(sample)
        
        # Get samples from last 2.5 seconds
        # Base_time + 4 (latest), so window includes base_time + 2, 3, 4
        samples = store.get_samples_in_window(2.5)
        
        # Should include samples with pm25 = 2, 3, 4
        assert len(samples) >= 2  # At least 2-3 samples
    
    def test_get_samples_between(self, store):
        """get_samples_between returns samples in time range."""
        base_time = time.time() - 100  # Start in past to avoid timing issues
        
        for i in range(5):
            sample = create_sample(timestamp=base_time + i)
            sample.pm25 = float(i)
            store.push(sample)
        
        samples = store.get_samples_between(base_time + 1, base_time + 3)
        
        pm25_values = [s.pm25 for s in samples]
        assert 1.0 in pm25_values
        assert 2.0 in pm25_values
        assert 3.0 in pm25_values
    
    def test_clear(self, store):
        """clear removes all samples."""
        for i in range(5):
            store.push(create_sample())
        
        assert store.size == 5
        
        store.clear()
        
        assert store.size == 0
        assert store.get_latest() is None
    
    def test_system_state(self, store):
        """System state can be set and retrieved."""
        state = store.get_system_state()
        
        assert state.mode == SystemMode.IDLE
        assert state.baseline_status == BaselineStatus.UNKNOWN
        
        store.set_mode(SystemMode.RUNNING)
        store.set_baseline_status(BaselineStatus.VALID)
        
        state = store.get_system_state()
        assert state.mode == SystemMode.RUNNING
        assert state.baseline_status == BaselineStatus.VALID
    
    def test_set_current_experiment(self, store):
        """Can set current experiment info."""
        store.set_current_experiment("test_123", started_at=1234567890.0)
        
        state = store.get_system_state()
        assert state.current_experiment_id == "test_123"
        assert state.experiment_started_at == 1234567890.0
    
    def test_get_stats(self, store):
        """get_stats returns buffer statistics."""
        base_time = time.time()
        
        for i in range(5):
            store.push(create_sample(timestamp=base_time + i))
        
        stats = store.get_stats()
        
        assert stats["size"] == 5
        assert stats["max_size"] == 10
        assert stats["total_samples"] == 5
        assert stats["is_full"] is False
        assert stats["oldest_timestamp"] == base_time
        assert stats["newest_timestamp"] == base_time + 4
        assert stats["time_span_seconds"] == 4.0
    
    def test_thread_safety(self, store):
        """Store is thread-safe for concurrent access."""
        import threading
        
        errors = []
        
        def push_samples():
            try:
                for i in range(100):
                    store.push(create_sample())
            except Exception as e:
                errors.append(e)
        
        def read_samples():
            try:
                for i in range(100):
                    store.get_latest()
                    store.get_recent(5)
            except Exception as e:
                errors.append(e)
        
        threads = [
            threading.Thread(target=push_samples),
            threading.Thread(target=push_samples),
            threading.Thread(target=read_samples),
            threading.Thread(target=read_samples),
        ]
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        assert len(errors) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

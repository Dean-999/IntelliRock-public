"""
In-memory ring buffer state store for sensor samples.
"""
from collections import deque
from dataclasses import dataclass, field
from typing import Optional, List, Deque
import threading
import time

from app.domain.models import RawSensorSample
from app.domain.enums import SystemMode, BaselineStatus
from app.settings import settings
from app.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class SystemStateInfo:
    """Current system state information."""
    mode: SystemMode = SystemMode.IDLE
    baseline_status: BaselineStatus = BaselineStatus.UNKNOWN
    current_experiment_id: Optional[str] = None
    experiment_started_at: Optional[float] = None


class StateStore:
    """
    Thread-safe in-memory ring buffer for sensor samples.
    
    Stores recent samples for analysis and provides query methods
    for retrieving samples within time windows.
    """
    
    def __init__(self, max_size: Optional[int] = None):
        """
        Initialize the state store.
        
        Args:
            max_size: Maximum number of samples to store (default from settings).
        """
        self._max_size = max_size or settings.RING_BUFFER_SIZE
        self._buffer: Deque[RawSensorSample] = deque(maxlen=self._max_size)
        self._lock = threading.RLock()
        self._system_state = SystemStateInfo()
        self._samples_total = 0
        
        logger.info(f"StateStore initialized with max_size={self._max_size}")
    
    def push(self, sample: RawSensorSample) -> None:
        """
        Add a sample to the ring buffer.
        
        Args:
            sample: The sensor sample to add.
        """
        with self._lock:
            self._buffer.append(sample)
            self._samples_total += 1
    
    def get_latest(self) -> Optional[RawSensorSample]:
        """
        Get the most recent sample.
        
        Returns:
            The latest sample, or None if buffer is empty.
        """
        with self._lock:
            if len(self._buffer) == 0:
                return None
            return self._buffer[-1]
    
    def get_samples_in_window(self, window_seconds: float) -> List[RawSensorSample]:
        """
        Get samples within a time window from now.
        
        Args:
            window_seconds: How many seconds back to look.
            
        Returns:
            List of samples within the window (oldest first).
        """
        cutoff = time.time() - window_seconds
        
        with self._lock:
            return [s for s in self._buffer if s.timestamp >= cutoff]
    
    def get_samples_between(
        self, 
        start_time: float, 
        end_time: Optional[float] = None
    ) -> List[RawSensorSample]:
        """
        Get samples between two timestamps.
        
        Args:
            start_time: Start timestamp (inclusive).
            end_time: End timestamp (inclusive), defaults to now.
            
        Returns:
            List of samples in the range (oldest first).
        """
        if end_time is None:
            end_time = time.time()
        
        with self._lock:
            return [
                s for s in self._buffer 
                if start_time <= s.timestamp <= end_time
            ]
    
    def get_recent(self, count: int) -> List[RawSensorSample]:
        """
        Get the N most recent samples.
        
        Args:
            count: Number of samples to retrieve.
            
        Returns:
            List of samples (oldest first).
        """
        with self._lock:
            samples = list(self._buffer)
            return samples[-count:] if len(samples) > count else samples
    
    @property
    def size(self) -> int:
        """Current number of samples in buffer."""
        with self._lock:
            return len(self._buffer)
    
    @property
    def max_size(self) -> int:
        """Maximum buffer capacity."""
        return self._max_size
    
    @property
    def total_samples(self) -> int:
        """Total number of samples ever added."""
        with self._lock:
            return self._samples_total
    
    @property
    def is_full(self) -> bool:
        """Check if buffer is at capacity."""
        with self._lock:
            return len(self._buffer) >= self._max_size
    
    def clear(self) -> None:
        """Clear all samples from the buffer."""
        with self._lock:
            self._buffer.clear()
            logger.info("StateStore buffer cleared")
    
    # System state methods
    
    def get_system_state(self) -> SystemStateInfo:
        """Get current system state."""
        with self._lock:
            return self._system_state
    
    def set_mode(self, mode: SystemMode) -> None:
        """Set current system mode."""
        with self._lock:
            self._system_state.mode = mode
            logger.info(f"System mode set to {mode.value}")
    
    def set_baseline_status(self, status: BaselineStatus) -> None:
        """Set baseline calibration status."""
        with self._lock:
            self._system_state.baseline_status = status
            logger.info(f"Baseline status set to {status.value}")
    
    def set_current_experiment(
        self, 
        experiment_id: Optional[str],
        started_at: Optional[float] = None
    ) -> None:
        """Set current experiment info."""
        with self._lock:
            self._system_state.current_experiment_id = experiment_id
            self._system_state.experiment_started_at = started_at or time.time()
    
    def get_stats(self) -> dict:
        """Get buffer statistics."""
        with self._lock:
            oldest = self._buffer[0].timestamp if len(self._buffer) > 0 else None
            newest = self._buffer[-1].timestamp if len(self._buffer) > 0 else None
            
            return {
                "size": len(self._buffer),
                "max_size": self._max_size,
                "total_samples": self._samples_total,
                "is_full": self.is_full,
                "oldest_timestamp": oldest,
                "newest_timestamp": newest,
                "time_span_seconds": (newest - oldest) if oldest and newest else 0,
            }


# Global state store instance
_state_store: Optional[StateStore] = None


def get_state_store() -> StateStore:
    """Get the global state store instance."""
    global _state_store
    if _state_store is None:
        _state_store = StateStore()
    return _state_store


def reset_state_store() -> StateStore:
    """Reset the global state store (for testing)."""
    global _state_store
    _state_store = StateStore()
    return _state_store

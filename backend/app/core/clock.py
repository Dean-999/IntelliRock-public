"""
Clock utilities for consistent time handling.
"""
import time
from typing import Optional


class Clock:
    """
    Abstraction for time operations.
    
    Allows for easy mocking in tests while providing
    consistent time handling in production.
    """
    
    def now(self) -> float:
        """Get current Unix timestamp."""
        return time.time()
    
    def monotonic(self) -> float:
        """Get monotonic time (for measuring intervals)."""
        return time.monotonic()
    
    def sleep(self, seconds: float) -> None:
        """Sleep for specified seconds."""
        time.sleep(seconds)


class MockClock(Clock):
    """
    Mock clock for testing with controllable time.
    """
    
    def __init__(self, start_time: Optional[float] = None):
        self._current_time = start_time or time.time()
        self._monotonic_time = 0.0
    
    def now(self) -> float:
        return self._current_time
    
    def monotonic(self) -> float:
        return self._monotonic_time
    
    def advance(self, seconds: float) -> None:
        """Advance both clocks by specified seconds."""
        self._current_time += seconds
        self._monotonic_time += seconds
    
    def set_time(self, timestamp: float) -> None:
        """Set the current Unix timestamp."""
        self._current_time = timestamp
    
    def sleep(self, seconds: float) -> None:
        """Mock sleep - just advances time."""
        self.advance(seconds)


# Default clock instance
_clock: Clock = Clock()


def get_clock() -> Clock:
    """Get the current clock instance."""
    return _clock


def set_clock(clock: Clock) -> None:
    """Set a custom clock (for testing)."""
    global _clock
    _clock = clock


def reset_clock() -> None:
    """Reset to the default real clock."""
    global _clock
    _clock = Clock()

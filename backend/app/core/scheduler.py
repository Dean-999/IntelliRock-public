"""
Background task scheduler for periodic sensor sampling.
"""
import asyncio
from typing import Optional, Callable, Awaitable
import time

from app.settings import settings, get_sampling_interval
from app.logging_config import get_logger

logger = get_logger(__name__)


class SamplingScheduler:
    """
    Manages periodic background sampling task.
    
    Runs a sampling function at a configurable frequency,
    ensuring consistent timing between samples.
    """
    
    def __init__(self):
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._sample_count = 0
        self._last_sample_time: Optional[float] = None
        self._error_count = 0
    
    @property
    def is_running(self) -> bool:
        return self._running
    
    @property
    def sample_count(self) -> int:
        return self._sample_count
    
    @property
    def error_count(self) -> int:
        return self._error_count
    
    async def start(self, sample_func: Callable[[], Awaitable[None]]) -> None:
        """
        Start the sampling scheduler.
        
        Args:
            sample_func: Async function to call on each sampling tick.
        """
        if self._running:
            logger.warning("Scheduler already running")
            return
        
        self._running = True
        self._sample_count = 0
        self._error_count = 0
        
        interval = get_sampling_interval()
        logger.info(f"Starting sampling scheduler at {settings.SAMPLING_FREQUENCY_HZ} Hz (interval={interval:.3f}s)")
        
        self._task = asyncio.create_task(
            self._sampling_loop(sample_func, interval)
        )
    
    async def stop(self) -> None:
        """Stop the sampling scheduler."""
        if not self._running:
            return
        
        self._running = False
        
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        
        logger.info(f"Sampling scheduler stopped. Total samples: {self._sample_count}, errors: {self._error_count}")
    
    async def _sampling_loop(
        self, 
        sample_func: Callable[[], Awaitable[None]], 
        interval: float
    ) -> None:
        """
        Main sampling loop with consistent timing.
        
        Uses monotonic time to maintain consistent sampling frequency
        regardless of processing time.
        """
        next_sample_time = time.monotonic()
        
        while self._running:
            try:
                # Execute sampling
                self._last_sample_time = time.time()
                await sample_func()
                self._sample_count += 1
                
            except Exception as e:
                self._error_count += 1
                logger.error(f"Sampling error: {e}")
            
            # Calculate next sample time (maintains consistent frequency)
            next_sample_time += interval
            sleep_time = next_sample_time - time.monotonic()
            
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
            else:
                # We're behind schedule - reset timing
                if sleep_time < -interval:
                    logger.warning(f"Sampling behind schedule by {-sleep_time:.3f}s, resetting timing")
                    next_sample_time = time.monotonic()
    
    def get_stats(self) -> dict:
        """Get scheduler statistics."""
        return {
            "is_running": self._running,
            "sample_count": self._sample_count,
            "error_count": self._error_count,
            "last_sample_time": self._last_sample_time,
            "sampling_frequency_hz": settings.SAMPLING_FREQUENCY_HZ,
        }


# Global scheduler instance
_scheduler: Optional[SamplingScheduler] = None


def get_scheduler() -> SamplingScheduler:
    """Get the global scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = SamplingScheduler()
    return _scheduler

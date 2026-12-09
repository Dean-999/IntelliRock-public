"""
Experiment lifecycle management.
"""
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
import time
import uuid

from app.domain.enums import ExperimentPhase, SystemMode
from app.core.state_store import get_state_store
from app.core.exceptions import (
    ExperimentError,
    ExperimentNotFoundError,
    ExperimentAlreadyRunningError,
)
from app.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class Experiment:
    """Experiment data structure."""
    id: str
    rock_type: str
    phase: ExperimentPhase
    started_at: float
    ended_at: Optional[float] = None
    samples_count: int = 0
    notes: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "rock_type": self.rock_type,
            "phase": self.phase.value,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "samples_count": self.samples_count,
            "notes": self.notes,
            "metadata": self.metadata,
        }


class ExperimentManager:
    """
    Manages experiment lifecycle.
    
    Handles creation, tracking, and completion of experiments.
    In this basic skeleton, experiments are stored in memory only.
    
    TODO: Add persistence to disk for production use.
    """
    
    def __init__(self):
        self._experiments: Dict[str, Experiment] = {}
        self._current_experiment_id: Optional[str] = None
    
    def create_experiment(
        self,
        rock_type: str,
        notes: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> dict:
        """
        Create a new experiment.
        
        Args:
            rock_type: Type of rock being tested.
            notes: Optional notes about the experiment.
            metadata: Optional additional metadata.
            
        Returns:
            Created experiment as dictionary.
            
        Raises:
            ExperimentAlreadyRunningError: If an experiment is already running.
        """
        if self._current_experiment_id is not None:
            raise ExperimentAlreadyRunningError(
                f"Experiment {self._current_experiment_id} is already running"
            )
        
        experiment_id = self._generate_id(rock_type)
        now = time.time()
        
        experiment = Experiment(
            id=experiment_id,
            rock_type=rock_type,
            phase=ExperimentPhase.BASELINE,
            started_at=now,
            notes=notes,
            metadata=metadata or {},
        )
        
        self._experiments[experiment_id] = experiment
        self._current_experiment_id = experiment_id
        
        # Update system state
        state_store = get_state_store()
        state_store.set_mode(SystemMode.RUNNING)
        state_store.set_current_experiment(experiment_id, now)
        
        logger.info(f"Created experiment: {experiment_id} for {rock_type}")
        
        return experiment.to_dict()
    
    def _generate_id(self, rock_type: str) -> str:
        """Generate a unique experiment ID."""
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        short_uuid = uuid.uuid4().hex[:6]
        clean_rock = rock_type.lower().replace(" ", "_")[:20]
        return f"{clean_rock}_{timestamp}_{short_uuid}"
    
    def get_experiment(self, experiment_id: str) -> dict:
        """
        Get experiment by ID.
        
        Args:
            experiment_id: The experiment ID.
            
        Returns:
            Experiment as dictionary.
            
        Raises:
            ExperimentNotFoundError: If experiment not found.
        """
        if experiment_id not in self._experiments:
            raise ExperimentNotFoundError(f"Experiment {experiment_id} not found")
        
        return self._experiments[experiment_id].to_dict()
    
    def get_current_experiment(self) -> Optional[dict]:
        """Get the currently running experiment, if any."""
        if self._current_experiment_id is None:
            return None
        
        return self._experiments[self._current_experiment_id].to_dict()
    
    def list_experiments(self) -> List[dict]:
        """List all experiments."""
        return [exp.to_dict() for exp in self._experiments.values()]
    
    def stop_experiment(self, experiment_id: str) -> dict:
        """
        Stop a running experiment.
        
        Args:
            experiment_id: The experiment ID to stop.
            
        Returns:
            Updated experiment as dictionary.
            
        Raises:
            ExperimentNotFoundError: If experiment not found.
        """
        if experiment_id not in self._experiments:
            raise ExperimentNotFoundError(f"Experiment {experiment_id} not found")
        
        experiment = self._experiments[experiment_id]
        experiment.phase = ExperimentPhase.COMPLETED
        experiment.ended_at = time.time()
        
        if self._current_experiment_id == experiment_id:
            self._current_experiment_id = None
            
            # Update system state
            state_store = get_state_store()
            state_store.set_mode(SystemMode.IDLE)
            state_store.set_current_experiment(None)
        
        logger.info(f"Stopped experiment: {experiment_id}")
        
        return experiment.to_dict()
    
    def update_phase(self, experiment_id: str, phase: ExperimentPhase) -> dict:
        """
        Update experiment phase.
        
        Args:
            experiment_id: The experiment ID.
            phase: New phase.
            
        Returns:
            Updated experiment as dictionary.
        """
        if experiment_id not in self._experiments:
            raise ExperimentNotFoundError(f"Experiment {experiment_id} not found")
        
        experiment = self._experiments[experiment_id]
        experiment.phase = phase
        
        logger.info(f"Updated experiment {experiment_id} phase to {phase.value}")
        
        return experiment.to_dict()
    
    def increment_samples(self, experiment_id: str, count: int = 1) -> None:
        """Increment the sample count for an experiment."""
        if experiment_id in self._experiments:
            self._experiments[experiment_id].samples_count += count


# Global experiment manager instance
_experiment_manager: Optional[ExperimentManager] = None


def get_experiment_manager() -> ExperimentManager:
    """Get the global experiment manager instance."""
    global _experiment_manager
    if _experiment_manager is None:
        _experiment_manager = ExperimentManager()
    return _experiment_manager


def reset_experiment_manager() -> None:
    """Reset the global experiment manager (for testing)."""
    global _experiment_manager
    _experiment_manager = None

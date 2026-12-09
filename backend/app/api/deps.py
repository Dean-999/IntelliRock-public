"""
API dependencies for dependency injection.
"""
from typing import Generator

from app.core.state_store import StateStore, get_state_store
from app.services.sensor_manager import SensorManager, get_sensor_manager
from app.services.analysis.context_analyzer import ContextAnalyzer, get_context_analyzer
from app.services.experiments.experiment_manager import (
    ExperimentManager,
    get_experiment_manager,
)


def get_store() -> StateStore:
    """Dependency to get the state store."""
    return get_state_store()


def get_sensors() -> SensorManager:
    """Dependency to get the sensor manager."""
    return get_sensor_manager()


def get_analyzer() -> ContextAnalyzer:
    """Dependency to get the context analyzer."""
    return get_context_analyzer()


def get_experiments() -> ExperimentManager:
    """Dependency to get the experiment manager."""
    return get_experiment_manager()

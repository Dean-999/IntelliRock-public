"""
Custom exceptions for the application.
"""


class IntelliRockError(Exception):
    """Base exception for IntelliRock application."""
    pass


class SensorError(IntelliRockError):
    """Error reading from a sensor."""
    pass


class SensorNotAvailableError(SensorError):
    """Sensor hardware or library not available."""
    pass


class SensorReadError(SensorError):
    """Error during sensor read operation."""
    pass


class StateStoreError(IntelliRockError):
    """Error with state storage."""
    pass


class ExperimentError(IntelliRockError):
    """Error with experiment management."""
    pass


class ExperimentNotFoundError(ExperimentError):
    """Experiment not found."""
    pass


class ExperimentAlreadyRunningError(ExperimentError):
    """An experiment is already running."""
    pass


class AnalysisError(IntelliRockError):
    """Error during data analysis."""
    pass


class InsufficientDataError(AnalysisError):
    """Not enough data points for analysis."""
    pass

"""
Experiment data logger for writing raw and derived state to files.
"""
from typing import Optional, Dict, Any
from pathlib import Path
import json
import time

from app.domain.models import RawSensorSample, ContextState
from app.storage.paths import get_run_directory, get_runs_directory, ensure_directory
from app.storage.writer_jsonl import JsonlWriter
from app.storage.writer_csv import CsvWriter
from app.logging_config import get_logger

logger = get_logger(__name__)

# Run summary CSV columns (minimal set for quick analysis)
RUN_SUMMARY_COLUMNS = [
    "run_id",
    "started_at",
    "completed_at",
    "duration_seconds",
    "material_label",
    "evidence_level",
    "consistency_status",
]


class ExperimentLogger:
    """
    Logs experiment data to files.
    
    Writes raw sensor samples and derived context states
    to JSONL files for later analysis.
    """
    
    def __init__(self, run_id: str):
        """
        Initialize logger for a specific run.
        
        Args:
            run_id: Unique identifier for this experiment run.
        """
        self._run_id = run_id
        self._run_dir = get_run_directory(run_id)
        ensure_directory(self._run_dir)
        
        # Initialize writers
        self._raw_writer = JsonlWriter(self._run_dir / "raw_samples.jsonl")
        self._context_writer = JsonlWriter(self._run_dir / "context_states.jsonl")
        self._event_writer = JsonlWriter(self._run_dir / "events.jsonl")
        
        # Write header/metadata
        self._write_metadata()
        
        logger.info(f"ExperimentLogger initialized for run {run_id} at {self._run_dir}")
    
    def _write_metadata(self) -> None:
        """Write run metadata."""
        metadata = {
            "run_id": self._run_id,
            "started_at": time.time(),
            "version": "1.0.0",
        }
        
        metadata_path = self._run_dir / "metadata.json"
        with open(metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)
    
    def log_sample(self, sample: RawSensorSample) -> None:
        """
        Log a raw sensor sample.
        
        Args:
            sample: The sensor sample to log.
        """
        self._raw_writer.write(sample.to_dict())
    
    def log_context(self, context: ContextState) -> None:
        """
        Log a derived context state.
        
        Args:
            context: The context state to log.
        """
        self._context_writer.write({
            "temp_status": context.temp_status,
            "humidity_status": context.humidity_status,
            "pressure_status": context.pressure_status,
            "light_status": context.light_status,
            "integrity": context.integrity,
            "temperature": context.temperature,
            "humidity": context.humidity,
            "pressure": context.pressure,
            "lux": context.lux,
            "delta_lux": context.delta_lux,
            "timestamp": context.timestamp,
        })
    
    def log_event(
        self, 
        event_type: str, 
        data: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Log an experiment event.
        
        Args:
            event_type: Type of event (e.g., "phase_change", "alarm").
            data: Optional event data.
        """
        self._event_writer.write({
            "type": event_type,
            "data": data or {},
            "timestamp": time.time(),
        })
    
    def close(self) -> None:
        """Close all writers and finalize the log."""
        self._raw_writer.close()
        self._context_writer.close()
        self._event_writer.close()
        
        # Write completion metadata
        metadata_path = self._run_dir / "metadata.json"
        with open(metadata_path, "r") as f:
            metadata = json.load(f)
        
        completed_at = time.time()
        metadata["completed_at"] = completed_at
        
        # Collect and add material context (Vision Side Valve)
        # This does NOT modify PM QC ACCEPT/REJECT logic
        material_context = self._collect_material_context()
        if material_context:
            metadata["material_context"] = material_context
        
        with open(metadata_path, "w") as f:
            json.dump(metadata, f, indent=2)
        
        # Append to run_summary.csv
        self._append_to_run_summary(metadata)
        
        logger.info(f"ExperimentLogger closed for run {self._run_id}")
    
    def _collect_material_context(self) -> Optional[Dict[str, Any]]:
        """
        Collect material context at run finalization.
        
        This is a side-valve feature that does NOT affect PM QC validity.
        """
        try:
            from app.services.experiments.material_collector import collect_material_context
            return collect_material_context()
        except Exception as e:
            logger.warning(f"Failed to collect material context: {e}")
            return None
    
    def _append_to_run_summary(self, metadata: Dict[str, Any]) -> None:
        """
        Append a summary row to runs/run_summary.csv.
        
        Creates the file if it doesn't exist.
        """
        try:
            runs_dir = get_runs_directory()
            summary_path = runs_dir / "run_summary.csv"
            
            # Extract material context fields
            material_context = metadata.get("material_context", {})
            material_info = material_context.get("material", {})
            consistency_info = material_context.get("consistency", {})
            
            started_at = metadata.get("started_at", 0)
            completed_at = metadata.get("completed_at", 0)
            duration = completed_at - started_at if completed_at and started_at else 0
            
            row = {
                "run_id": self._run_id,
                "started_at": started_at,
                "completed_at": completed_at,
                "duration_seconds": round(duration, 2),
                "material_label": material_info.get("label"),
                "evidence_level": material_info.get("evidence_level"),
                "consistency_status": consistency_info.get("status"),
            }
            
            # Use CsvWriter with predefined columns
            with CsvWriter(summary_path, columns=RUN_SUMMARY_COLUMNS) as writer:
                writer.write(row)
            
            logger.info(f"Appended run {self._run_id} to run_summary.csv")
            
        except Exception as e:
            logger.warning(f"Failed to append to run_summary.csv: {e}")
    
    @property
    def run_directory(self) -> Path:
        """Get the run directory path."""
        return self._run_dir


# Active loggers by run ID
_active_loggers: Dict[str, ExperimentLogger] = {}


def create_logger(run_id: str) -> ExperimentLogger:
    """Create a new experiment logger."""
    if run_id in _active_loggers:
        raise ValueError(f"Logger for run {run_id} already exists")
    
    logger = ExperimentLogger(run_id)
    _active_loggers[run_id] = logger
    return logger


def get_logger_for_run(run_id: str) -> Optional[ExperimentLogger]:
    """Get an existing logger by run ID."""
    return _active_loggers.get(run_id)


def close_logger(run_id: str) -> None:
    """Close and remove a logger."""
    if run_id in _active_loggers:
        _active_loggers[run_id].close()
        del _active_loggers[run_id]

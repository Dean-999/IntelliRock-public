"""
Tests for experiment logger and run-level material context logging.
"""
import pytest
import json
import time
import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock

from app.services.experiments.logger import ExperimentLogger, RUN_SUMMARY_COLUMNS
from app.services.experiments.material_collector import (
    collect_material_context,
    get_material_summary_fields,
)
from app.storage.writer_csv import read_csv


@pytest.fixture
def temp_runs_dir():
    """Create a temporary runs directory."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def mock_runs_directory(temp_runs_dir, monkeypatch):
    """Mock the runs directory to use temp dir."""
    monkeypatch.setattr(
        "app.services.experiments.logger.get_run_directory",
        lambda run_id: temp_runs_dir / run_id
    )
    monkeypatch.setattr(
        "app.services.experiments.logger.get_runs_directory",
        lambda: temp_runs_dir
    )
    monkeypatch.setattr(
        "app.storage.paths.get_runs_directory",
        lambda: temp_runs_dir
    )
    return temp_runs_dir


class TestMaterialCollector:
    """Tests for the material context collector."""
    
    def test_collect_material_context_returns_correct_structure(self):
        """Test that collect_material_context returns expected structure."""
        context = collect_material_context()
        
        # Should return a dictionary (mock mode should always work)
        assert context is not None
        assert isinstance(context, dict)
        
        # Verify top-level keys
        assert "vision" in context
        assert "material" in context
        assert "consistency" in context
        assert "library" in context
    
    def test_collect_material_context_vision_fields(self):
        """Test vision section has required fields."""
        context = collect_material_context()
        
        assert context is not None
        vision = context["vision"]
        
        assert "mode" in vision
        assert "top1_label" in vision
        assert "top1_confidence" in vision
        assert "top3" in vision
        assert "model_version" in vision
        
        # Verify types
        assert isinstance(vision["mode"], str)
        assert isinstance(vision["top1_label"], str)
        assert isinstance(vision["top1_confidence"], (int, float))
        assert isinstance(vision["top3"], list)
    
    def test_collect_material_context_material_fields(self):
        """Test material section has required fields."""
        context = collect_material_context()
        
        assert context is not None
        material = context["material"]
        
        assert "label" in material
        assert "prior_id" in material
        assert "family" in material
        assert "dust_tendency" in material
        assert "evidence_level" in material
    
    def test_collect_material_context_consistency_fields(self):
        """Test consistency section has required fields."""
        context = collect_material_context()
        
        assert context is not None
        consistency = context["consistency"]
        
        assert "status" in consistency
        assert "reason" in consistency
        assert "suggested_action" in consistency
        
        # Status should be one of the valid values
        assert consistency["status"] in ["MATCH", "MISMATCH", "UNKNOWN"]
    
    def test_collect_material_context_library_fields(self):
        """Test library section has required fields."""
        context = collect_material_context()
        
        assert context is not None
        library = context["library"]
        
        assert "seed_version" in library
        assert isinstance(library["seed_version"], int)
    
    def test_get_material_summary_fields_returns_csv_fields(self):
        """Test get_material_summary_fields returns correct keys."""
        summary = get_material_summary_fields()
        
        assert "material_label" in summary
        assert "evidence_level" in summary
        assert "consistency_status" in summary
    
    def test_consistency_unknown_reason_logged_when_no_stats(self):
        """Test that UNKNOWN status includes reason when stats missing."""
        context = collect_material_context()
        
        assert context is not None
        # Without sensor data, should be UNKNOWN
        assert context["consistency"]["status"] == "UNKNOWN"
        # Should have a reason explaining why
        assert len(context["consistency"]["reason"]) > 0


class TestExperimentLogger:
    """Tests for ExperimentLogger with material context."""
    
    def test_logger_creates_metadata_json(self, mock_runs_directory):
        """Test that logger creates metadata.json."""
        run_id = "test_run_001"
        logger = ExperimentLogger(run_id)
        
        metadata_path = mock_runs_directory / run_id / "metadata.json"
        assert metadata_path.exists()
        
        logger.close()
    
    def test_logger_close_adds_completed_at(self, mock_runs_directory):
        """Test that close() adds completed_at to metadata."""
        run_id = "test_run_002"
        logger = ExperimentLogger(run_id)
        
        start_time = time.time()
        logger.close()
        
        metadata_path = mock_runs_directory / run_id / "metadata.json"
        with open(metadata_path) as f:
            metadata = json.load(f)
        
        assert "completed_at" in metadata
        assert metadata["completed_at"] >= start_time
    
    def test_logger_close_adds_material_context(self, mock_runs_directory):
        """Test that close() adds material_context to metadata."""
        run_id = "test_run_003"
        logger = ExperimentLogger(run_id)
        logger.close()
        
        metadata_path = mock_runs_directory / run_id / "metadata.json"
        with open(metadata_path) as f:
            metadata = json.load(f)
        
        # Material context should be present
        assert "material_context" in metadata
        
        context = metadata["material_context"]
        assert "vision" in context
        assert "material" in context
        assert "consistency" in context
        assert "library" in context
    
    def test_logger_close_creates_run_summary_csv(self, mock_runs_directory):
        """Test that close() creates/appends to run_summary.csv."""
        run_id = "test_run_004"
        logger = ExperimentLogger(run_id)
        logger.close()
        
        summary_path = mock_runs_directory / "run_summary.csv"
        assert summary_path.exists()
        
        # Read and verify content
        rows = read_csv(summary_path)
        assert len(rows) >= 1
        
        # Find our run
        run_row = next((r for r in rows if r["run_id"] == run_id), None)
        assert run_row is not None
        assert "material_label" in run_row
        assert "evidence_level" in run_row
        assert "consistency_status" in run_row
    
    def test_run_summary_csv_has_correct_columns(self, mock_runs_directory):
        """Test that run_summary.csv has the expected columns."""
        run_id = "test_run_005"
        logger = ExperimentLogger(run_id)
        logger.close()
        
        summary_path = mock_runs_directory / "run_summary.csv"
        rows = read_csv(summary_path)
        
        if rows:
            row_keys = set(rows[0].keys())
            expected_keys = set(RUN_SUMMARY_COLUMNS)
            assert row_keys == expected_keys
    
    def test_multiple_runs_append_to_same_csv(self, mock_runs_directory):
        """Test that multiple runs append to the same CSV."""
        run_ids = ["test_run_a", "test_run_b", "test_run_c"]
        
        for run_id in run_ids:
            logger = ExperimentLogger(run_id)
            logger.close()
        
        summary_path = mock_runs_directory / "run_summary.csv"
        rows = read_csv(summary_path)
        
        # Should have all three runs
        found_ids = {r["run_id"] for r in rows}
        assert found_ids == set(run_ids)
    
    def test_material_context_includes_consistency_status(self, mock_runs_directory):
        """Test that material_context includes consistency status."""
        run_id = "test_run_006"
        logger = ExperimentLogger(run_id)
        logger.close()
        
        metadata_path = mock_runs_directory / run_id / "metadata.json"
        with open(metadata_path) as f:
            metadata = json.load(f)
        
        assert metadata["material_context"]["consistency"]["status"] in [
            "MATCH", "MISMATCH", "UNKNOWN"
        ]
    
    def test_material_context_preserves_reason_for_unknown(self, mock_runs_directory):
        """Test that UNKNOWN status preserves the reason."""
        run_id = "test_run_007"
        logger = ExperimentLogger(run_id)
        logger.close()
        
        metadata_path = mock_runs_directory / run_id / "metadata.json"
        with open(metadata_path) as f:
            metadata = json.load(f)
        
        context = metadata["material_context"]
        if context["consistency"]["status"] == "UNKNOWN":
            # Should have a reason
            assert len(context["consistency"]["reason"]) > 0
    
    def test_logger_does_not_fail_if_material_collection_fails(self, mock_runs_directory):
        """Test that logger completes even if material collection fails."""
        run_id = "test_run_008"
        
        with patch(
            "app.services.experiments.logger.ExperimentLogger._collect_material_context",
            return_value=None
        ):
            logger = ExperimentLogger(run_id)
            logger.close()
        
        # Should still complete and write metadata
        metadata_path = mock_runs_directory / run_id / "metadata.json"
        assert metadata_path.exists()
        
        with open(metadata_path) as f:
            metadata = json.load(f)
        
        assert "completed_at" in metadata
        # material_context may be absent, which is OK


class TestMaterialContextBackwardCompatibility:
    """Tests ensuring backward compatibility."""
    
    def test_material_context_is_additive(self, mock_runs_directory):
        """Test that material_context is additive - doesn't remove existing fields."""
        run_id = "test_run_compat_001"
        logger = ExperimentLogger(run_id)
        
        # Check initial metadata has run_id, started_at, version
        metadata_path = mock_runs_directory / run_id / "metadata.json"
        with open(metadata_path) as f:
            initial_metadata = json.load(f)
        
        initial_keys = set(initial_metadata.keys())
        
        logger.close()
        
        with open(metadata_path) as f:
            final_metadata = json.load(f)
        
        # All initial keys should still be present
        for key in initial_keys:
            assert key in final_metadata
        
        # Plus the new ones
        assert "completed_at" in final_metadata
        assert "material_context" in final_metadata
    
    def test_existing_metadata_not_overwritten(self, mock_runs_directory):
        """Test that existing metadata fields are preserved."""
        run_id = "test_run_compat_002"
        logger = ExperimentLogger(run_id)
        
        # Read initial values
        metadata_path = mock_runs_directory / run_id / "metadata.json"
        with open(metadata_path) as f:
            initial_metadata = json.load(f)
        
        initial_run_id = initial_metadata["run_id"]
        initial_started_at = initial_metadata["started_at"]
        initial_version = initial_metadata["version"]
        
        logger.close()
        
        with open(metadata_path) as f:
            final_metadata = json.load(f)
        
        # Original values should be unchanged
        assert final_metadata["run_id"] == initial_run_id
        assert final_metadata["started_at"] == initial_started_at
        assert final_metadata["version"] == initial_version


class TestNoQCModification:
    """Tests ensuring PM QC logic is not modified."""
    
    def test_collect_material_context_does_not_modify_state_store(self):
        """Test that collecting context doesn't modify state store."""
        from app.core.state_store import get_state_store
        
        store = get_state_store()
        
        # Get initial state
        initial_size = store.size
        initial_total = store.total_samples
        
        # Collect material context
        collect_material_context()
        
        # State should be unchanged
        assert store.size == initial_size
        assert store.total_samples == initial_total
    
    def test_material_context_only_reads_pm_stats(self):
        """Test that material context only reads, not writes PM stats."""
        from app.core.state_store import get_state_store
        from app.domain.models import RawSensorSample
        
        store = get_state_store()
        
        # Add a sample
        sample = RawSensorSample(
            pm25=25.0,
            temperature=22.0,
            humidity=50.0,
            pressure=1013.0,
            lux=500.0,
            timestamp=time.time(),
        )
        store.push(sample)
        
        initial_count = store.size
        initial_total = store.total_samples
        
        # Collect context
        collect_material_context()
        
        # Sample count should be same (no samples added or removed)
        assert store.size == initial_count
        assert store.total_samples == initial_total

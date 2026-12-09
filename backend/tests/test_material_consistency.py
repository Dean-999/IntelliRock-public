"""
Tests for the material consistency checker (Vision Side-Valve).

Tests cover (>= 12 tests as required):
1. UNKNOWN when PM validity is REJECT
2. UNKNOWN when PM validity is unknown
3. UNKNOWN when baseline_mean is None
4. UNKNOWN when window_mean is None
5. UNKNOWN when confidence is None
6. UNKNOWN when confidence < CONSISTENCY_MIN_CONF
7. MATCH for medium dust when window_mean > threshold
8. MISMATCH for medium dust when window_mean <= threshold
9. MATCH for high dust when window_mean > threshold
10. MISMATCH for high dust when window_mean <= threshold
11. MATCH for low dust when window_mean <= threshold
12. MISMATCH for low dust when window_mean > threshold
13. UNKNOWN when material not in library
14. Handle baseline_mean = 0 (zero baseline edge case)
15. Handle very small baseline_mean
"""
import pytest
import tempfile
import sqlite3
from pathlib import Path

from app.domain.enums import ConsistencyStatus, DustTendency
from app.services.material.consistency import (
    ConsistencyChecker,
    ConsistencyInput,
    ConsistencyResult,
)
from app.services.material.db import MaterialDatabase
from app.services.material.prior_library import PriorLibrary


@pytest.fixture
def test_db():
    """Create a test database with materials for testing."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE materials (
            id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            family TEXT NOT NULL,
            notes TEXT
        );
        CREATE TABLE priors (
            id TEXT PRIMARY KEY,
            material_id TEXT NOT NULL,
            process TEXT NOT NULL,
            dust_tendency TEXT NOT NULL,
            expected_pattern TEXT NOT NULL,
            statement TEXT NOT NULL,
            evidence_level TEXT NOT NULL,
            updated_at REAL NOT NULL
        );
        CREATE TABLE refs (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            source TEXT NOT NULL,
            year TEXT,
            doi TEXT,
            url TEXT,
            one_line_summary TEXT
        );
        CREATE TABLE prior_refs (
            prior_id TEXT NOT NULL,
            ref_id TEXT NOT NULL,
            PRIMARY KEY(prior_id, ref_id)
        );
        CREATE TABLE metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        
        INSERT INTO materials VALUES ('granite', 'Granite', 'silicate', 'Medium dust');
        INSERT INTO materials VALUES ('limestone', 'Limestone', 'carbonate', 'High dust');
        INSERT INTO materials VALUES ('basalt', 'Basalt', 'silicate', 'Low dust');
        
        INSERT INTO priors VALUES (
            'granite_abrasion', 'granite', 'abrasion', 'medium',
            'sustained elevation', 'Granite dust statement', 'A', 1234567890.0
        );
        INSERT INTO priors VALUES (
            'limestone_abrasion', 'limestone', 'abrasion', 'high',
            'high sustained elevation', 'Limestone dust statement', 'B', 1234567890.0
        );
        INSERT INTO priors VALUES (
            'basalt_abrasion', 'basalt', 'abrasion', 'low',
            'modest elevation', 'Basalt dust statement', 'B', 1234567890.0
        );
        
        INSERT INTO metadata VALUES ('seed_version', '1');
    """)
    conn.commit()
    conn.close()
    
    yield db_path
    
    Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def checker(test_db):
    """Create a consistency checker with test database."""
    db = MaterialDatabase(test_db)
    library = PriorLibrary(database=db)
    
    return ConsistencyChecker(
        prior_library=library,
        vision_service=None,  # We'll provide input directly
        min_confidence=0.60,
        delta_ratio=0.15,
        zero_baseline_epsilon=1.0,
    )


class TestConsistencyChecker:
    """Tests for ConsistencyChecker."""
    
    # Test 1: UNKNOWN when PM validity is REJECT
    def test_unknown_when_pm_rejected(self, checker):
        """Test UNKNOWN status when PM validity is REJECT."""
        input_data = ConsistencyInput(
            pm_validity="REJECT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
        assert "No valid window" in result.reason
        assert "Collect" in result.suggested_action
    
    # Test 2: UNKNOWN when PM validity is unknown
    def test_unknown_when_pm_unknown(self, checker):
        """Test UNKNOWN status when PM validity is unknown."""
        input_data = ConsistencyInput(
            pm_validity="unknown",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
        assert "No valid window" in result.reason
    
    # Test 3: UNKNOWN when baseline_mean is None
    def test_unknown_when_baseline_none(self, checker):
        """Test UNKNOWN status when baseline_mean is None."""
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=None,
            window_mean=50.0,
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
        assert "No valid window" in result.reason
    
    # Test 4: UNKNOWN when window_mean is None
    def test_unknown_when_window_none(self, checker):
        """Test UNKNOWN status when window_mean is None."""
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=None,
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
        assert "No valid window" in result.reason
    
    # Test 5: UNKNOWN when confidence is None
    def test_unknown_when_confidence_none(self, checker):
        """Test UNKNOWN status when confidence is None."""
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=None,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
        assert "Low vision confidence" in result.reason
        assert "Retake" in result.suggested_action
    
    # Test 6: UNKNOWN when confidence < CONSISTENCY_MIN_CONF
    def test_unknown_when_low_confidence(self, checker):
        """Test UNKNOWN status when confidence is below threshold."""
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=0.50,  # Below 0.60 threshold
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
        assert "Low vision confidence" in result.reason
    
    # Test 7: MATCH for medium dust when window_mean > threshold
    def test_match_medium_dust_above_threshold(self, checker):
        """Test MATCH for medium dust material when PM exceeds threshold."""
        # Granite has MEDIUM dust tendency
        # Threshold = 30.0 * (1 + 0.15) = 34.5
        # Window mean 50.0 > 34.5 -> MATCH
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.MATCH
        assert "consistent" in result.reason.lower()
    
    # Test 8: MISMATCH for medium dust when window_mean <= threshold
    def test_mismatch_medium_dust_below_threshold(self, checker):
        """Test MISMATCH for medium dust material when PM is below threshold."""
        # Granite has MEDIUM dust tendency
        # Threshold = 30.0 * (1 + 0.15) = 34.5
        # Window mean 32.0 <= 34.5 -> MISMATCH
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=32.0,
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.MISMATCH
        assert "medium" in result.reason.lower()
    
    # Test 9: MATCH for high dust when window_mean > threshold
    def test_match_high_dust_above_threshold(self, checker):
        """Test MATCH for high dust material when PM exceeds threshold."""
        # Limestone has HIGH dust tendency
        # Threshold = 30.0 * (1 + 0.15) = 34.5
        # Window mean 60.0 > 34.5 -> MATCH
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=60.0,
            material_label="limestone",
            confidence=0.90,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.MATCH
    
    # Test 10: MISMATCH for high dust when window_mean <= threshold
    def test_mismatch_high_dust_below_threshold(self, checker):
        """Test MISMATCH for high dust material when PM is below threshold."""
        # Limestone has HIGH dust tendency
        # Threshold = 30.0 * (1 + 0.15) = 34.5
        # Window mean 32.0 <= 34.5 -> MISMATCH
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=32.0,
            material_label="limestone",
            confidence=0.90,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.MISMATCH
        assert "high" in result.reason.lower()
    
    # Test 11: MATCH for low dust when window_mean <= threshold
    def test_match_low_dust_below_threshold(self, checker):
        """Test MATCH for low dust material when PM is below threshold."""
        # Basalt has LOW dust tendency
        # Threshold = 30.0 * (1 + 0.50) = 45.0
        # Window mean 35.0 <= 45.0 -> MATCH
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=35.0,
            material_label="basalt",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.MATCH
    
    # Test 12: MISMATCH for low dust when window_mean > threshold
    def test_mismatch_low_dust_above_threshold(self, checker):
        """Test MISMATCH for low dust material when PM exceeds threshold."""
        # Basalt has LOW dust tendency
        # Threshold = 30.0 * (1 + 0.50) = 45.0
        # Window mean 50.0 > 45.0 -> MISMATCH
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="basalt",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.MISMATCH
        assert "low" in result.reason.lower()
    
    # Test 13: UNKNOWN when material not in library
    def test_unknown_when_material_not_found(self, checker):
        """Test UNKNOWN status when material is not in the library."""
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="unknown_rock",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.UNKNOWN
        assert "not in prior library" in result.reason
    
    # Test 14: Handle baseline_mean = 0 (zero baseline edge case)
    def test_zero_baseline_medium_dust(self, checker):
        """Test behavior when baseline_mean is zero for medium dust."""
        # Zero baseline, window_mean > epsilon -> MATCH for medium dust
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=0.0,
            window_mean=5.0,  # > epsilon (1.0)
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.status == ConsistencyStatus.MATCH
        assert "zero baseline" in result.reason.lower()
    
    # Test 15: Handle very small baseline_mean
    def test_small_baseline_low_dust(self, checker):
        """Test behavior with very small baseline for low dust material."""
        # Small baseline (< epsilon), low dust material
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=0.5,  # < epsilon (1.0)
            window_mean=1.5,  # <= epsilon * 2
            material_label="basalt",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        # For low dust with zero baseline, should match if window <= 2*epsilon
        assert result.status == ConsistencyStatus.MATCH
    
    # Additional tests
    def test_confidence_exactly_at_threshold(self, checker):
        """Test behavior when confidence is exactly at threshold."""
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=0.60,  # Exactly at threshold
        )
        
        result = checker.check(input_data)
        
        # Exactly at threshold should pass (using < not <=)
        assert result.status == ConsistencyStatus.MATCH
    
    def test_window_mean_exactly_at_threshold(self, checker):
        """Test behavior when window_mean is exactly at threshold."""
        # Granite has MEDIUM dust tendency
        # Threshold = 30.0 * (1 + 0.15) = 34.5
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=34.5,  # Exactly at threshold
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        # At threshold should be MISMATCH (<=)
        assert result.status == ConsistencyStatus.MISMATCH
    
    def test_result_contains_context(self, checker):
        """Test that result contains expected context fields."""
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        
        assert result.material_label == "granite"
        assert result.confidence == 0.85
        assert result.dust_tendency == "medium"
        assert result.window_mean == 50.0
        assert result.baseline_mean == 30.0
        assert result.evidence_level == "A"
    
    def test_to_dict_conversion(self, checker):
        """Test that to_dict produces correct output."""
        input_data = ConsistencyInput(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=0.85,
        )
        
        result = checker.check(input_data)
        result_dict = result.to_dict()
        
        assert "status" in result_dict
        assert "reason" in result_dict
        assert "suggested_action" in result_dict
        assert result_dict["status"] in ["MATCH", "MISMATCH", "UNKNOWN"]


class TestSimpleCheckMethod:
    """Tests for the simplified check_simple method."""
    
    def test_check_simple_method(self, checker):
        """Test the check_simple convenience method."""
        result = checker.check_simple(
            pm_validity="ACCEPT",
            baseline_mean=30.0,
            window_mean=50.0,
            material_label="granite",
            confidence=0.85,
        )
        
        assert result.status == ConsistencyStatus.MATCH


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

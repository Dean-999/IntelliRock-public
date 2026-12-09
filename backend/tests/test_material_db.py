"""
Tests for the Material Prior Database (SQLite).

Tests cover:
- Database creation and schema
- Material queries
- Prior queries with evidence levels
- Reference queries
- Statistics
"""
import pytest
import sqlite3
import tempfile
import time
from pathlib import Path
import sys
import json

# Add backend to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))


class TestDatabaseInit:
    """Tests for database initialization."""
    
    def test_init_script_exists(self):
        """Verify init script exists."""
        script_path = backend_dir / "scripts" / "init_material_db.py"
        assert script_path.exists(), "init_material_db.py should exist"
    
    def test_seed_files_exist(self):
        """Verify seed files exist."""
        storage_dir = backend_dir / "app" / "storage" / "materials"
        
        assert (storage_dir / "material_priors_seed.json").exists()
        assert (storage_dir / "references_seed.json").exists()
        assert (storage_dir / "seed_manifest.json").exists()
    
    def test_seed_material_count(self):
        """Verify at least 10 materials in seed."""
        storage_dir = backend_dir / "app" / "storage" / "materials"
        
        with open(storage_dir / "material_priors_seed.json") as f:
            data = json.load(f)
        
        assert len(data.get("materials", [])) >= 10, "Should have at least 10 materials"
    
    def test_seed_references_count(self):
        """Verify at least 15 references in seed."""
        storage_dir = backend_dir / "app" / "storage" / "materials"
        
        with open(storage_dir / "references_seed.json") as f:
            data = json.load(f)
        
        assert len(data.get("references", [])) >= 15, "Should have at least 15 references"
    
    def test_seed_has_evidence_level_a(self):
        """Verify at least one 'A' evidence level prior."""
        storage_dir = backend_dir / "app" / "storage" / "materials"
        
        with open(storage_dir / "material_priors_seed.json") as f:
            data = json.load(f)
        
        a_priors = [p for p in data.get("priors", []) if p.get("evidence_level") == "A"]
        assert len(a_priors) >= 1, "Should have at least one 'A' evidence level prior"
    
    def test_seed_has_at_least_4_materials_with_a_level(self):
        """Verify at least 4 different materials have A-level priors."""
        storage_dir = backend_dir / "app" / "storage" / "materials"
        
        with open(storage_dir / "material_priors_seed.json") as f:
            data = json.load(f)
        
        a_priors = [p for p in data.get("priors", []) if p.get("evidence_level") == "A"]
        materials_with_a = set(p.get("material_id") for p in a_priors)
        
        assert len(materials_with_a) >= 4, (
            f"Should have at least 4 materials with A-level priors, "
            f"found {len(materials_with_a)}: {materials_with_a}"
        )
    
    def test_seed_priors_have_refs(self):
        """Verify priors reference valid reference IDs."""
        storage_dir = backend_dir / "app" / "storage" / "materials"
        
        with open(storage_dir / "material_priors_seed.json") as f:
            priors_data = json.load(f)
        
        with open(storage_dir / "references_seed.json") as f:
            refs_data = json.load(f)
        
        ref_ids = {r["id"] for r in refs_data.get("references", [])}
        
        for prior in priors_data.get("priors", []):
            for ref_id in prior.get("ref_ids", []):
                assert ref_id in ref_ids, f"Prior references unknown ref: {ref_id}"
    
    def test_seed_all_priors_have_at_least_2_refs(self):
        """Verify every prior has at least 2 references."""
        storage_dir = backend_dir / "app" / "storage" / "materials"
        
        with open(storage_dir / "material_priors_seed.json") as f:
            data = json.load(f)
        
        for prior in data.get("priors", []):
            ref_count = len(prior.get("ref_ids", []))
            assert ref_count >= 2, (
                f"Prior '{prior.get('id')}' has only {ref_count} refs, "
                f"should have at least 2"
            )
    
    def test_seed_references_have_required_fields(self):
        """Verify all references have required fields."""
        storage_dir = backend_dir / "app" / "storage" / "materials"
        
        with open(storage_dir / "references_seed.json") as f:
            data = json.load(f)
        
        required_fields = ["id", "title", "source", "one_line_summary"]
        
        for ref in data.get("references", []):
            for field in required_fields:
                assert field in ref, f"Reference '{ref.get('id', 'unknown')}' missing field: {field}"
                assert ref[field] is not None, f"Reference '{ref['id']}' has null {field}"
            # year can be "unknown" but must exist
            assert "year" in ref, f"Reference '{ref['id']}' missing year field"


class TestDatabaseSchema:
    """Tests for database schema."""
    
    @pytest.fixture
    def temp_db(self):
        """Create a temporary database for testing."""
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
                material_id TEXT NOT NULL REFERENCES materials(id),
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
                prior_id TEXT NOT NULL REFERENCES priors(id),
                ref_id TEXT NOT NULL REFERENCES refs(id),
                PRIMARY KEY(prior_id, ref_id)
            );
            CREATE TABLE metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
        """)
        conn.commit()
        conn.close()
        
        yield db_path
        
        # Cleanup
        Path(db_path).unlink(missing_ok=True)
    
    def test_materials_table_exists(self, temp_db):
        """Verify materials table exists with correct columns."""
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute("PRAGMA table_info(materials)")
        columns = {row[1] for row in cursor}
        conn.close()
        
        expected = {"id", "display_name", "family", "notes"}
        assert columns == expected
    
    def test_priors_table_exists(self, temp_db):
        """Verify priors table exists with correct columns."""
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute("PRAGMA table_info(priors)")
        columns = {row[1] for row in cursor}
        conn.close()
        
        expected = {
            "id", "material_id", "process", "dust_tendency",
            "expected_pattern", "statement", "evidence_level", "updated_at"
        }
        assert columns == expected
    
    def test_refs_table_exists(self, temp_db):
        """Verify refs table exists with correct columns."""
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute("PRAGMA table_info(refs)")
        columns = {row[1] for row in cursor}
        conn.close()
        
        expected = {"id", "title", "source", "year", "doi", "url", "one_line_summary"}
        assert columns == expected
    
    def test_prior_refs_table_exists(self, temp_db):
        """Verify prior_refs junction table exists."""
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute("PRAGMA table_info(prior_refs)")
        columns = {row[1] for row in cursor}
        conn.close()
        
        expected = {"prior_id", "ref_id"}
        assert columns == expected


class TestDatabaseQueries:
    """Tests for database query operations."""
    
    @pytest.fixture
    def populated_db(self):
        """Create a populated temporary database."""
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
            
            INSERT INTO materials VALUES ('granite', 'Granite', 'silicate', 'Test notes');
            INSERT INTO materials VALUES ('basalt', 'Basalt', 'silicate', NULL);
            
            INSERT INTO priors VALUES (
                'granite_abrasion', 'granite', 'abrasion', 'medium',
                'sustained elevation', 'Test statement', 'A', 1234567890.0
            );
            INSERT INTO priors VALUES (
                'granite_grinding', 'granite', 'grinding', 'high',
                'rapid elevation', 'Test statement 2', 'B', 1234567890.0
            );
            INSERT INTO priors VALUES (
                'basalt_abrasion', 'basalt', 'abrasion', 'low',
                'modest elevation', 'Basalt statement', 'B', 1234567890.0
            );
            
            INSERT INTO refs VALUES (
                'REF1', 'Test Reference', 'Test Source', '2020', NULL, NULL, 'Summary'
            );
            INSERT INTO refs VALUES (
                'REF2', 'Another Reference', 'Another Source', '2021', '10.1234/test', NULL, 'Summary 2'
            );
            
            INSERT INTO prior_refs VALUES ('granite_abrasion', 'REF1');
            INSERT INTO prior_refs VALUES ('granite_abrasion', 'REF2');
            INSERT INTO prior_refs VALUES ('granite_grinding', 'REF1');
            
            INSERT INTO metadata VALUES ('seed_version', '1');
            INSERT INTO metadata VALUES ('build_timestamp', '1234567890.0');
        """)
        conn.commit()
        conn.close()
        
        yield db_path
        
        Path(db_path).unlink(missing_ok=True)
    
    def test_get_material(self, populated_db):
        """Test retrieving a material by ID."""
        from app.services.material.db import MaterialDatabase
        
        db = MaterialDatabase(populated_db)
        material = db.get_material("granite")
        
        assert material is not None
        assert material.id == "granite"
        assert material.display_name == "Granite"
        assert material.family == "silicate"
        
        db.close()
    
    def test_get_material_not_found(self, populated_db):
        """Test retrieving non-existent material."""
        from app.services.material.db import MaterialDatabase
        
        db = MaterialDatabase(populated_db)
        material = db.get_material("nonexistent")
        
        assert material is None
        db.close()
    
    def test_list_materials(self, populated_db):
        """Test listing all materials."""
        from app.services.material.db import MaterialDatabase
        
        db = MaterialDatabase(populated_db)
        materials = db.list_materials()
        
        assert len(materials) == 2
        ids = {m.id for m in materials}
        assert ids == {"granite", "basalt"}
        
        db.close()
    
    def test_get_priors_for_material(self, populated_db):
        """Test getting priors for a material."""
        from app.services.material.db import MaterialDatabase
        
        db = MaterialDatabase(populated_db)
        priors = db.get_priors_for_material("granite")
        
        assert len(priors) == 2
        processes = {p.process for p in priors}
        assert processes == {"abrasion", "grinding"}
        
        db.close()
    
    def test_get_priors_with_refs(self, populated_db):
        """Test that priors include reference IDs."""
        from app.services.material.db import MaterialDatabase
        
        db = MaterialDatabase(populated_db)
        priors = db.get_priors_for_material("granite", "abrasion")
        
        assert len(priors) == 1
        prior = priors[0]
        assert len(prior.ref_ids) == 2
        assert set(prior.ref_ids) == {"REF1", "REF2"}
        
        db.close()
    
    def test_get_best_prior(self, populated_db):
        """Test getting best (highest evidence) prior."""
        from app.services.material.db import MaterialDatabase
        
        db = MaterialDatabase(populated_db)
        prior = db.get_best_prior_for_material("granite", "abrasion")
        
        assert prior is not None
        assert prior.evidence_level == "A"
        
        db.close()
    
    def test_get_stats(self, populated_db):
        """Test getting database statistics."""
        from app.services.material.db import MaterialDatabase
        
        db = MaterialDatabase(populated_db)
        stats = db.get_stats()
        
        assert stats["materials_count"] == 2
        assert stats["priors_count"] == 3
        assert stats["references_count"] == 2
        assert stats["evidence_levels"]["A"] == 1
        assert stats["evidence_levels"]["B"] == 2
        assert stats["seed_version"] == 1
        
        db.close()
    
    def test_material_exists(self, populated_db):
        """Test checking material existence."""
        from app.services.material.db import MaterialDatabase
        
        db = MaterialDatabase(populated_db)
        
        assert db.material_exists("granite") is True
        assert db.material_exists("nonexistent") is False
        
        db.close()


class TestPriorLibrary:
    """Tests for the PriorLibrary high-level interface."""
    
    @pytest.fixture
    def library_with_db(self, populated_db):
        """Create PriorLibrary with test database."""
        from app.services.material.db import MaterialDatabase
        from app.services.material.prior_library import PriorLibrary
        
        db = MaterialDatabase(populated_db)
        library = PriorLibrary(database=db)
        
        yield library
        
        db.close()
    
    @pytest.fixture
    def populated_db(self):
        """Create a populated temporary database."""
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
            
            INSERT INTO materials VALUES ('granite', 'Granite', 'silicate', 'Test notes');
            INSERT INTO priors VALUES (
                'granite_abrasion', 'granite', 'abrasion', 'medium',
                'sustained elevation', 'Test statement', 'A', 1234567890.0
            );
            INSERT INTO refs VALUES (
                'REF1', 'Test Reference', 'Test Source', '2020', NULL, NULL, 'Summary'
            );
            INSERT INTO prior_refs VALUES ('granite_abrasion', 'REF1');
            INSERT INTO metadata VALUES ('seed_version', '1');
        """)
        conn.commit()
        conn.close()
        
        yield db_path
        
        Path(db_path).unlink(missing_ok=True)
    
    def test_get_material_prior(self, library_with_db):
        """Test getting material prior."""
        prior = library_with_db.get_material("granite")
        
        assert prior is not None
        assert prior.label == "granite"
        assert prior.family == "silicate"
        assert prior.dust_tendency.value == "medium"
    
    def test_get_dust_tendency(self, library_with_db):
        """Test getting dust tendency."""
        from app.domain.enums import DustTendency
        
        tendency = library_with_db.get_dust_tendency("granite")
        
        assert tendency == DustTendency.MEDIUM
    
    def test_has_material(self, library_with_db):
        """Test checking material existence."""
        assert library_with_db.has_material("granite") is True
        assert library_with_db.has_material("nonexistent") is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

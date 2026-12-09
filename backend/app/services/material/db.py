"""
SQLite database connection and query helpers for Material Prior Library.
"""
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Any
import threading

from app.settings import settings
from app.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class MaterialRow:
    """Material database row."""
    id: str
    display_name: str
    family: str
    notes: Optional[str]
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "display_name": self.display_name,
            "family": self.family,
            "notes": self.notes,
        }


@dataclass
class PriorRow:
    """Prior database row."""
    id: str
    material_id: str
    process: str
    dust_tendency: str
    expected_pattern: str
    statement: str
    evidence_level: str
    updated_at: float
    ref_ids: List[str] = None
    
    def __post_init__(self):
        if self.ref_ids is None:
            self.ref_ids = []
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "material_id": self.material_id,
            "process": self.process,
            "dust_tendency": self.dust_tendency,
            "expected_pattern": self.expected_pattern,
            "statement": self.statement,
            "evidence_level": self.evidence_level,
            "updated_at": self.updated_at,
            "ref_ids": self.ref_ids,
        }


@dataclass
class ReferenceRow:
    """Reference database row."""
    id: str
    title: str
    source: str
    year: Optional[str]
    doi: Optional[str]
    url: Optional[str]
    one_line_summary: Optional[str]
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "source": self.source,
            "year": self.year,
            "doi": self.doi,
            "url": self.url,
            "one_line_summary": self.one_line_summary,
        }


class MaterialDatabase:
    """
    Thread-safe SQLite database interface for material priors.
    
    Uses a connection pool with thread-local storage.
    """
    
    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize the database connection.
        
        Args:
            db_path: Path to SQLite database. Uses settings if not provided.
        """
        self._db_path = db_path or self._resolve_db_path()
        self._local = threading.local()
        self._ensure_db_exists()
    
    def _resolve_db_path(self) -> str:
        """Resolve database path from settings."""
        path = settings.MATERIAL_DB_PATH
        # Handle relative paths
        if not Path(path).is_absolute():
            backend_root = Path(__file__).parent.parent.parent.parent
            path = str(backend_root / path)
        return path
    
    def _ensure_db_exists(self) -> None:
        """Ensure database exists, initialize if not."""
        db_path = Path(self._db_path)
        
        if not db_path.exists():
            logger.warning(f"Material database not found at {db_path}")
            logger.info("Run 'python scripts/init_material_db.py' to initialize")
            # Create empty database with schema
            self._initialize_empty_db()
    
    def _initialize_empty_db(self) -> None:
        """Create empty database with schema."""
        db_path = Path(self._db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(str(db_path))
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS materials (
                    id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    family TEXT NOT NULL,
                    notes TEXT
                );
                CREATE TABLE IF NOT EXISTS priors (
                    id TEXT PRIMARY KEY,
                    material_id TEXT NOT NULL REFERENCES materials(id),
                    process TEXT NOT NULL,
                    dust_tendency TEXT NOT NULL,
                    expected_pattern TEXT NOT NULL,
                    statement TEXT NOT NULL,
                    evidence_level TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS refs (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    source TEXT NOT NULL,
                    year TEXT,
                    doi TEXT,
                    url TEXT,
                    one_line_summary TEXT
                );
                CREATE TABLE IF NOT EXISTS prior_refs (
                    prior_id TEXT NOT NULL REFERENCES priors(id),
                    ref_id TEXT NOT NULL REFERENCES refs(id),
                    PRIMARY KEY(prior_id, ref_id)
                );
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
            """)
            conn.commit()
            logger.info(f"Created empty material database at {db_path}")
        finally:
            conn.close()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get thread-local database connection."""
        if not hasattr(self._local, "conn") or self._local.conn is None:
            self._local.conn = sqlite3.connect(
                self._db_path,
                check_same_thread=False,
            )
            self._local.conn.row_factory = sqlite3.Row
        return self._local.conn
    
    def close(self) -> None:
        """Close the thread-local connection."""
        if hasattr(self._local, "conn") and self._local.conn:
            self._local.conn.close()
            self._local.conn = None
    
    # ============ Query Methods ============
    
    def get_material(self, material_id: str) -> Optional[MaterialRow]:
        """Get a material by ID."""
        conn = self._get_connection()
        cursor = conn.execute(
            "SELECT id, display_name, family, notes FROM materials WHERE id = ?",
            (material_id,)
        )
        row = cursor.fetchone()
        if row:
            return MaterialRow(
                id=row["id"],
                display_name=row["display_name"],
                family=row["family"],
                notes=row["notes"],
            )
        return None
    
    def list_materials(self) -> List[MaterialRow]:
        """List all materials."""
        conn = self._get_connection()
        cursor = conn.execute(
            "SELECT id, display_name, family, notes FROM materials ORDER BY id"
        )
        return [
            MaterialRow(
                id=row["id"],
                display_name=row["display_name"],
                family=row["family"],
                notes=row["notes"],
            )
            for row in cursor
        ]
    
    def get_priors_for_material(
        self, 
        material_id: str,
        process: Optional[str] = None
    ) -> List[PriorRow]:
        """Get priors for a material, optionally filtered by process."""
        conn = self._get_connection()
        
        if process:
            cursor = conn.execute(
                """
                SELECT id, material_id, process, dust_tendency, expected_pattern,
                       statement, evidence_level, updated_at
                FROM priors 
                WHERE material_id = ? AND process = ?
                ORDER BY evidence_level, process
                """,
                (material_id, process)
            )
        else:
            cursor = conn.execute(
                """
                SELECT id, material_id, process, dust_tendency, expected_pattern,
                       statement, evidence_level, updated_at
                FROM priors 
                WHERE material_id = ?
                ORDER BY evidence_level, process
                """,
                (material_id,)
            )
        
        priors = []
        for row in cursor:
            prior = PriorRow(
                id=row["id"],
                material_id=row["material_id"],
                process=row["process"],
                dust_tendency=row["dust_tendency"],
                expected_pattern=row["expected_pattern"],
                statement=row["statement"],
                evidence_level=row["evidence_level"],
                updated_at=row["updated_at"],
            )
            # Fetch reference IDs
            ref_cursor = conn.execute(
                "SELECT ref_id FROM prior_refs WHERE prior_id = ?",
                (prior.id,)
            )
            prior.ref_ids = [r["ref_id"] for r in ref_cursor]
            priors.append(prior)
        
        return priors
    
    def get_prior(self, prior_id: str) -> Optional[PriorRow]:
        """Get a specific prior by ID."""
        conn = self._get_connection()
        cursor = conn.execute(
            """
            SELECT id, material_id, process, dust_tendency, expected_pattern,
                   statement, evidence_level, updated_at
            FROM priors WHERE id = ?
            """,
            (prior_id,)
        )
        row = cursor.fetchone()
        if row:
            prior = PriorRow(
                id=row["id"],
                material_id=row["material_id"],
                process=row["process"],
                dust_tendency=row["dust_tendency"],
                expected_pattern=row["expected_pattern"],
                statement=row["statement"],
                evidence_level=row["evidence_level"],
                updated_at=row["updated_at"],
            )
            # Fetch reference IDs
            ref_cursor = conn.execute(
                "SELECT ref_id FROM prior_refs WHERE prior_id = ?",
                (prior.id,)
            )
            prior.ref_ids = [r["ref_id"] for r in ref_cursor]
            return prior
        return None
    
    def get_best_prior_for_material(
        self, 
        material_id: str,
        process: str = "abrasion"
    ) -> Optional[PriorRow]:
        """
        Get the best (highest evidence) prior for a material and process.
        
        Falls back to 'general' process if specific process not found.
        """
        # Try specific process first
        priors = self.get_priors_for_material(material_id, process)
        if priors:
            # Sort by evidence level (A > B > C)
            priors.sort(key=lambda p: p.evidence_level)
            return priors[0]
        
        # Fall back to general
        priors = self.get_priors_for_material(material_id, "general")
        if priors:
            priors.sort(key=lambda p: p.evidence_level)
            return priors[0]
        
        # Fall back to any prior
        priors = self.get_priors_for_material(material_id)
        if priors:
            priors.sort(key=lambda p: p.evidence_level)
            return priors[0]
        
        return None
    
    def get_reference(self, ref_id: str) -> Optional[ReferenceRow]:
        """Get a reference by ID."""
        conn = self._get_connection()
        cursor = conn.execute(
            "SELECT id, title, source, year, doi, url, one_line_summary FROM refs WHERE id = ?",
            (ref_id,)
        )
        row = cursor.fetchone()
        if row:
            return ReferenceRow(
                id=row["id"],
                title=row["title"],
                source=row["source"],
                year=row["year"],
                doi=row["doi"],
                url=row["url"],
                one_line_summary=row["one_line_summary"],
            )
        return None
    
    def list_references(self) -> List[ReferenceRow]:
        """List all references."""
        conn = self._get_connection()
        cursor = conn.execute(
            "SELECT id, title, source, year, doi, url, one_line_summary FROM refs ORDER BY id"
        )
        return [
            ReferenceRow(
                id=row["id"],
                title=row["title"],
                source=row["source"],
                year=row["year"],
                doi=row["doi"],
                url=row["url"],
                one_line_summary=row["one_line_summary"],
            )
            for row in cursor
        ]
    
    def get_references_for_prior(self, prior_id: str) -> List[ReferenceRow]:
        """Get all references for a prior."""
        conn = self._get_connection()
        cursor = conn.execute(
            """
            SELECT r.id, r.title, r.source, r.year, r.doi, r.url, r.one_line_summary
            FROM refs r
            JOIN prior_refs pr ON r.id = pr.ref_id
            WHERE pr.prior_id = ?
            ORDER BY r.id
            """,
            (prior_id,)
        )
        return [
            ReferenceRow(
                id=row["id"],
                title=row["title"],
                source=row["source"],
                year=row["year"],
                doi=row["doi"],
                url=row["url"],
                one_line_summary=row["one_line_summary"],
            )
            for row in cursor
        ]
    
    def material_exists(self, material_id: str) -> bool:
        """Check if a material exists."""
        conn = self._get_connection()
        cursor = conn.execute(
            "SELECT 1 FROM materials WHERE id = ?",
            (material_id,)
        )
        return cursor.fetchone() is not None
    
    # ============ Statistics Methods ============
    
    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics."""
        conn = self._get_connection()
        
        stats = {
            "materials_count": 0,
            "priors_count": 0,
            "references_count": 0,
            "evidence_levels": {},
            "dust_tendencies": {},
            "seed_version": 0,
            "build_timestamp": None,
        }
        
        # Counts
        stats["materials_count"] = conn.execute(
            "SELECT COUNT(*) FROM materials"
        ).fetchone()[0]
        
        stats["priors_count"] = conn.execute(
            "SELECT COUNT(*) FROM priors"
        ).fetchone()[0]
        
        stats["references_count"] = conn.execute(
            "SELECT COUNT(*) FROM refs"
        ).fetchone()[0]
        
        # Evidence level distribution
        cursor = conn.execute(
            "SELECT evidence_level, COUNT(*) as cnt FROM priors GROUP BY evidence_level"
        )
        for row in cursor:
            stats["evidence_levels"][row["evidence_level"]] = row["cnt"]
        
        # Dust tendency distribution
        cursor = conn.execute(
            "SELECT dust_tendency, COUNT(*) as cnt FROM priors GROUP BY dust_tendency"
        )
        for row in cursor:
            stats["dust_tendencies"][row["dust_tendency"]] = row["cnt"]
        
        # Metadata
        try:
            cursor = conn.execute(
                "SELECT key, value FROM metadata WHERE key IN ('seed_version', 'build_timestamp')"
            )
            for row in cursor:
                if row["key"] == "seed_version":
                    stats["seed_version"] = int(row["value"])
                elif row["key"] == "build_timestamp":
                    stats["build_timestamp"] = float(row["value"])
        except sqlite3.OperationalError:
            pass
        
        return stats


# Global database instance
_database: Optional[MaterialDatabase] = None


def get_material_database() -> MaterialDatabase:
    """Get the global material database instance."""
    global _database
    if _database is None:
        _database = MaterialDatabase()
    return _database


def reset_material_database() -> None:
    """Reset the global material database (for testing)."""
    global _database
    if _database:
        _database.close()
    _database = None

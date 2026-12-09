#!/usr/bin/env python3
"""
Initialize the Material PM Prior Database from seed files.

This script builds/updates the SQLite database from JSON seed files.
It checks seed version and rebuilds if version has changed.

Usage:
    python scripts/init_material_db.py
    python scripts/init_material_db.py --force  # Force rebuild
"""
import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


# Database schema
SCHEMA_SQL = """
-- Materials table
CREATE TABLE IF NOT EXISTS materials (
    id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    family TEXT NOT NULL,
    notes TEXT
);

-- Priors table with evidence grading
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

-- References table
CREATE TABLE IF NOT EXISTS refs (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source TEXT NOT NULL,
    year TEXT,
    doi TEXT,
    url TEXT,
    one_line_summary TEXT
);

-- Prior-Reference junction table
CREATE TABLE IF NOT EXISTS prior_refs (
    prior_id TEXT NOT NULL REFERENCES priors(id),
    ref_id TEXT NOT NULL REFERENCES refs(id),
    PRIMARY KEY(prior_id, ref_id)
);

-- Metadata table for versioning
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_priors_material ON priors(material_id);
CREATE INDEX IF NOT EXISTS idx_priors_evidence ON priors(evidence_level);
CREATE INDEX IF NOT EXISTS idx_prior_refs_prior ON prior_refs(prior_id);
CREATE INDEX IF NOT EXISTS idx_prior_refs_ref ON prior_refs(ref_id);
"""


def get_storage_path() -> Path:
    """Get the materials storage directory path."""
    return project_root / "app" / "storage" / "materials"


def get_db_path() -> Path:
    """Get the database file path."""
    db_path = os.environ.get("MATERIAL_DB_PATH")
    if db_path:
        return Path(db_path)
    return get_storage_path() / "materials.db"


def load_seed_file(filename: str) -> dict:
    """Load a JSON seed file."""
    path = get_storage_path() / filename
    if not path.exists():
        raise FileNotFoundError(f"Seed file not found: {path}")
    
    with open(path, "r") as f:
        return json.load(f)


def get_current_db_version(conn: sqlite3.Connection) -> int:
    """Get the current database seed version."""
    try:
        cursor = conn.execute(
            "SELECT value FROM metadata WHERE key = 'seed_version'"
        )
        row = cursor.fetchone()
        return int(row[0]) if row else 0
    except sqlite3.OperationalError:
        return 0


def set_db_version(conn: sqlite3.Connection, version: int) -> None:
    """Set the database seed version."""
    conn.execute(
        "INSERT OR REPLACE INTO metadata (key, value) VALUES ('seed_version', ?)",
        (str(version),)
    )
    conn.execute(
        "INSERT OR REPLACE INTO metadata (key, value) VALUES ('build_timestamp', ?)",
        (str(time.time()),)
    )


def clear_tables(conn: sqlite3.Connection) -> None:
    """Clear all data tables (preserves schema)."""
    conn.execute("DELETE FROM prior_refs")
    conn.execute("DELETE FROM priors")
    conn.execute("DELETE FROM refs")
    conn.execute("DELETE FROM materials")


def insert_materials(conn: sqlite3.Connection, materials: list) -> None:
    """Insert materials into the database."""
    for mat in materials:
        conn.execute(
            """
            INSERT INTO materials (id, display_name, family, notes)
            VALUES (?, ?, ?, ?)
            """,
            (mat["id"], mat["display_name"], mat["family"], mat.get("notes"))
        )
    print(f"  Inserted {len(materials)} materials")


def insert_priors(conn: sqlite3.Connection, priors: list) -> None:
    """Insert priors and their reference links."""
    now = time.time()
    prior_refs_count = 0
    
    for prior in priors:
        conn.execute(
            """
            INSERT INTO priors 
            (id, material_id, process, dust_tendency, expected_pattern, statement, evidence_level, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prior["id"],
                prior["material_id"],
                prior["process"],
                prior["dust_tendency"],
                prior["expected_pattern"],
                prior["statement"],
                prior["evidence_level"],
                now
            )
        )
        
        # Insert reference links
        for ref_id in prior.get("ref_ids", []):
            conn.execute(
                "INSERT INTO prior_refs (prior_id, ref_id) VALUES (?, ?)",
                (prior["id"], ref_id)
            )
            prior_refs_count += 1
    
    print(f"  Inserted {len(priors)} priors with {prior_refs_count} reference links")


def insert_references(conn: sqlite3.Connection, references: list) -> None:
    """Insert references into the database."""
    for ref in references:
        conn.execute(
            """
            INSERT INTO refs (id, title, source, year, doi, url, one_line_summary)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ref["id"],
                ref["title"],
                ref["source"],
                ref.get("year"),
                ref.get("doi"),
                ref.get("url"),
                ref.get("one_line_summary")
            )
        )
    print(f"  Inserted {len(references)} references")


def build_database(db_path: Path, force: bool = False) -> bool:
    """
    Build the material database from seed files.
    
    Args:
        db_path: Path to the database file.
        force: Force rebuild even if version matches.
        
    Returns:
        True if database was built/rebuilt, False if no changes needed.
    """
    # Load seed files
    print("Loading seed files...")
    priors_data = load_seed_file("material_priors_seed.json")
    refs_data = load_seed_file("references_seed.json")
    
    seed_version = priors_data.get("version", 1)
    env_version = int(os.environ.get("MATERIAL_SEED_VERSION", "1"))
    
    # Use the higher version
    target_version = max(seed_version, env_version)
    
    print(f"  Seed version: {seed_version}")
    print(f"  Env version: {env_version}")
    print(f"  Target version: {target_version}")
    
    # Ensure directory exists
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Connect to database
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    
    try:
        # Check current version
        current_version = get_current_db_version(conn)
        print(f"  Current DB version: {current_version}")
        
        if not force and current_version >= target_version:
            print(f"Database is up to date (version {current_version})")
            return False
        
        print(f"Building database (version {current_version} -> {target_version})...")
        
        # Create schema
        print("  Creating schema...")
        conn.executescript(SCHEMA_SQL)
        
        # Clear existing data
        print("  Clearing existing data...")
        clear_tables(conn)
        
        # Insert data
        print("  Inserting data...")
        insert_references(conn, refs_data.get("references", []))
        insert_materials(conn, priors_data.get("materials", []))
        insert_priors(conn, priors_data.get("priors", []))
        
        # Set version
        set_db_version(conn, target_version)
        
        conn.commit()
        print(f"Database built successfully at {db_path}")
        
        # Print summary
        print_summary(conn)
        
        return True
        
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def print_summary(conn: sqlite3.Connection) -> None:
    """Print database summary."""
    print("\nDatabase Summary:")
    
    # Counts
    materials_count = conn.execute("SELECT COUNT(*) FROM materials").fetchone()[0]
    priors_count = conn.execute("SELECT COUNT(*) FROM priors").fetchone()[0]
    refs_count = conn.execute("SELECT COUNT(*) FROM refs").fetchone()[0]
    
    print(f"  Materials: {materials_count}")
    print(f"  Priors: {priors_count}")
    print(f"  References: {refs_count}")
    
    # Evidence level distribution
    print("\n  Evidence Level Distribution:")
    cursor = conn.execute(
        "SELECT evidence_level, COUNT(*) as cnt FROM priors GROUP BY evidence_level ORDER BY evidence_level"
    )
    for row in cursor:
        print(f"    Level {row['evidence_level']}: {row['cnt']} priors")
    
    # Dust tendency distribution
    print("\n  Dust Tendency Distribution:")
    cursor = conn.execute(
        "SELECT dust_tendency, COUNT(*) as cnt FROM priors GROUP BY dust_tendency"
    )
    for row in cursor:
        print(f"    {row['dust_tendency']}: {row['cnt']} priors")


def main():
    parser = argparse.ArgumentParser(
        description="Initialize the Material PM Prior Database"
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="Force rebuild even if version matches"
    )
    parser.add_argument(
        "--db-path",
        type=str,
        help="Override database path"
    )
    
    args = parser.parse_args()
    
    db_path = Path(args.db_path) if args.db_path else get_db_path()
    
    try:
        build_database(db_path, force=args.force)
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

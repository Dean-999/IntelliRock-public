"""
Path utilities for storage locations.
"""
from pathlib import Path
from typing import Optional

from app.settings import settings


def get_backend_root() -> Path:
    """Get the backend root directory."""
    return Path(__file__).parent.parent.parent


def get_runs_directory() -> Path:
    """Get the runs directory for experiment data."""
    return get_backend_root() / settings.RUNS_DIRECTORY


def get_run_directory(run_id: str) -> Path:
    """Get the directory for a specific run."""
    return get_runs_directory() / run_id


def ensure_directory(path: Path) -> Path:
    """
    Ensure a directory exists, creating it if necessary.
    
    Args:
        path: Directory path to ensure exists.
        
    Returns:
        The path that was created/verified.
    """
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_runs() -> list[str]:
    """List all run IDs in the runs directory."""
    runs_dir = get_runs_directory()
    if not runs_dir.exists():
        return []
    
    return [
        d.name for d in runs_dir.iterdir() 
        if d.is_dir() and not d.name.startswith(".")
    ]


def get_latest_run() -> Optional[str]:
    """Get the most recent run ID based on directory modification time."""
    runs_dir = get_runs_directory()
    if not runs_dir.exists():
        return None
    
    dirs = [d for d in runs_dir.iterdir() if d.is_dir()]
    if not dirs:
        return None
    
    latest = max(dirs, key=lambda d: d.stat().st_mtime)
    return latest.name

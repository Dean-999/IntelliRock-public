"""
JSONL (JSON Lines) file writer.
"""
from pathlib import Path
from typing import Any, Optional, TextIO
import json


class JsonlWriter:
    """
    Writer for JSON Lines format files.
    
    Each line in a JSONL file is a valid JSON object.
    This format is ideal for streaming/appending data.
    """
    
    def __init__(self, filepath: Path, mode: str = "a"):
        """
        Initialize the JSONL writer.
        
        Args:
            filepath: Path to the output file.
            mode: File open mode ('a' for append, 'w' for overwrite).
        """
        self._filepath = Path(filepath)
        self._mode = mode
        self._file: Optional[TextIO] = None
        self._line_count = 0
        self._open()
    
    def _open(self) -> None:
        """Open the file for writing."""
        self._filepath.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self._filepath, self._mode, encoding="utf-8")
    
    def write(self, data: dict) -> None:
        """
        Write a single record as a JSON line.
        
        Args:
            data: Dictionary to write as JSON.
        """
        if self._file is None:
            raise RuntimeError("Writer is closed")
        
        line = json.dumps(data, separators=(",", ":"), default=str)
        self._file.write(line + "\n")
        self._line_count += 1
        
        # Flush periodically to ensure data is written
        if self._line_count % 10 == 0:
            self._file.flush()
    
    def flush(self) -> None:
        """Flush the file buffer."""
        if self._file is not None:
            self._file.flush()
    
    def close(self) -> None:
        """Close the file."""
        if self._file is not None:
            self._file.flush()
            self._file.close()
            self._file = None
    
    @property
    def filepath(self) -> Path:
        """Get the file path."""
        return self._filepath
    
    @property
    def line_count(self) -> int:
        """Get the number of lines written."""
        return self._line_count
    
    def __enter__(self) -> "JsonlWriter":
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


def read_jsonl(filepath: Path) -> list[dict]:
    """
    Read all records from a JSONL file.
    
    Args:
        filepath: Path to the JSONL file.
        
    Returns:
        List of dictionaries, one per line.
    """
    records = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def count_lines(filepath: Path) -> int:
    """Count the number of lines in a JSONL file."""
    count = 0
    with open(filepath, "r", encoding="utf-8") as f:
        for _ in f:
            count += 1
    return count

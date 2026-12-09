"""
CSV file writer.
"""
from pathlib import Path
from typing import Optional, TextIO, List, Dict, Any
import csv


class CsvWriter:
    """
    Writer for CSV format files.
    
    Automatically handles header writing and consistent column ordering.
    """
    
    def __init__(
        self, 
        filepath: Path, 
        columns: Optional[List[str]] = None,
        mode: str = "a"
    ):
        """
        Initialize the CSV writer.
        
        Args:
            filepath: Path to the output file.
            columns: List of column names. If None, inferred from first record.
            mode: File open mode ('a' for append, 'w' for overwrite).
        """
        self._filepath = Path(filepath)
        self._columns = columns
        self._mode = mode
        self._file: Optional[TextIO] = None
        self._writer: Optional[csv.DictWriter] = None
        self._row_count = 0
        self._header_written = False
    
    def _ensure_open(self, columns: List[str]) -> None:
        """Ensure file is open and header is written."""
        if self._file is None:
            self._filepath.parent.mkdir(parents=True, exist_ok=True)
            
            # Check if file exists and has content
            file_exists = self._filepath.exists() and self._filepath.stat().st_size > 0
            
            self._file = open(self._filepath, self._mode, newline="", encoding="utf-8")
            self._writer = csv.DictWriter(self._file, fieldnames=columns)
            
            # Write header if file is new or we're overwriting
            if not file_exists or self._mode == "w":
                self._writer.writeheader()
                self._header_written = True
    
    def write(self, data: Dict[str, Any]) -> None:
        """
        Write a single row.
        
        Args:
            data: Dictionary with column names as keys.
        """
        if self._columns is None:
            self._columns = list(data.keys())
        
        self._ensure_open(self._columns)
        
        if self._writer is None:
            raise RuntimeError("Writer not initialized")
        
        self._writer.writerow(data)
        self._row_count += 1
        
        # Flush periodically
        if self._row_count % 10 == 0 and self._file:
            self._file.flush()
    
    def write_all(self, rows: List[Dict[str, Any]]) -> None:
        """
        Write multiple rows.
        
        Args:
            rows: List of dictionaries to write.
        """
        for row in rows:
            self.write(row)
    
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
            self._writer = None
    
    @property
    def filepath(self) -> Path:
        """Get the file path."""
        return self._filepath
    
    @property
    def row_count(self) -> int:
        """Get the number of rows written."""
        return self._row_count
    
    def __enter__(self) -> "CsvWriter":
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


def read_csv(filepath: Path) -> List[Dict[str, str]]:
    """
    Read all rows from a CSV file.
    
    Args:
        filepath: Path to the CSV file.
        
    Returns:
        List of dictionaries, one per row.
    """
    with open(filepath, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)

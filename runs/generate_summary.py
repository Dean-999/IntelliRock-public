#!/usr/bin/env python3
"""
Task 2: Generate run_summary.csv from existing runs.

This script:
- Iterates through all run directories in runs/
- Loads raw.csv and meta.json for each run
- Computes baseline and scientific window statistics (PM2.5 only)
- Writes run_summary.csv

Key assumptions documented:
- BASELINE phase is identified by the 'phase' column value 'BASELINE'
- SCIENTIFIC phase is identified by the 'phase' column value 'SCIENTIFIC'
- pm2_5 column contains PM2.5 values
- NaN values are excluded from statistics
- Final result and failure_reason come from meta.json (not recomputed)

Author: Dean Shen
Date: 2026-01-18
"""

import os
import json
import csv
from pathlib import Path
import math

# Configuration
RUNS_DIR = Path(__file__).parent
PM25_COLUMN = "pm2_5"
PHASE_COLUMN = "phase"
TIME_COLUMN = "t_rel_s"

BASELINE_PHASE = "BASELINE"
SCIENTIFIC_PHASE = "SCIENTIFIC"


def load_csv(csv_path: Path) -> list[dict]:
    """Load CSV file and return list of row dictionaries."""
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def load_meta(meta_path: Path) -> dict:
    """Load meta.json and return dictionary."""
    with open(meta_path, "r", encoding="utf-8") as f:
        return json.load(f)


def safe_float(value: str) -> float | None:
    """Convert string to float, returning None for NaN or invalid values."""
    if value is None:
        return None
    value = value.strip()
    if value.upper() in ("NAN", "", "NULL", "NONE"):
        return None
    try:
        result = float(value)
        if math.isnan(result):
            return None
        return result
    except (ValueError, TypeError):
        return None


def compute_stats(values: list[float]) -> dict:
    """
    Compute mean, std, and CV for a list of float values.
    Returns dict with keys: mean, std, cv, count
    """
    if not values:
        return {"mean": None, "std": None, "cv": None, "count": 0}
    
    n = len(values)
    mean = sum(values) / n
    
    if n < 2:
        std = 0.0
    else:
        variance = sum((x - mean) ** 2 for x in values) / (n - 1)
        std = math.sqrt(variance)
    
    # Coefficient of variation (avoid division by zero)
    cv = (std / mean) if mean != 0 else None
    
    return {
        "mean": round(mean, 3),
        "std": round(std, 3),
        "cv": round(cv, 4) if cv is not None else None,
        "count": n
    }


def compute_duration(rows: list[dict], time_col: str) -> float | None:
    """Compute duration in seconds from first to last row."""
    if not rows:
        return None
    
    times = []
    for row in rows:
        t = safe_float(row.get(time_col))
        if t is not None:
            times.append(t)
    
    if len(times) < 2:
        return 0.0
    
    return round(max(times) - min(times), 2)


def extract_phase_data(rows: list[dict], phase: str) -> list[dict]:
    """Extract rows belonging to a specific phase."""
    return [r for r in rows if r.get(PHASE_COLUMN) == phase]


def process_run(run_dir: Path) -> dict | None:
    """
    Process a single run directory.
    Returns a dictionary with summary statistics, or None if invalid.
    """
    run_id = run_dir.name
    csv_path = run_dir / "raw.csv"
    meta_path = run_dir / "meta.json"
    
    # Validate required files exist
    if not csv_path.exists() or not meta_path.exists():
        print(f"  [SKIP] {run_id}: missing raw.csv or meta.json")
        return None
    
    # Load data
    try:
        rows = load_csv(csv_path)
        meta = load_meta(meta_path)
    except Exception as e:
        print(f"  [ERROR] {run_id}: {e}")
        return None
    
    # Extract metadata fields
    material = meta.get("material", "TODO")
    environment = meta.get("environment", "TODO")
    outcome = meta.get("outcome", {})
    final_result = outcome.get("result", "TODO")
    baseline_valid = outcome.get("baseline_valid", "TODO")
    window_detected = outcome.get("scientific_window_detected", False)
    failure_reason = outcome.get("failure_reason", None)
    
    # Extract baseline phase data
    baseline_rows = extract_phase_data(rows, BASELINE_PHASE)
    baseline_pm25_values = [
        v for v in (safe_float(r.get(PM25_COLUMN)) for r in baseline_rows)
        if v is not None
    ]
    
    baseline_duration = compute_duration(baseline_rows, TIME_COLUMN)
    baseline_stats = compute_stats(baseline_pm25_values)
    
    # Extract scientific window data (only if detected)
    window_duration = None
    window_mean_pm25 = None
    
    if window_detected:
        scientific_rows = extract_phase_data(rows, SCIENTIFIC_PHASE)
        scientific_pm25_values = [
            v for v in (safe_float(r.get(PM25_COLUMN)) for r in scientific_rows)
            if v is not None
        ]
        
        window_duration = compute_duration(scientific_rows, TIME_COLUMN)
        window_stats = compute_stats(scientific_pm25_values)
        window_mean_pm25 = window_stats["mean"]
    
    return {
        "run_id": run_id,
        "material": material,
        "environment": environment,
        "baseline_duration_s": baseline_duration,
        "baseline_mean_pm25": baseline_stats["mean"],
        "baseline_std_pm25": baseline_stats["std"],
        "baseline_cv": baseline_stats["cv"],
        "window_detected": window_detected,
        "window_duration_s": window_duration,
        "window_mean_pm25": window_mean_pm25,
        "final_result": final_result,
        "failure_reason": failure_reason if failure_reason else ""
    }


def main():
    """Main entry point: scan runs, compute stats, write summary CSV."""
    print("=" * 60)
    print("Task 2: Generating run_summary.csv")
    print("=" * 60)
    
    # Find all run directories
    run_dirs = sorted([
        d for d in RUNS_DIR.iterdir()
        if d.is_dir() and (d / "raw.csv").exists()
    ])
    
    print(f"\nFound {len(run_dirs)} run directories.\n")
    
    # Process each run
    summaries = []
    for run_dir in run_dirs:
        print(f"Processing: {run_dir.name}")
        result = process_run(run_dir)
        if result:
            summaries.append(result)
            print(f"  [OK] baseline={result['baseline_duration_s']}s, "
                  f"mean_pm25={result['baseline_mean_pm25']}, "
                  f"window={result['window_detected']}")
    
    print(f"\nSuccessfully processed {len(summaries)} runs.\n")
    
    # Write output CSV
    output_path = RUNS_DIR / "run_summary.csv"
    fieldnames = [
        "run_id",
        "material",
        "environment",
        "baseline_duration_s",
        "baseline_mean_pm25",
        "baseline_std_pm25",
        "baseline_cv",
        "window_detected",
        "window_duration_s",
        "window_mean_pm25",
        "final_result",
        "failure_reason"
    ]
    
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(summaries)
    
    print(f"Written: {output_path}")
    print("=" * 60)
    
    # Print preview
    print("\nPreview (first 5 rows):\n")
    print(",".join(fieldnames))
    for row in summaries[:5]:
        print(",".join(str(row.get(k, "")) for k in fieldnames))
    
    print("\n" + "=" * 60)
    print("DONE")


if __name__ == "__main__":
    main()

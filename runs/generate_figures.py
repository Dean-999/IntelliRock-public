#!/usr/bin/env python3
"""
Task 3: Generate publication-quality figures from IntelliRock experiment data.

Figures generated:
  1. PM2.5 Time Series with Scientific Window (representative PASS run)
  2. Baseline Stability Metric: PASS vs FAIL (boxplot)
  3. PM2.5 Acceptance Comparison (scatter plot)

Requirements:
  - matplotlib, pandas (standard scientific Python stack)
  - Figures are saved as high-resolution PNG (300 DPI)

Author: Dean Shen
Date: 2026-01-18
"""

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from pathlib import Path
import numpy as np

# Configuration
RUNS_DIR = Path(__file__).parent
OUTPUT_DIR = RUNS_DIR / "figures"
DPI = 300

# Representative run for Figure 1 (granite, indoor, good baseline, PASS)
REPRESENTATIVE_RUN = "20251230_214959"

# Create output directory
OUTPUT_DIR.mkdir(exist_ok=True)

# Style configuration for publication quality
plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.size': 11,
    'axes.titlesize': 12,
    'axes.labelsize': 11,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.dpi': 100,
    'savefig.dpi': DPI,
    'axes.spines.top': False,
    'axes.spines.right': False,
})


def load_run_summary() -> pd.DataFrame:
    """Load run_summary.csv."""
    return pd.read_csv(RUNS_DIR / "run_summary.csv")


def load_raw_csv(run_id: str) -> pd.DataFrame:
    """Load raw.csv for a specific run."""
    return pd.read_csv(RUNS_DIR / run_id / "raw.csv")


# =============================================================================
# FIGURE 1: PM2.5 Time Series with Scientific Window
# =============================================================================
def generate_figure1():
    """
    Figure 1: PM2.5 time series showing baseline and scientific window.
    Uses a representative PASS run to demonstrate the gating system.
    """
    print("Generating Figure 1: PM2.5 Time Series...")
    
    # Load data
    df = load_raw_csv(REPRESENTATIVE_RUN)
    
    # Extract relevant columns
    time = df['t_rel_s'].values
    pm25 = df['pm2_5'].values
    phase = df['phase'].values
    
    # Create figure
    fig, ax = plt.subplots(figsize=(10, 5))
    
    # Plot PM2.5 time series
    ax.plot(time, pm25, color='#2C3E50', linewidth=0.8, alpha=0.9, label='PM2.5')
    
    # Identify phase boundaries
    baseline_mask = phase == 'BASELINE'
    scientific_mask = phase == 'SCIENTIFIC'
    warmup_mask = phase == 'WARMUP'
    
    # Get time ranges for each phase
    if baseline_mask.any():
        baseline_start = time[baseline_mask].min()
        baseline_end = time[baseline_mask].max()
        ax.axvspan(baseline_start, baseline_end, alpha=0.2, color='#3498DB', 
                   label='Baseline Window')
    
    if scientific_mask.any():
        sci_start = time[scientific_mask].min()
        sci_end = time[scientific_mask].max()
        ax.axvspan(sci_start, sci_end, alpha=0.2, color='#27AE60', 
                   label='Scientific Window (Accepted)')
    
    # Styling
    ax.set_xlabel('Time (seconds)')
    ax.set_ylabel('PM2.5 (µg/m³)')
    ax.set_title('Adaptive Gating Correctly Identifies Stable Scientific Window for PM2.5 Measurement',
                 fontweight='bold', pad=15)
    
    # Add legend
    ax.legend(loc='upper right', framealpha=0.9)
    
    # Add grid for readability
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_xlim(0, time.max())
    ax.set_ylim(0, max(pm25[~np.isnan(pm25)]) * 1.1)
    
    # Add annotation for material
    ax.text(0.02, 0.98, f'Material: Granite\nEnvironment: Indoor',
            transform=ax.transAxes, fontsize=9, verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    
    plt.tight_layout()
    
    # Save
    output_path = OUTPUT_DIR / "fig1_pm25_time_series.png"
    plt.savefig(output_path, dpi=DPI, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"  Saved: {output_path}")
    
    # Return caption
    return """
Figure 1: PM2.5 concentration time series from a representative granite sample 
(indoor conditions). The adaptive gating system correctly identifies a stable 
baseline window (blue) and subsequently accepts the scientific measurement window 
(green) where grinding-induced PM2.5 is captured for analysis.
""".strip()


# =============================================================================
# FIGURE 2: Baseline Stability Metric (PASS vs FAIL)
# =============================================================================
def generate_figure2():
    """
    Figure 2: Boxplot comparing baseline CV between PASS and FAIL runs.
    Shows that failed runs have distinct baseline characteristics.
    """
    print("Generating Figure 2: Baseline Stability Metric...")
    
    # Load summary data
    df = load_run_summary()
    
    # Handle missing CV values (fill NaN with 0 for failed runs with 0 baseline)
    df['baseline_cv'] = df['baseline_cv'].fillna(0)
    
    # Create figure
    fig, ax = plt.subplots(figsize=(6, 5))
    
    # Separate PASS and FAIL
    pass_runs = df[df['final_result'] == 'PASS']
    fail_runs = df[df['final_result'] == 'FAIL']
    
    # Colors
    pass_color = '#27AE60'
    fail_color = '#E74C3C'
    
    # Create positions for box plots
    positions = [1, 2]
    
    # Box plot data
    box_data = [
        pass_runs['baseline_cv'].dropna().values,
        fail_runs['baseline_cv'].dropna().values
    ]
    
    # Create box plots
    bp = ax.boxplot(box_data, positions=positions, widths=0.5, patch_artist=True,
                    showfliers=False)
    
    # Color the boxes
    colors = [pass_color, fail_color]
    for patch, color in zip(bp['boxes'], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.3)
    for median in bp['medians']:
        median.set_color('black')
        median.set_linewidth(2)
    
    # Overlay individual points (strip plot style)
    for i, (data, color) in enumerate(zip(box_data, colors)):
        x = np.random.normal(positions[i], 0.04, size=len(data))
        ax.scatter(x, data, alpha=0.7, color=color, edgecolor='white', 
                   linewidth=0.5, s=60, zorder=10)
    
    # Styling
    ax.set_xticks(positions)
    ax.set_xticklabels(['PASS\n(n={})'.format(len(pass_runs)), 
                        'FAIL\n(n={})'.format(len(fail_runs))])
    ax.set_ylabel('Baseline CV (Coefficient of Variation)')
    ax.set_title('Low Baseline Variability Characterizes Accepted Experimental Runs',
                 fontweight='bold', pad=15)
    
    ax.set_xlim(0.5, 2.5)
    ax.grid(True, axis='y', alpha=0.3, linestyle='--')
    
    plt.tight_layout()
    
    # Save
    output_path = OUTPUT_DIR / "fig2_baseline_stability.png"
    plt.savefig(output_path, dpi=DPI, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"  Saved: {output_path}")
    
    # Return caption
    return """
Figure 2: Baseline coefficient of variation (CV) for passed vs. failed experimental 
runs. Each point represents an independent run (trial3 and trial4 included). Passed 
runs exhibit consistently low baseline variability, while the failed run shows 
anomalous sensor behavior (CV undefined due to zero readings).
""".strip()


# =============================================================================
# FIGURE 3: PM2.5 Acceptance Comparison
# =============================================================================
def generate_figure3():
    """
    Figure 3: Scatter plot comparing accepted window PM2.5 values.
    Shows how gating affects which PM2.5 values are reported.
    """
    print("Generating Figure 3: PM2.5 Acceptance Comparison...")
    
    # Load summary data
    df = load_run_summary()
    
    # Create figure
    fig, ax = plt.subplots(figsize=(8, 5))
    
    # Separate PASS (with window) and FAIL
    pass_with_window = df[(df['final_result'] == 'PASS') & (df['window_detected'] == True)]
    fail_runs = df[df['final_result'] == 'FAIL']
    
    # Colors
    pass_color = '#27AE60'
    fail_color = '#E74C3C'
    
    # Plot PASS runs - baseline vs window PM2.5
    ax.scatter(pass_with_window['baseline_mean_pm25'], 
               pass_with_window['window_mean_pm25'],
               c=pass_color, s=80, alpha=0.7, edgecolor='white', 
               linewidth=1, label=f'PASS (n={len(pass_with_window)})', zorder=10)
    
    # Plot FAIL runs (no window, so plot at y=0 or mark differently)
    if len(fail_runs) > 0:
        ax.scatter(fail_runs['baseline_mean_pm25'], 
                   [0] * len(fail_runs),
                   c=fail_color, s=100, alpha=0.7, edgecolor='white',
                   linewidth=1, marker='X', label=f'FAIL (n={len(fail_runs)})', zorder=10)
    
    # Add reference line (y = x) to show deviation from baseline
    max_val = max(pass_with_window['baseline_mean_pm25'].max(), 
                  pass_with_window['window_mean_pm25'].max()) * 1.1
    ax.plot([0, max_val], [0, max_val], 'k--', alpha=0.3, linewidth=1, 
            label='Unity line (y = x)')
    
    # Styling
    ax.set_xlabel('Baseline Mean PM2.5 (µg/m³)')
    ax.set_ylabel('Scientific Window Mean PM2.5 (µg/m³)')
    ax.set_title('Gating System Accepts Only Runs with Valid Baseline Measurements',
                 fontweight='bold', pad=15)
    
    ax.legend(loc='upper left', framealpha=0.9)
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_xlim(-5, max_val)
    ax.set_ylim(-5, max_val)
    
    # Add annotation explaining the pattern
    ax.text(0.98, 0.02, 
            'Failed runs have zero baseline\n(sensor malfunction)',
            transform=ax.transAxes, fontsize=9, verticalalignment='bottom',
            horizontalalignment='right',
            bbox=dict(boxstyle='round', facecolor='#FADBD8', alpha=0.8))
    
    plt.tight_layout()
    
    # Save
    output_path = OUTPUT_DIR / "fig3_pm25_acceptance.png"
    plt.savefig(output_path, dpi=DPI, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"  Saved: {output_path}")
    
    # Return caption
    return """
Figure 3: Comparison of baseline and scientific window PM2.5 values for all runs. 
Green circles represent accepted runs where both baseline and grinding window 
measurements were valid. Red X marks the failed run, rejected due to zero baseline 
readings (sensor malfunction). The gating system ensures only high-quality 
measurements are reported.
""".strip()


# =============================================================================
# MAIN
# =============================================================================
def main():
    """Generate all figures and print captions."""
    print("=" * 60)
    print("Task 3: Generating Publication-Quality Figures")
    print("=" * 60)
    print(f"\nOutput directory: {OUTPUT_DIR}\n")
    
    captions = {}
    
    # Generate each figure
    captions['Figure 1'] = generate_figure1()
    captions['Figure 2'] = generate_figure2()
    captions['Figure 3'] = generate_figure3()
    
    # Print summary
    print("\n" + "=" * 60)
    print("FIGURE CAPTIONS")
    print("=" * 60)
    
    for name, caption in captions.items():
        print(f"\n{name}:")
        print("-" * 40)
        print(caption)
    
    print("\n" + "=" * 60)
    print(f"All figures saved to: {OUTPUT_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    main()

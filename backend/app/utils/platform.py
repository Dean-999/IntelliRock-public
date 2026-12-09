"""
Platform detection utilities.
"""
import platform
import os
from typing import Optional


def get_platform_info() -> dict:
    """
    Get information about the current platform.
    
    Returns:
        Dictionary with platform details.
    """
    return {
        "system": platform.system(),
        "node": platform.node(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python_version": platform.python_version(),
    }


def is_linux() -> bool:
    """Check if running on Linux."""
    return platform.system() == "Linux"


def is_macos() -> bool:
    """Check if running on macOS."""
    return platform.system() == "Darwin"


def is_windows() -> bool:
    """Check if running on Windows."""
    return platform.system() == "Windows"


def is_raspberry_pi() -> bool:
    """
    Check if running on Raspberry Pi.
    
    Returns:
        True if running on Raspberry Pi.
    """
    if not is_linux():
        return False
    
    # Check /proc/cpuinfo for Raspberry Pi markers
    try:
        with open("/proc/cpuinfo", "r") as f:
            cpuinfo = f.read()
            return "Raspberry Pi" in cpuinfo or "BCM" in cpuinfo
    except FileNotFoundError:
        return False


def is_arm() -> bool:
    """Check if running on ARM architecture."""
    machine = platform.machine().lower()
    return "arm" in machine or "aarch" in machine


def get_cpu_count() -> int:
    """Get the number of CPU cores."""
    return os.cpu_count() or 1


def get_memory_info() -> Optional[dict]:
    """
    Get memory information (Linux only).
    
    Returns:
        Dictionary with memory info or None if not available.
    """
    try:
        with open("/proc/meminfo", "r") as f:
            lines = f.readlines()
        
        info = {}
        for line in lines:
            parts = line.split(":")
            if len(parts) == 2:
                key = parts[0].strip()
                value = parts[1].strip().split()[0]  # Get just the number
                try:
                    info[key] = int(value)
                except ValueError:
                    pass
        
        return {
            "total_kb": info.get("MemTotal", 0),
            "available_kb": info.get("MemAvailable", 0),
            "free_kb": info.get("MemFree", 0),
        }
    except FileNotFoundError:
        return None

"""
Material context collector for run-level logging.

Collects material/vision context at experiment finalization time
without modifying PM QC ACCEPT/REJECT logic.
"""
from typing import Optional, Dict, Any

from app.services.material.vision_provider import get_vision_service
from app.services.material.prior_library import get_prior_library
from app.services.material.consistency import get_consistency_checker
from app.core.state_store import get_state_store
from app.services.analysis.window_stats import (
    compute_stats_from_samples,
    extract_pm25_values,
)
from app.logging_config import get_logger

logger = get_logger(__name__)


def _get_pm_stats_for_run() -> tuple:
    """
    Get PM statistics from the state store for consistency checking.
    
    This reads from the same source as the PM QC pipeline but does NOT
    modify ACCEPT/REJECT decisions.
    
    Returns:
        Tuple of (pm_validity, baseline_mean, window_mean, window_std)
    """
    store = get_state_store()
    
    # Get samples for baseline/window computation
    baseline_samples = store.get_samples_in_window(60)  # Last 60s as proxy
    window_samples = store.get_samples_in_window(10)  # Last 10s as window
    
    baseline_mean = None
    window_mean = None
    window_std = None
    pm_validity = "unknown"
    
    if len(baseline_samples) >= 2:
        try:
            baseline_stats = compute_stats_from_samples(baseline_samples, extract_pm25_values)
            if baseline_stats:
                baseline_mean = baseline_stats.mean
        except Exception:
            pass
    
    if len(window_samples) >= 2:
        try:
            window_stats = compute_stats_from_samples(window_samples, extract_pm25_values)
            if window_stats:
                window_mean = window_stats.mean
                window_std = window_stats.std_dev
                pm_validity = "ACCEPT"  # Valid window data available
        except Exception:
            pass
    
    return pm_validity, baseline_mean, window_mean, window_std


def collect_material_context() -> Optional[Dict[str, Any]]:
    """
    Collect current material context for run-level logging.
    
    Returns the material context structure suitable for persisting
    to metadata.json. Returns None if material services are unavailable.
    
    This function:
    - Uses the same services as /api/material/current
    - Does NOT modify PM QC ACCEPT/REJECT decisions
    - Logs UNKNOWN status with reason if stats are missing
    
    Returns:
        Dictionary with structure:
        {
            "vision": {
                "mode": str,
                "top1_label": str,
                "top1_confidence": float,
                "top3": [{"label": str, "confidence": float}],
                "model_version": str | null
            },
            "material": {
                "label": str,
                "prior_id": str,
                "family": str,
                "dust_tendency": str,
                "evidence_level": str
            },
            "consistency": {
                "status": "MATCH|MISMATCH|UNKNOWN",
                "reason": str,
                "suggested_action": str
            },
            "library": {
                "seed_version": int
            }
        }
        
        Or None if collection fails.
    """
    try:
        vision_service = get_vision_service()
        prior_library = get_prior_library()
        consistency_checker = get_consistency_checker()
        
        # Get or create vision result
        vision_result = vision_service.get_current_material()
        if vision_result is None:
            try:
                vision_result = vision_service.classify()
            except NotImplementedError:
                logger.warning("Real vision mode not implemented, using fallback")
                return None
        
        if vision_result is None:
            logger.warning("No vision result available for material context")
            return None
        
        # Build vision info
        vision_info = {
            "mode": vision_result.mode,
            "top1_label": vision_result.label,
            "top1_confidence": vision_result.confidence,
            "top3": [
                {"label": l, "confidence": c} 
                for l, c in vision_result.top3
            ],
            "model_version": None,  # Not implemented yet
        }
        
        # Get prior/material info
        material_prior = prior_library.get_material(vision_result.label)
        material_info = {
            "label": vision_result.label,
            "prior_id": material_prior.prior_id if material_prior else None,
            "family": material_prior.family if material_prior else "unknown",
            "dust_tendency": material_prior.dust_tendency.value if material_prior else "unknown",
            "evidence_level": material_prior.evidence_level if material_prior else "unknown",
        }
        
        # Get PM stats for consistency check
        pm_validity, baseline_mean, window_mean, window_std = _get_pm_stats_for_run()
        
        # Run consistency check (this does NOT affect ACCEPT/REJECT)
        consistency_result = consistency_checker.check_simple(
            pm_validity=pm_validity,
            baseline_mean=baseline_mean,
            window_mean=window_mean,
            material_label=vision_result.label,
            confidence=vision_result.confidence,
            window_std=window_std,
        )
        
        consistency_info = {
            "status": consistency_result.status.value,
            "reason": consistency_result.reason,
            "suggested_action": consistency_result.suggested_action,
        }
        
        # Get library info
        stats = prior_library.get_stats()
        library_info = {
            "seed_version": stats.get("seed_version", 0),
        }
        
        return {
            "vision": vision_info,
            "material": material_info,
            "consistency": consistency_info,
            "library": library_info,
        }
        
    except Exception as e:
        logger.error(f"Failed to collect material context: {e}")
        return None


def get_material_summary_fields() -> Dict[str, Any]:
    """
    Get minimal material fields for CSV summary.
    
    Returns:
        Dictionary with keys:
        - material_label
        - evidence_level
        - consistency_status
    """
    context = collect_material_context()
    
    if context is None:
        return {
            "material_label": None,
            "evidence_level": None,
            "consistency_status": None,
        }
    
    return {
        "material_label": context["material"]["label"],
        "evidence_level": context["material"]["evidence_level"],
        "consistency_status": context["consistency"]["status"],
    }

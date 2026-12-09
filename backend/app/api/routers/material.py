"""
Material context endpoints for Vision Side-Valve.

Provides material classification, prior library access, and consistency checking.
Does NOT override PM QC ACCEPT/REJECT decisions.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import time

from app.services.material.vision_provider import get_vision_service, VisionResult
from app.services.material.prior_library import get_prior_library, MaterialPrior
from app.services.material.consistency import (
    get_consistency_checker,
    ConsistencyInput,
    ConsistencyResult,
)
from app.services.material.db import get_material_database
from app.core.state_store import get_state_store
from app.services.analysis.window_stats import (
    compute_stats_from_samples,
    extract_pm25_values,
)
from app.domain.enums import ConsistencyStatus
from app.logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/material", tags=["material"])


# ============ Request/Response Models ============

class MaterialOverrideRequest(BaseModel):
    """Request to set a temporary material override."""
    label: str = Field(..., description="Material label to override")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Override confidence (0-1)")


class Top3Item(BaseModel):
    """Single item in top-3 classification."""
    label: str
    confidence: float


class MaterialInfo(BaseModel):
    """Current material classification."""
    label: Optional[str]  # None when real mode inference not enabled
    confidence: Optional[float]  # None when real mode inference not enabled
    mode: str
    top3: List[Top3Item]


class PriorInfo(BaseModel):
    """Material prior information."""
    family: str
    dust_tendency: str
    expected_pattern: str
    statement: str
    evidence_level: str
    refs: List[str]


class ConsistencyInfo(BaseModel):
    """Consistency check result."""
    status: str
    reason: str
    suggested_action: str


class LibraryInfo(BaseModel):
    """Library metadata."""
    seed_version: int
    materials_count: int
    priors_count: int


class MaterialContextResponse(BaseModel):
    """Full material context response."""
    material: MaterialInfo
    prior: Optional[PriorInfo]
    consistency: ConsistencyInfo
    library: LibraryInfo
    timestamp: float


class PriorSummary(BaseModel):
    """Short prior summary."""
    process: str
    dust_tendency: str
    evidence_level: str


class MaterialWithPriors(BaseModel):
    """Material with prior summaries."""
    id: str
    display_name: str
    family: str
    priors: List[PriorSummary]


class MaterialPriorsResponse(BaseModel):
    """List of materials with priors."""
    materials: List[MaterialWithPriors]
    count: int


class EvidenceLevelStats(BaseModel):
    """Evidence level distribution."""
    A: int = 0
    B: int = 0
    C: int = 0


class LibraryStatsResponse(BaseModel):
    """Library statistics response."""
    materials_count: int
    priors_count: int
    references_count: int
    evidence_levels: EvidenceLevelStats
    dust_tendencies: Dict[str, int]
    seed_version: int
    build_timestamp: Optional[float]


# ============ Helper Functions ============

def _get_pm_stats() -> tuple:
    """
    Get PM statistics from the state store.
    
    Returns:
        Tuple of (pm_validity, baseline_mean, window_mean, window_std)
        
    Note: In the current system, we don't have explicit ACCEPT/REJECT tracking.
    We derive validity from whether we have sufficient samples.
    """
    store = get_state_store()
    
    # Get baseline samples (first 30 seconds of data, or use all if running)
    # This is a simplified heuristic - in production, you'd track baseline phase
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
                pm_validity = "ACCEPT"  # We have valid window data
        except Exception:
            pass
    
    return pm_validity, baseline_mean, window_mean, window_std


# ============ Endpoints ============

@router.get(
    "/current",
    response_model=MaterialContextResponse,
    summary="Get current material context",
    description="""
    Returns the current material classification, prior information, and consistency status.
    
    The consistency status (MATCH/MISMATCH/UNKNOWN) is a side-valve flag that does NOT
    override the PM QC ACCEPT/REJECT decisions.
    
    Works even without photos using manual/mock vision mode.
    """
)
async def get_current_material() -> MaterialContextResponse:
    """Get the current material context."""
    vision_service = get_vision_service()
    prior_library = get_prior_library()
    consistency_checker = get_consistency_checker()
    
    # Get or create vision result
    vision_result = vision_service.get_current_material()
    if vision_result is None:
        try:
            vision_result = vision_service.classify()
        except NotImplementedError as e:
            raise HTTPException(status_code=501, detail=str(e))
    
    # Build material info
    material_info = MaterialInfo(
        label=vision_result.label,
        confidence=vision_result.confidence,
        mode=vision_result.mode,
        top3=[Top3Item(label=l, confidence=c) for l, c in vision_result.top3],
    )
    
    # Get prior info
    prior_info = None
    material = prior_library.get_material(vision_result.label)
    if material:
        prior_info = PriorInfo(
            family=material.family,
            dust_tendency=material.dust_tendency.value,
            expected_pattern=material.expected_pattern,
            statement=material.statement,
            evidence_level=material.evidence_level,
            refs=material.refs,
        )
    
    # Get PM stats from state store
    pm_validity, baseline_mean, window_mean, window_std = _get_pm_stats()
    
    # Run consistency check
    consistency_result = consistency_checker.check_simple(
        pm_validity=pm_validity,
        baseline_mean=baseline_mean,
        window_mean=window_mean,
        material_label=vision_result.label,
        confidence=vision_result.confidence,
        window_std=window_std,
    )
    
    consistency_info = ConsistencyInfo(
        status=consistency_result.status.value,
        reason=consistency_result.reason,
        suggested_action=consistency_result.suggested_action,
    )
    
    # Get library stats
    stats = prior_library.get_stats()
    library_info = LibraryInfo(
        seed_version=stats.get("seed_version", 0),
        materials_count=stats.get("materials_count", 0),
        priors_count=stats.get("priors_count", 0),
    )
    
    return MaterialContextResponse(
        material=material_info,
        prior=prior_info,
        consistency=consistency_info,
        library=library_info,
        timestamp=time.time(),
    )


@router.get(
    "/priors",
    response_model=MaterialPriorsResponse,
    summary="Get all material priors",
    description="Returns list of supported materials with a short summary per material."
)
async def get_material_priors() -> MaterialPriorsResponse:
    """Get all materials with their priors."""
    prior_library = get_prior_library()
    
    materials_data = prior_library.list_materials_with_priors()
    
    materials = [
        MaterialWithPriors(
            id=m["id"],
            display_name=m["display_name"],
            family=m["family"],
            priors=[
                PriorSummary(
                    process=p["process"],
                    dust_tendency=p["dust_tendency"],
                    evidence_level=p["evidence_level"],
                )
                for p in m["priors"]
            ]
        )
        for m in materials_data
    ]
    
    return MaterialPriorsResponse(
        materials=materials,
        count=len(materials),
    )


@router.get(
    "/library/stats",
    response_model=LibraryStatsResponse,
    summary="Get library statistics",
    description="Returns counts by evidence level, materials, priors, and references."
)
async def get_library_stats() -> LibraryStatsResponse:
    """Get library statistics."""
    prior_library = get_prior_library()
    stats = prior_library.get_stats()
    
    evidence_levels = stats.get("evidence_levels", {})
    
    return LibraryStatsResponse(
        materials_count=stats.get("materials_count", 0),
        priors_count=stats.get("priors_count", 0),
        references_count=stats.get("references_count", 0),
        evidence_levels=EvidenceLevelStats(
            A=evidence_levels.get("A", 0),
            B=evidence_levels.get("B", 0),
            C=evidence_levels.get("C", 0),
        ),
        dust_tendencies=stats.get("dust_tendencies", {}),
        seed_version=stats.get("seed_version", 0),
        build_timestamp=stats.get("build_timestamp"),
    )


@router.post(
    "/override",
    response_model=MaterialContextResponse,
    summary="Set temporary material override",
    description="""
    Set a temporary material override for testing purposes.
    
    The override expires after a configurable time (default 30 minutes)
    or on server restart.
    
    Label must exist in the database materials table.
    """
)
async def set_material_override(request: MaterialOverrideRequest) -> MaterialContextResponse:
    """Set a temporary material override."""
    prior_library = get_prior_library()
    
    # Validate label exists
    if not prior_library.has_material(request.label):
        raise HTTPException(
            status_code=400,
            detail=f"Material '{request.label}' not found in library. "
                   f"Available: {', '.join(prior_library.list_materials())}"
        )
    
    vision_service = get_vision_service()
    vision_service.set_override(
        label=request.label,
        confidence=request.confidence,
    )
    
    logger.info(f"Set material override: {request.label} ({request.confidence:.0%})")
    
    return await get_current_material()


@router.delete(
    "/override",
    summary="Clear material override",
    description="Clear the temporary material override."
)
async def clear_material_override() -> dict:
    """Clear the temporary material override."""
    vision_service = get_vision_service()
    vision_service.clear_override()
    
    return {"status": "ok", "message": "Override cleared"}


@router.get(
    "/override",
    summary="Get override status",
    description="Get information about the current override, if any."
)
async def get_override_status() -> dict:
    """Get current override status."""
    vision_service = get_vision_service()
    override_info = vision_service.get_override_info()
    
    if override_info:
        return {
            "active": True,
            **override_info,
        }
    
    return {"active": False}


@router.post(
    "/classify",
    response_model=MaterialContextResponse,
    summary="Run material classification",
    description="Trigger a new material classification."
)
async def run_classification() -> MaterialContextResponse:
    """Run material classification."""
    vision_service = get_vision_service()
    
    try:
        vision_service.classify()
    except NotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e))
    
    return await get_current_material()


@router.get(
    "/mode",
    summary="Get current vision mode",
    description="Returns the current vision provider mode."
)
async def get_vision_mode() -> dict:
    """Get the current vision mode."""
    vision_service = get_vision_service()
    mode = vision_service.get_mode()
    
    return {
        "mode": mode.value,
        "description": {
            "manual": "Uses VISION_MANUAL_LABEL and VISION_CONFIDENCE from settings",
            "mock": "Returns deterministic mock data for testing",
            "real": "Uses actual vision model (not yet implemented)",
        }.get(mode.value, "Unknown mode"),
    }


@router.get(
    "/priors/{label}",
    summary="Get priors for a specific material",
    description="Returns all priors for a specific material."
)
async def get_priors_for_material(label: str) -> dict:
    """Get all priors for a specific material."""
    db = get_material_database()
    
    if not db.material_exists(label.lower()):
        raise HTTPException(
            status_code=404,
            detail=f"Material '{label}' not found"
        )
    
    material = db.get_material(label.lower())
    priors = db.get_priors_for_material(label.lower())
    
    return {
        "material": material.to_dict() if material else None,
        "priors": [
            {
                **p.to_dict(),
                "references": [
                    db.get_reference(ref_id).to_dict() 
                    for ref_id in p.ref_ids 
                    if db.get_reference(ref_id)
                ]
            }
            for p in priors
        ],
        "count": len(priors),
    }


@router.get(
    "/references",
    summary="Get all references",
    description="Returns all references in the library."
)
async def get_all_references() -> dict:
    """Get all references."""
    db = get_material_database()
    refs = db.list_references()
    
    return {
        "references": [r.to_dict() for r in refs],
        "count": len(refs),
    }


@router.get(
    "/references/{ref_id}",
    summary="Get a specific reference",
    description="Returns details for a specific reference."
)
async def get_reference(ref_id: str) -> dict:
    """Get a specific reference."""
    db = get_material_database()
    ref = db.get_reference(ref_id)
    
    if not ref:
        raise HTTPException(
            status_code=404,
            detail=f"Reference '{ref_id}' not found"
        )
    
    return ref.to_dict()

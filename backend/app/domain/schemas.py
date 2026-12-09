"""
Pydantic schemas for API request/response validation.
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from app.domain.enums import (
    StabilityStatus,
    LightStatus,
    IntegrityStatus,
    SystemMode,
    BaselineStatus,
    ConsistencyStatus,
)


# ============ Health ============

class HealthResponse(BaseModel):
    """Health check response."""
    status: str = Field(default="ok", description="Health status")


# ============ Environment Context ============

class ParameterValue(BaseModel):
    """Single parameter with value, unit, and status."""
    value: float = Field(..., description="Parameter value")
    unit: str = Field(..., description="Unit of measurement")
    status: StabilityStatus = Field(..., description="Stability status")


class OptionalParameterValue(BaseModel):
    """Optional parameter (like pressure)."""
    value: Optional[float] = Field(None, description="Parameter value")
    unit: str = Field(..., description="Unit of measurement")
    status: StabilityStatus = Field(..., description="Stability status")
    optional: bool = Field(default=True, description="Whether this parameter is optional")


class EnvironmentContext(BaseModel):
    """Environment sensor context."""
    temperature: ParameterValue
    humidity: ParameterValue
    pressure: OptionalParameterValue


class LightValue(BaseModel):
    """Light sensor value without status."""
    value: float = Field(..., description="Light value in lux")
    unit: str = Field(default="lux", description="Unit of measurement")


class LightContext(BaseModel):
    """Light sensor context."""
    lux: LightValue
    delta_lux: LightValue
    window_seconds: int = Field(..., description="Analysis window in seconds")
    status: LightStatus = Field(..., description="Light stability status")


class ContextResponse(BaseModel):
    """Full context response for /api/context/current."""
    environment: EnvironmentContext
    light: LightContext
    integrity: IntegrityStatus
    timestamp: float = Field(..., description="Unix timestamp")


# ============ PM Sensor ============

class PMValue(BaseModel):
    """PM2.5 value."""
    value: float = Field(..., description="PM2.5 concentration")
    unit: str = Field(default="ug/m3", description="Unit of measurement")


class PMResponse(BaseModel):
    """PM sensor response for /api/pm/current."""
    pm25: PMValue
    timestamp: float = Field(..., description="Unix timestamp")


# ============ System State ============

class SystemStateResponse(BaseModel):
    """System state response for /api/system/state."""
    mode: SystemMode = Field(..., description="Current system mode")
    baseline: BaselineStatus = Field(..., description="Baseline calibration status")
    timestamp: float = Field(..., description="Unix timestamp")


# ============ Experiment Schemas ============

class ExperimentCreateRequest(BaseModel):
    """Request to create a new experiment."""
    rock_type: str = Field(..., description="Type of rock being tested")
    notes: Optional[str] = Field(None, description="Optional notes")


class ExperimentResponse(BaseModel):
    """Experiment details response."""
    id: str = Field(..., description="Experiment ID")
    rock_type: str
    phase: str
    started_at: float
    samples_count: int = 0
    notes: Optional[str] = None


class ExperimentListResponse(BaseModel):
    """List of experiments."""
    experiments: list[ExperimentResponse]
    total: int


# ============ Material Context (Vision Side-Valve) ============

class MaterialInfo(BaseModel):
    """Current material classification from vision."""
    label: str = Field(..., description="Material label")
    confidence: float = Field(..., description="Classification confidence (0-1)")
    mode: str = Field(..., description="Vision mode (manual/mock/real/override)")


class MaterialPriorInfo(BaseModel):
    """Material prior information from library."""
    family: str = Field(..., description="Material family (igneous/sedimentary/metamorphic)")
    expected_dust_tendency: str = Field(..., description="Expected dust generation (low/medium/high)")
    notes: str = Field(..., description="Material notes and characteristics")
    refs: List[str] = Field(default_factory=list, description="Reference IDs")


class ConsistencyInfo(BaseModel):
    """Consistency check result."""
    status: str = Field(..., description="Consistency status (MATCH/MISMATCH/UNKNOWN)")
    reason: str = Field(..., description="Explanation for the status")
    suggested_action: str = Field(..., description="Recommended action")


class MaterialContextResponse(BaseModel):
    """
    Full material context response for /api/material/current.
    
    This is the Vision Side-Valve response that adds MATCH/MISMATCH/UNKNOWN
    flags WITHOUT overriding the PM QC ACCEPT/REJECT decisions.
    """
    material: MaterialInfo
    prior: Optional[MaterialPriorInfo] = Field(None, description="Material prior if available")
    consistency: ConsistencyInfo
    timestamp: float = Field(..., description="Unix timestamp")


class MaterialOverrideRequest(BaseModel):
    """Request to set a temporary material override."""
    label: str = Field(..., description="Material label to override")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Override confidence (0-1)")


class MaterialPriorResponse(BaseModel):
    """Single material prior response."""
    label: str
    family: str
    expected_dust_tendency: str
    notes: str
    refs: List[str]
    density_range_g_cm3: Optional[List[float]] = None
    mohs_hardness_range: Optional[List[float]] = None


class MaterialPriorsListResponse(BaseModel):
    """List of all material priors."""
    materials: List[MaterialPriorResponse]
    total: int

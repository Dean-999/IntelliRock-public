"""
Material Prior Library for Vision Side-Valve consistency checking.

Provides high-level API for accessing material priors from SQLite database.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Any

from app.domain.enums import DustTendency
from app.services.material.db import (
    MaterialDatabase,
    MaterialRow,
    PriorRow,
    ReferenceRow,
    get_material_database,
)
from app.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class MaterialPrior:
    """Material prior data structure for API responses."""
    label: str
    display_name: str
    family: str
    dust_tendency: DustTendency
    expected_pattern: str
    statement: str
    evidence_level: str
    notes: str
    refs: List[str]
    process: str = "abrasion"
    prior_id: Optional[str] = None  # The database prior ID
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "label": self.label,
            "display_name": self.display_name,
            "family": self.family,
            "dust_tendency": self.dust_tendency.value,
            "expected_pattern": self.expected_pattern,
            "statement": self.statement,
            "evidence_level": self.evidence_level,
            "notes": self.notes,
            "refs": self.refs,
            "process": self.process,
            "prior_id": self.prior_id,
        }


@dataclass
class Reference:
    """Reference summary data structure."""
    ref_id: str
    title: str
    source: str
    summary: str
    year: Optional[str]
    doi: Optional[str]
    url: Optional[str]
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "ref_id": self.ref_id,
            "title": self.title,
            "source": self.source,
            "summary": self.summary,
            "year": self.year,
            "doi": self.doi,
            "url": self.url,
        }


class PriorLibrary:
    """
    High-level interface to the Material Prior Library.
    
    Provides lookup methods for materials, priors, and references.
    """
    
    def __init__(self, database: Optional[MaterialDatabase] = None):
        """
        Initialize the prior library.
        
        Args:
            database: MaterialDatabase instance (uses global if not provided).
        """
        self._db = database or get_material_database()
    
    def get_material(self, label: str) -> Optional[MaterialPrior]:
        """
        Get material prior by label.
        
        Returns the best (highest evidence) prior for the material.
        
        Args:
            label: Material label (e.g., "granite").
            
        Returns:
            MaterialPrior if found, None otherwise.
        """
        material = self._db.get_material(label.lower())
        if not material:
            return None
        
        # Get the best prior for this material
        prior = self._db.get_best_prior_for_material(label.lower())
        if not prior:
            # Return basic material info without prior details
            return MaterialPrior(
                label=material.id,
                display_name=material.display_name,
                family=material.family,
                dust_tendency=DustTendency.MEDIUM,  # Default
                expected_pattern="unknown",
                statement="No prior data available for this material.",
                evidence_level="C",
                notes=material.notes or "",
                refs=[],
                prior_id=None,
            )
        
        try:
            dust_tendency = DustTendency(prior.dust_tendency)
        except ValueError:
            dust_tendency = DustTendency.MEDIUM
        
        return MaterialPrior(
            label=material.id,
            display_name=material.display_name,
            family=material.family,
            dust_tendency=dust_tendency,
            expected_pattern=prior.expected_pattern,
            statement=prior.statement,
            evidence_level=prior.evidence_level,
            notes=material.notes or "",
            refs=prior.ref_ids,
            process=prior.process,
            prior_id=prior.id,
        )
    
    def get_material_with_process(
        self, 
        label: str, 
        process: str = "abrasion"
    ) -> Optional[MaterialPrior]:
        """
        Get material prior for a specific process.
        
        Args:
            label: Material label.
            process: Process type (abrasion, grinding, cutting, general).
            
        Returns:
            MaterialPrior if found, None otherwise.
        """
        material = self._db.get_material(label.lower())
        if not material:
            return None
        
        prior = self._db.get_best_prior_for_material(label.lower(), process)
        if not prior:
            return self.get_material(label)  # Fall back to default
        
        try:
            dust_tendency = DustTendency(prior.dust_tendency)
        except ValueError:
            dust_tendency = DustTendency.MEDIUM
        
        return MaterialPrior(
            label=material.id,
            display_name=material.display_name,
            family=material.family,
            dust_tendency=dust_tendency,
            expected_pattern=prior.expected_pattern,
            statement=prior.statement,
            evidence_level=prior.evidence_level,
            notes=material.notes or "",
            refs=prior.ref_ids,
            process=prior.process,
            prior_id=prior.id,
        )
    
    def get_reference(self, ref_id: str) -> Optional[Reference]:
        """
        Get reference by ID.
        
        Args:
            ref_id: Reference ID.
            
        Returns:
            Reference if found, None otherwise.
        """
        ref = self._db.get_reference(ref_id)
        if not ref:
            return None
        
        return Reference(
            ref_id=ref.id,
            title=ref.title,
            source=ref.source,
            summary=ref.one_line_summary or "",
            year=ref.year,
            doi=ref.doi,
            url=ref.url,
        )
    
    def get_references_for_material(self, label: str) -> List[Reference]:
        """
        Get all references for a material's best prior.
        
        Args:
            label: Material label.
            
        Returns:
            List of Reference objects.
        """
        prior = self._db.get_best_prior_for_material(label.lower())
        if not prior:
            return []
        
        refs = self._db.get_references_for_prior(prior.id)
        return [
            Reference(
                ref_id=r.id,
                title=r.title,
                source=r.source,
                summary=r.one_line_summary or "",
                year=r.year,
                doi=r.doi,
                url=r.url,
            )
            for r in refs
        ]
    
    def list_materials(self) -> List[str]:
        """Get list of all material labels."""
        materials = self._db.list_materials()
        return [m.id for m in materials]
    
    def list_all_priors(self) -> List[MaterialPrior]:
        """Get list of all materials with their best priors."""
        materials = self._db.list_materials()
        result = []
        
        for mat in materials:
            prior = self.get_material(mat.id)
            if prior:
                result.append(prior)
        
        return result
    
    def list_materials_with_priors(self) -> List[Dict[str, Any]]:
        """
        List all materials with summary of their priors.
        
        Returns structured data for API response.
        """
        materials = self._db.list_materials()
        result = []
        
        for mat in materials:
            priors = self._db.get_priors_for_material(mat.id)
            
            prior_summaries = [
                {
                    "process": p.process,
                    "dust_tendency": p.dust_tendency,
                    "evidence_level": p.evidence_level,
                }
                for p in priors
            ]
            
            result.append({
                "id": mat.id,
                "display_name": mat.display_name,
                "family": mat.family,
                "priors": prior_summaries,
            })
        
        return result
    
    def has_material(self, label: str) -> bool:
        """Check if a material exists in the library."""
        return self._db.material_exists(label.lower())
    
    def get_stats(self) -> Dict[str, Any]:
        """Get library statistics."""
        return self._db.get_stats()
    
    def get_dust_tendency(self, label: str) -> Optional[DustTendency]:
        """
        Get the dust tendency for a material.
        
        Args:
            label: Material label.
            
        Returns:
            DustTendency if found, None otherwise.
        """
        prior = self.get_material(label)
        if prior:
            return prior.dust_tendency
        return None


# Global prior library instance
_prior_library: Optional[PriorLibrary] = None


def get_prior_library() -> PriorLibrary:
    """Get the global prior library instance."""
    global _prior_library
    if _prior_library is None:
        _prior_library = PriorLibrary()
    return _prior_library


def reset_prior_library() -> None:
    """Reset the global prior library (for testing)."""
    global _prior_library
    _prior_library = None

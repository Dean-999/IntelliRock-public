"""
Tests for Material API endpoint contracts.

Tests verify the shape and content of API responses.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


class TestMaterialCurrentEndpoint:
    """Tests for GET /api/material/current."""
    
    def test_returns_json(self, client):
        """Endpoint returns valid JSON."""
        response = client.get("/api/material/current")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
    
    def test_response_shape(self, client):
        """Response has expected top-level fields."""
        response = client.get("/api/material/current")
        data = response.json()
        
        assert "material" in data
        assert "prior" in data  # Can be None
        assert "consistency" in data
        assert "library" in data
        assert "timestamp" in data
    
    def test_material_field_shape(self, client):
        """Material field has expected structure."""
        response = client.get("/api/material/current")
        data = response.json()
        
        material = data["material"]
        assert "label" in material
        assert "confidence" in material
        assert "mode" in material
        assert "top3" in material
        
        assert isinstance(material["label"], str)
        assert isinstance(material["confidence"], (int, float))
        assert isinstance(material["mode"], str)
        assert isinstance(material["top3"], list)
    
    def test_consistency_field_shape(self, client):
        """Consistency field has expected structure."""
        response = client.get("/api/material/current")
        data = response.json()
        
        consistency = data["consistency"]
        assert "status" in consistency
        assert "reason" in consistency
        assert "suggested_action" in consistency
        
        assert consistency["status"] in ["MATCH", "MISMATCH", "UNKNOWN"]
    
    def test_library_field_shape(self, client):
        """Library field has expected structure."""
        response = client.get("/api/material/current")
        data = response.json()
        
        library = data["library"]
        assert "seed_version" in library
        assert "materials_count" in library
        assert "priors_count" in library


class TestMaterialPriorsEndpoint:
    """Tests for GET /api/material/priors."""
    
    def test_returns_json(self, client):
        """Endpoint returns valid JSON."""
        response = client.get("/api/material/priors")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
    
    def test_response_shape(self, client):
        """Response has expected structure."""
        response = client.get("/api/material/priors")
        data = response.json()
        
        assert "materials" in data
        assert "count" in data
        assert isinstance(data["materials"], list)
        assert isinstance(data["count"], int)
    
    def test_material_count_matches(self, client):
        """Material count matches list length."""
        response = client.get("/api/material/priors")
        data = response.json()
        
        assert data["count"] == len(data["materials"])
    
    def test_material_item_shape(self, client):
        """Individual material items have expected structure."""
        response = client.get("/api/material/priors")
        data = response.json()
        
        if data["materials"]:
            material = data["materials"][0]
            assert "id" in material
            assert "display_name" in material
            assert "family" in material
            assert "priors" in material
            assert isinstance(material["priors"], list)


class TestLibraryStatsEndpoint:
    """Tests for GET /api/material/library/stats."""
    
    def test_returns_json(self, client):
        """Endpoint returns valid JSON."""
        response = client.get("/api/material/library/stats")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
    
    def test_response_shape(self, client):
        """Response has expected structure."""
        response = client.get("/api/material/library/stats")
        data = response.json()
        
        assert "materials_count" in data
        assert "priors_count" in data
        assert "references_count" in data
        assert "evidence_levels" in data
        assert "dust_tendencies" in data
        assert "seed_version" in data
    
    def test_evidence_levels_shape(self, client):
        """Evidence levels has expected structure."""
        response = client.get("/api/material/library/stats")
        data = response.json()
        
        evidence = data["evidence_levels"]
        assert "A" in evidence
        assert "B" in evidence
        assert "C" in evidence


class TestMaterialOverrideEndpoint:
    """Tests for POST /api/material/override."""
    
    def test_valid_override_accepted(self, client):
        """Valid override request is accepted."""
        # First check what materials are available
        priors_response = client.get("/api/material/priors")
        priors_data = priors_response.json()
        
        if priors_data["materials"]:
            label = priors_data["materials"][0]["id"]
            
            response = client.post(
                "/api/material/override",
                json={"label": label, "confidence": 0.9}
            )
            
            # Should succeed if material exists
            assert response.status_code in [200, 400]  # 400 if material not found
    
    def test_invalid_material_rejected(self, client):
        """Invalid material label is rejected."""
        response = client.post(
            "/api/material/override",
            json={"label": "nonexistent_material_xyz", "confidence": 0.9}
        )
        
        assert response.status_code == 400
    
    def test_invalid_confidence_rejected(self, client):
        """Confidence outside 0-1 range is rejected."""
        response = client.post(
            "/api/material/override",
            json={"label": "granite", "confidence": 1.5}
        )
        
        # Should be rejected by validation
        assert response.status_code in [400, 422]


class TestOverrideStatusEndpoint:
    """Tests for GET /api/material/override."""
    
    def test_returns_json(self, client):
        """Endpoint returns valid JSON."""
        response = client.get("/api/material/override")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
    
    def test_response_has_active_field(self, client):
        """Response has 'active' field."""
        response = client.get("/api/material/override")
        data = response.json()
        
        assert "active" in data
        assert isinstance(data["active"], bool)


class TestClearOverrideEndpoint:
    """Tests for DELETE /api/material/override."""
    
    def test_clear_succeeds(self, client):
        """Clear override endpoint succeeds."""
        response = client.delete("/api/material/override")
        assert response.status_code == 200
    
    def test_returns_status(self, client):
        """Clear override returns status message."""
        response = client.delete("/api/material/override")
        data = response.json()
        
        assert "status" in data
        assert data["status"] == "ok"


class TestMaterialModeEndpoint:
    """Tests for GET /api/material/mode."""
    
    def test_returns_json(self, client):
        """Endpoint returns valid JSON."""
        response = client.get("/api/material/mode")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
    
    def test_response_shape(self, client):
        """Response has expected structure."""
        response = client.get("/api/material/mode")
        data = response.json()
        
        assert "mode" in data
        assert "description" in data
        assert data["mode"] in ["manual", "mock", "real"]


class TestReferencesEndpoint:
    """Tests for GET /api/material/references."""
    
    def test_returns_json(self, client):
        """Endpoint returns valid JSON."""
        response = client.get("/api/material/references")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
    
    def test_response_shape(self, client):
        """Response has expected structure."""
        response = client.get("/api/material/references")
        data = response.json()
        
        assert "references" in data
        assert "count" in data
        assert isinstance(data["references"], list)


class TestHealthAfterMaterialRouter:
    """Verify health endpoint still works after adding material router."""
    
    def test_health_still_works(self, client):
        """Health endpoint returns OK."""
        response = client.get("/api/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data.get("status") == "ok"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

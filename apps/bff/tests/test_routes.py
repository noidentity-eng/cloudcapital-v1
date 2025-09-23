import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

class TestHealthEndpoint:
    def test_health_check(self):
        """Test health check endpoint"""
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json() == {"ok": True}

class TestJWKSEndpoint:
    @patch('app.auth.public_jwks')
    def test_jwks_endpoint(self, mock_public_jwks):
        """Test JWKS endpoint"""
        mock_jwks = {
            "keys": [{"kid": "test-key", "kty": "RSA", "use": "sig"}]
        }
        mock_public_jwks.return_value = mock_jwks
        
        response = client.get("/.well-known/jwks.json")
        assert response.status_code == 200
        assert response.json() == mock_jwks

class TestProtectedRoutes:
    def test_missing_authorization_header(self):
        """Test protected routes without authorization header"""
        response = client.get("/overview/basic", headers={"x-tenant-id": "test-tenant"})
        assert response.status_code == 401
        assert "Missing Authorization header" in response.json()["detail"]
    
    def test_missing_tenant_id_header(self):
        """Test protected routes without tenant ID header"""
        response = client.get("/overview/basic", headers={"Authorization": "Bearer test-token"})
        assert response.status_code == 400
        assert "Missing x-tenant-id header" in response.json()["detail"]
    
    @patch('app.main.validate_widget_jwt')
    @patch('app.main.call_provider')
    def test_valid_request(self, mock_call_provider, mock_validate_jwt):
        """Test protected route with valid request"""
        # Mock JWT validation
        mock_validate_jwt.return_value = {
            "sub": "test-user-123",
            "aud": "test-audience",
            "iss": "test-issuer"
        }
        
        # Mock provider response
        mock_call_provider.return_value = {
            "mtd": 1000.0,
            "forecast_eom": 1200.0,
            "mom_delta_pct": 5.2,
            "last_updated_utc": "2024-01-15T10:30:00Z"
        }
        
        response = client.get(
            "/overview/basic",
            headers={
                "Authorization": "Bearer valid-token",
                "x-tenant-id": "test-tenant"
            }
        )
        
        assert response.status_code == 200
        assert response.json()["mtd"] == 1000.0
        assert response.json()["forecast_eom"] == 1200.0
        
        # Verify provider was called with correct parameters
        mock_call_provider.assert_called_once()
        call_args = mock_call_provider.call_args
        assert call_args[1]["path"] == "/overview/basic"
        assert call_args[1]["headers"]["x-tenant-id"] == "test-tenant"
        assert call_args[1]["headers"]["Authorization"].startswith("Bearer ")
    
    @patch('app.main.validate_widget_jwt')
    @patch('app.main.call_provider')
    def test_refresh_parameter(self, mock_call_provider, mock_validate_jwt):
        """Test protected route with refresh parameter"""
        # Mock JWT validation
        mock_validate_jwt.return_value = {
            "sub": "test-user-123",
            "aud": "test-audience",
            "iss": "test-issuer"
        }
        
        # Mock provider response
        mock_call_provider.return_value = {"status": "success"}
        
        response = client.get(
            "/overview/basic?refresh=true",
            headers={
                "Authorization": "Bearer valid-token",
                "x-tenant-id": "test-tenant"
            }
        )
        
        assert response.status_code == 200
        
        # Verify provider was called with refresh timeout
        mock_call_provider.assert_called_once()
        call_args = mock_call_provider.call_args
        assert call_args[1]["timeout_ms"] == 1500  # Refresh timeout
    
    @patch('app.main.validate_widget_jwt')
    def test_invalid_jwt(self, mock_validate_jwt):
        """Test protected route with invalid JWT"""
        # Mock JWT validation failure
        from fastapi import HTTPException
        mock_validate_jwt.side_effect = HTTPException(status_code=401, detail="Invalid token")
        
        response = client.get(
            "/overview/basic",
            headers={
                "Authorization": "Bearer invalid-token",
                "x-tenant-id": "test-tenant"
            }
        )
        
        assert response.status_code == 401
        assert "Invalid token" in response.json()["detail"]
    
    @patch('app.main.validate_widget_jwt')
    @patch('app.main.call_provider')
    def test_provider_error(self, mock_call_provider, mock_validate_jwt):
        """Test protected route when provider returns error"""
        # Mock JWT validation
        mock_validate_jwt.return_value = {
            "sub": "test-user-123",
            "aud": "test-audience",
            "iss": "test-issuer"
        }
        
        # Mock provider error
        from fastapi import HTTPException
        mock_call_provider.side_effect = HTTPException(status_code=500, detail="Provider error")
        
        response = client.get(
            "/overview/basic",
            headers={
                "Authorization": "Bearer valid-token",
                "x-tenant-id": "test-tenant"
            }
        )
        
        assert response.status_code == 500
        assert "Provider error" in response.json()["detail"]

class TestAllProtectedRoutes:
    """Test all protected routes have the same behavior"""
    
    @pytest.mark.parametrize("route", [
        "/overview/basic",
        "/alerts/rolling", 
        "/costs/top-services",
        "/costs/hotspot",
        "/hygiene/quickwins"
    ])
    def test_all_routes_require_auth(self, route):
        """Test all protected routes require authentication"""
        response = client.get(route, headers={"x-tenant-id": "test-tenant"})
        assert response.status_code == 401
    
    @pytest.mark.parametrize("route", [
        "/overview/basic",
        "/alerts/rolling",
        "/costs/top-services", 
        "/costs/hotspot",
        "/hygiene/quickwins"
    ])
    def test_all_routes_require_tenant_id(self, route):
        """Test all protected routes require tenant ID"""
        response = client.get(route, headers={"Authorization": "Bearer test-token"})
        assert response.status_code == 400

import pytest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException
from app.auth_inbound import validate_widget_jwt, JWKSCache
from app.config import settings

class TestJWKSCache:
    def test_get_jwks_caching(self):
        """Test JWKS caching behavior"""
        cache = JWKSCache()
        
        # Mock the HTTP client
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "keys": [{"kid": "test-key", "kty": "RSA", "use": "sig"}]
        }
        mock_response.raise_for_status.return_value = None
        
        with patch.object(cache._client, 'get', return_value=mock_response) as mock_get:
            # First call should fetch from Cognito
            jwks1 = cache.get_jwks()
            assert mock_get.call_count == 1
            assert jwks1["keys"][0]["kid"] == "test-key"
            
            # Second call should use cache
            jwks2 = cache.get_jwks()
            assert mock_get.call_count == 1  # Still 1, not 2
            assert jwks2["keys"][0]["kid"] == "test-key"

class TestValidateWidgetJWT:
    def test_missing_authorization_header(self):
        """Test validation with missing authorization header"""
        with pytest.raises(HTTPException) as exc_info:
            validate_widget_jwt("")
        assert exc_info.value.status_code == 401
        assert "Missing Authorization header" in str(exc_info.value.detail)
    
    def test_invalid_authorization_format(self):
        """Test validation with invalid authorization format"""
        with pytest.raises(HTTPException) as exc_info:
            validate_widget_jwt("InvalidFormat token")
        assert exc_info.value.status_code == 401
        assert "Invalid Authorization header format" in str(exc_info.value.detail)
    
    def test_missing_token(self):
        """Test validation with missing token"""
        with pytest.raises(HTTPException) as exc_info:
            validate_widget_jwt("Bearer ")
        assert exc_info.value.status_code == 401
        assert "Missing JWT token" in str(exc_info.value.detail)
    
    @patch('app.auth_inbound.jwks_cache')
    @patch('jwt.decode')
    def test_valid_jwt(self, mock_jwt_decode, mock_jwks_cache):
        """Test validation with valid JWT"""
        # Mock JWKS response
        mock_jwks_cache.get_jwks.return_value = {
            "keys": [{"kid": "test-key", "kty": "RSA", "use": "sig"}]
        }
        
        # Mock JWT decode
        mock_claims = {
            "sub": "test-user-123",
            "aud": settings.COGNITO_AUDIENCE,
            "iss": settings.cognito_iss,
            "token_use": "id",
            "exp": 9999999999,
            "iat": 1000000000,
            "nbf": 1000000000
        }
        mock_jwt_decode.return_value = mock_claims
        
        # Mock get_unverified_header
        with patch('jwt.get_unverified_header', return_value={"kid": "test-key"}):
            # Mock RSAAlgorithm.from_jwk
            with patch('jwt.algorithms.RSAAlgorithm.from_jwk', return_value="mock-key"):
                result = validate_widget_jwt("Bearer valid-token")
                
                assert result["sub"] == "test-user-123"
                assert result["aud"] == settings.COGNITO_AUDIENCE
                assert result["iss"] == settings.cognito_iss
    
    @patch('app.auth_inbound.jwks_cache')
    def test_invalid_token_use(self, mock_jwks_cache):
        """Test validation with invalid token_use for ID tokens"""
        # Mock JWKS response
        mock_jwks_cache.get_jwks.return_value = {
            "keys": [{"kid": "test-key", "kty": "RSA", "use": "sig"}]
        }
        
        # Mock JWT decode with access token
        mock_claims = {
            "sub": "test-user-123",
            "aud": settings.COGNITO_AUDIENCE,
            "iss": settings.cognito_iss,
            "token_use": "access",  # Wrong token type
            "exp": 9999999999,
            "iat": 1000000000,
            "nbf": 1000000000
        }
        
        with patch('jwt.get_unverified_header', return_value={"kid": "test-key"}):
            with patch('jwt.algorithms.RSAAlgorithm.from_jwk', return_value="mock-key"):
                with patch('jwt.decode', return_value=mock_claims):
                    with pytest.raises(HTTPException) as exc_info:
                        validate_widget_jwt("Bearer access-token")
                    assert exc_info.value.status_code == 401
                    assert "Invalid token type" in str(exc_info.value.detail)
    
    @patch('app.auth_inbound.jwks_cache')
    def test_missing_sub_claim(self, mock_jwks_cache):
        """Test validation with missing sub claim"""
        # Mock JWKS response
        mock_jwks_cache.get_jwks.return_value = {
            "keys": [{"kid": "test-key", "kty": "RSA", "use": "sig"}]
        }
        
        # Mock JWT decode without sub
        mock_claims = {
            "aud": settings.COGNITO_AUDIENCE,
            "iss": settings.cognito_iss,
            "token_use": "id",
            "exp": 9999999999,
            "iat": 1000000000,
            "nbf": 1000000000
        }
        
        with patch('jwt.get_unverified_header', return_value={"kid": "test-key"}):
            with patch('jwt.algorithms.RSAAlgorithm.from_jwk', return_value="mock-key"):
                with patch('jwt.decode', return_value=mock_claims):
                    with pytest.raises(HTTPException) as exc_info:
                        validate_widget_jwt("Bearer no-sub-token")
                    assert exc_info.value.status_code == 401
                    assert "JWT missing subject claim" in str(exc_info.value.detail)

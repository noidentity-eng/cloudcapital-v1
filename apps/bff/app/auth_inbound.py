import time
import threading
from typing import Dict, Any, Optional
import httpx
import jwt
from fastapi import HTTPException, status
import structlog
from .config import settings

logger = structlog.get_logger()

class JWKSCache:
    """Thread-safe JWKS cache with 10-minute TTL"""
    
    def __init__(self):
        self._cache: Optional[Dict[str, Any]] = None
        self._cache_time: float = 0
        self._cache_ttl: int = 600  # 10 minutes
        self._lock = threading.Lock()
        self._client = httpx.Client(timeout=10.0)
    
    def get_jwks(self) -> Dict[str, Any]:
        """Get JWKS from cache or fetch from Cognito"""
        with self._lock:
            now = time.time()
            
            # Return cached JWKS if still valid
            if self._cache and (now - self._cache_time) < self._cache_ttl:
                return self._cache
            
            # Fetch fresh JWKS
            try:
                logger.info("Fetching JWKS from Cognito", url=settings.cognito_jwks_url)
                response = self._client.get(settings.cognito_jwks_url)
                response.raise_for_status()
                self._cache = response.json()
                self._cache_time = now
                logger.info("JWKS cache updated", keys_count=len(self._cache.get("keys", [])))
                return self._cache
                
            except httpx.RequestError as e:
                logger.error("Failed to fetch JWKS", error=str(e))
                if self._cache:
                    logger.warn("Using stale JWKS cache")
                    return self._cache
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Unable to fetch JWKS for token validation"
                )
            except Exception as e:
                logger.error("Unexpected error fetching JWKS", error=str(e))
                if self._cache:
                    logger.warn("Using stale JWKS cache")
                    return self._cache
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="JWKS validation error"
                )

# Global JWKS cache instance
jwks_cache = JWKSCache()

def validate_widget_jwt(authorization_header: str) -> Dict[str, Any]:
    """
    Validate incoming widget JWT token from Cognito
    
    Args:
        authorization_header: Authorization header value (Bearer <token>)
        
    Returns:
        Decoded JWT claims
        
    Raises:
        HTTPException: 401 for invalid/missing token, 403 for invalid claims
    """
    if not authorization_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header"
        )
    
    # Extract token from Bearer header
    if not authorization_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header format"
        )
    
    token = authorization_header[7:]  # Remove "Bearer " prefix
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing JWT token"
        )
    
    try:
        # Get JWKS for token validation
        jwks = jwks_cache.get_jwks()
        
        # Decode JWT header to get key ID
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")
        
        if not kid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="JWT missing key ID"
            )
        
        # Find the correct key in JWKS
        public_key = None
        for key in jwks.get("keys", []):
            if key.get("kid") == kid:
                public_key = jwt.algorithms.RSAAlgorithm.from_jwk(key)
                break
        
        if not public_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="JWT key not found in JWKS"
            )
        
        # Validate JWT with strict claims
        now = time.time()
        claims = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            audience=settings.COGNITO_AUDIENCE,
            issuer=settings.cognito_iss,
            options={
                "verify_signature": True,
                "verify_exp": True,
                "verify_nbf": True,
                "verify_iat": True,
                "verify_aud": True,
                "verify_iss": True,
                "require_exp": True,
                "require_nbf": True,
                "require_iat": True,
                "require_aud": True,
                "require_iss": True,
            },
            leeway=settings.COGNITO_CLOCK_SKEW_S
        )
        
        # Additional validation for ID tokens
        if settings.COGNITO_TOKEN_TYPE == "id":
            if claims.get("token_use") != "id":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token type, expected ID token"
                )
        
        # Ensure required claims are present
        if not claims.get("sub"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="JWT missing subject claim"
            )
        
        # Log successful validation
        logger.info(
            "JWT validation successful",
            sub=claims.get("sub"),
            token_use=claims.get("token_use"),
            aud=claims.get("aud"),
            iss=claims.get("iss")
        )
        
        return claims
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="JWT token has expired"
        )
    except jwt.InvalidTokenError as e:
        logger.warn("Invalid JWT token", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid JWT token"
        )
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error("Unexpected JWT validation error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token validation failed"
        )

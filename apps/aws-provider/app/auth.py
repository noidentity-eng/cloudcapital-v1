"""Authentication utilities for JWT-protected endpoints."""

from typing import Dict, Optional
from fastapi import HTTPException, Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import structlog

from .core.security import JWTValidator
from .config import settings

logger = structlog.get_logger()
security = HTTPBearer()

# Global JWT validator instance
jwt_validator: Optional[JWTValidator] = None


def get_jwt_validator() -> JWTValidator:
    """Get or create JWT validator instance."""
    global jwt_validator
    if jwt_validator is None:
        if not settings.JWT_JWKS_URL:
            raise HTTPException(
                status_code=500,
                detail="JWT validation not configured: JWT_JWKS_URL not set"
            )
        jwt_validator = JWTValidator(
            jwks_url=settings.JWT_JWKS_URL,
            audience=settings.JWT_AUDIENCE,
            issuer=settings.JWT_ISSUER
        )
    return jwt_validator


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> Dict[str, any]:
    """
    Validate JWT token and return user information.
    
    This function validates the JWT token from the Authorization header
    and returns the decoded user information.
    """
    try:
        validator = get_jwt_validator()
        token = credentials.credentials
        
        # Validate the JWT token
        payload = validator.validate_token(token)
        
        # Extract user information from the token
        user_info = {
            "sub": payload.get("sub"),
            "tenant_id": payload.get("tenant_id"),
            "aud": payload.get("aud"),
            "iss": payload.get("iss"),
            "exp": payload.get("exp"),
            "iat": payload.get("iat")
        }
        
        logger.info("User authenticated successfully", 
                   user_id=user_info.get("sub"),
                   tenant_id=user_info.get("tenant_id"))
        
        return user_info
        
    except Exception as e:
        logger.error("Authentication failed", error=str(e))
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication credentials"
        )


async def get_current_user_optional(
    authorization: Optional[str] = Header(None)
) -> Optional[Dict[str, any]]:
    """
    Optional JWT validation - returns user info if token is valid, None otherwise.
    """
    if not authorization or not authorization.startswith("Bearer "):
        return None
    
    try:
        token = authorization.split(" ")[1]
        validator = get_jwt_validator()
        payload = validator.validate_token(token)
        
        return {
            "sub": payload.get("sub"),
            "tenant_id": payload.get("tenant_id"),
            "aud": payload.get("aud"),
            "iss": payload.get("iss"),
            "exp": payload.get("exp"),
            "iat": payload.get("iat")
        }
    except Exception:
        return None

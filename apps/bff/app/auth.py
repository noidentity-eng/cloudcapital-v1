import jwt
import json
from datetime import datetime, timedelta
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from .config import settings

def mint_provider_jwt(sub: str, tenant_id: str) -> str:
    """Mint RS256 JWT for provider authentication"""
    now = datetime.utcnow()
    
    payload = {
        "iss": settings.JWT_ISS,
        "aud": settings.PROVIDER_AUD,
        "sub": sub,
        "tenant_id": tenant_id,
        "exp": now + timedelta(minutes=5),
        "iat": now,
        "jti": f"bff_{tenant_id}_{int(now.timestamp())}"
    }
    
    headers = {
        "kid": settings.JWT_KID,
        "alg": "RS256"
    }
    
    return jwt.encode(
        payload,
        settings.private_key,
        algorithm="RS256",
        headers=headers
    )

def public_jwks() -> dict:
    """Load JWKS from static file"""
    try:
        import os
        jwks_path = os.path.join(os.path.dirname(__file__), "jwks.json")
        with open(jwks_path, "r") as f:
            return json.load(f)
    except Exception as e:
        raise ValueError(f"Failed to load JWKS: {e}")
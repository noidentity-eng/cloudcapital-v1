from fastapi import Depends, HTTPException, status, Header
from jose import jwt
import httpx, json, time
from .config import settings
from .cache import r

JWKS_URL = f"https://cognito-idp.{settings.COGNITO_REGION}.amazonaws.com/{settings.COGNITO_USER_POOL_ID}/.well-known/jwks.json"

def get_jwks():
    key = "jwks"
    data = r.get(key)
    if data: return json.loads(data)
    resp = httpx.get(JWKS_URL, timeout=10)
    resp.raise_for_status()
    jwks = resp.json()
    r.setex(key, settings.JWKS_TTL, json.dumps(jwks))
    return jwks

def verify_token(auth: str = Header(..., alias="Authorization")):
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = auth.split(" ",1)[1]
    jwks = get_jwks()
    headers = jwt.get_unverified_header(token)
    kid = headers.get("kid")
    key = next((k for k in jwks["keys"] if k["kid"] == kid), None)
    if not key:
        r.delete("jwks")  # force refresh next time
        raise HTTPException(status_code=401, detail="Invalid token key")

    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=[key.get("alg","RS256")],
            audience=settings.COGNITO_APP_CLIENT_ID,
            issuer=f"https://cognito-idp.{settings.COGNITO_REGION}.amazonaws.com/{settings.COGNITO_USER_POOL_ID}",
            options={"verify_at_hash": False},
        )
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token invalid: {str(e)}")

    # simple device/session enforcement hook can live here later
    return claims
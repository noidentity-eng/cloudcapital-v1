from fastapi import APIRouter, Request, HTTPException
import httpx
from app.settings import settings

router = APIRouter(prefix="/tenants", tags=["tenants"])

def _client():
    headers = {}
    if settings.PROVIDER_HOST_HEADER:
        headers["Host"] = settings.PROVIDER_HOST_HEADER   # SNI until DNS moves
    return httpx.AsyncClient(http2=True, verify=False, headers=headers, timeout=12)

async def _fwd_json(method: str, url: str, auth: str, params: dict | None = None):
    async with _client() as c:
        r = await c.request(method, url, headers={"Authorization": auth}, params=params)
        r.raise_for_status()
        return r.json()

@router.post("/{tenant_id}/external-id")
async def create_external_id(tenant_id: str, request: Request, aws_account_id: str | None = None, role_arn: str | None = None):
    auth = request.headers.get("authorization")
    if not auth: raise HTTPException(status_code=401, detail="missing auth")
    if not settings.PROVIDER_BASE_URL:
        raise HTTPException(status_code=500, detail="PROVIDER_BASE_URL not set")
    url = f"{settings.PROVIDER_BASE_URL}/tenants/{tenant_id}/external-id"
    params = {}
    if aws_account_id: params["aws_account_id"] = aws_account_id
    if role_arn: params["role_arn"] = role_arn
    return await _fwd_json("POST", url, auth, params)

@router.post("/{tenant_id}/external-id/rotate")
async def rotate_external_id(tenant_id: str, request: Request):
    auth = request.headers.get("authorization")
    if not auth: raise HTTPException(status_code=401, detail="missing auth")
    if not settings.PROVIDER_BASE_URL:
        raise HTTPException(status_code=500, detail="PROVIDER_BASE_URL not set")
    url = f"{settings.PROVIDER_BASE_URL}/tenants/{tenant_id}/rotate-external-id"
    return await _fwd_json("POST", url, auth)

@router.get("/{tenant_id}")
async def get_tenant(tenant_id: str, request: Request):
    auth = request.headers.get("authorization")
    if not auth: raise HTTPException(status_code=401, detail="missing auth")
    if not settings.PROVIDER_BASE_URL:
        raise HTTPException(status_code=500, detail="PROVIDER_BASE_URL not set")
    url = f"{settings.PROVIDER_BASE_URL}/tenants/{tenant_id}"
    return await _fwd_json("GET", url, auth)

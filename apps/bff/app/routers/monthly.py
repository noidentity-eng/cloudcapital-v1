from fastapi import APIRouter, Depends, HTTPException
import json
from ..auth import verify_token
from ..tenants_dal import tenant_id_from_claims, get_entitlements
from ..models import ApiResponse, Entitlements
from ..providers import provider_get
from ..config import settings

router = APIRouter(prefix="/monthly")

def require_premium(ent):
    if not (ent["trial_active"] or ent["plan"] in ("premium","enterprise")):
        raise HTTPException(status_code=403, detail="UPGRADE_REQUIRED")

@router.get("/top-services", response_model=ApiResponse)
def top_services(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims)
    ent = get_entitlements(tenant_id); require_premium(ent)
    payload = json.loads(provider_get("monthly", tenant_id, "/monthly/top-services", settings.PROVIDER_TTL_MONTHLY))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))

@router.get("/accounts", response_model=ApiResponse)
def accounts(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims)
    ent = get_entitlements(tenant_id); require_premium(ent)
    payload = json.loads(provider_get("monthly", tenant_id, "/monthly/accounts", settings.PROVIDER_TTL_MONTHLY))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))

@router.get("/coverage", response_model=ApiResponse)
def coverage(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims)
    ent = get_entitlements(tenant_id); require_premium(ent)
    payload = json.loads(provider_get("monthly", tenant_id, "/monthly/coverage", settings.PROVIDER_TTL_MONTHLY))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))

@router.get("/credits", response_model=ApiResponse)
def credits(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims)
    ent = get_entitlements(tenant_id); require_premium(ent)
    payload = json.loads(provider_get("monthly", tenant_id, "/monthly/credits", settings.PROVIDER_TTL_MONTHLY))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))











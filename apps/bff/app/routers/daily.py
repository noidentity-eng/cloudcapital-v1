from fastapi import APIRouter, Depends, HTTPException
import json
from ..auth import verify_token
from ..tenants_dal import tenant_id_from_claims, get_entitlements
from ..models import ApiResponse, Entitlements
from ..providers import provider_get
from ..config import settings

router = APIRouter(prefix="/daily")

def require_premium(ent):
    if not (ent["trial_active"] or ent["plan"] in ("premium","enterprise")):
        raise HTTPException(status_code=403, detail="UPGRADE_REQUIRED")

@router.get("/anomalies", response_model=ApiResponse)
def anomalies(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims); ent = get_entitlements(tenant_id); require_premium(ent)
    payload = json.loads(provider_get("daily", tenant_id, "/daily/anomalies", settings.PROVIDER_TTL_DAILY))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))

@router.get("/data-transfer", response_model=ApiResponse)
def data_transfer(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims); ent = get_entitlements(tenant_id); require_premium(ent)
    payload = json.loads(provider_get("daily", tenant_id, "/daily/data-transfer", settings.PROVIDER_TTL_DAILY))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))

@router.get("/first-time-charges", response_model=ApiResponse)
def first_time(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims); ent = get_entitlements(tenant_id); require_premium(ent)
    payload = json.loads(provider_get("daily", tenant_id, "/daily/first-time-charges", settings.PROVIDER_TTL_DAILY))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))











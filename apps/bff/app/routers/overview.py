from fastapi import APIRouter, Depends
import json
from ..auth import verify_token
from ..tenants_dal import tenant_id_from_claims, get_entitlements
from ..models import ApiResponse, Entitlements
from ..providers import provider_get
from ..config import settings

router = APIRouter()

@router.get("/overview/basic", response_model=ApiResponse)
def basic(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims)
    ent = get_entitlements(tenant_id)
    payload = json.loads(provider_get("basic", tenant_id, "/overview/basic", settings.PROVIDER_TTL_BASIC))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))
from fastapi import APIRouter, Depends
import json
from ..auth import verify_token
from ..tenants_dal import tenant_id_from_claims, get_entitlements
from ..models import ApiResponse, Entitlements
from ..providers import provider_get
from ..config import settings

router = APIRouter(prefix="/notifications")

@router.get("/budgets", response_model=ApiResponse)
def budgets(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims)
    ent = get_entitlements(tenant_id)
    payload = json.loads(provider_get("notif", tenant_id, "/notifications/budgets", settings.PROVIDER_TTL_NOTIFS))
    return ApiResponse(data=payload, meta=payload.get("meta"), entitlements=Entitlements(**ent))











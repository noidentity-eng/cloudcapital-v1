from fastapi import APIRouter, Depends
from ..auth import verify_token
from ..tenants_dal import tenant_id_from_claims, ensure_trial_subscription, get_entitlements
from ..models import ApiResponse, Entitlements

router = APIRouter()

@router.get("/me", response_model=ApiResponse)
def me(claims=Depends(verify_token)):
    tenant_id = tenant_id_from_claims(claims)
    ensure_trial_subscription(tenant_id, claims["sub"])
    ent = get_entitlements(tenant_id)
    profile = {
        "user_id": claims["sub"],
        "email": claims.get("email"),
        "tenant_id": tenant_id,
    }
    return ApiResponse(data=profile, entitlements=Entitlements(**ent))
from fastapi import APIRouter, Request, HTTPException
import httpx
from app.settings import settings

router = APIRouter(tags=["snapshot"])

def _client():
    headers = {}
    if settings.PROVIDER_HOST_HEADER:
        headers["Host"] = settings.PROVIDER_HOST_HEADER
    return httpx.AsyncClient(http2=True, verify=False, headers=headers, timeout=15)

async def _get_json(c, path, auth, tenant_id):
    headers = {"Authorization": auth, "x-tenant-id": tenant_id}
    r = await c.get(path, headers=headers)
    r.raise_for_status()
    return r.json()

@router.get("/snapshot/{tenant_id}")
async def snapshot(tenant_id: str, request: Request, aws_account_id: str, role_arn: str):
    auth = request.headers.get("authorization")
    if not auth: raise HTTPException(status_code=401, detail="missing auth")
    if not settings.PROVIDER_BASE_URL:
        raise HTTPException(status_code=500, detail="PROVIDER_BASE_URL not set")

    async with _client() as c:
        create_url = f"{settings.PROVIDER_BASE_URL}/tenants/{tenant_id}/external-id"
        ext_resp = await c.post(create_url, params={"aws_account_id": aws_account_id, "role_arn": role_arn},
                                headers={"Authorization": auth})
        ext_resp.raise_for_status()
        ext_block = ext_resp.json()

        base = "http://localhost:8080"  # same service; call local paths
        try:
            overview_basic  = await _get_json(c, f"{base}/overview/basic", auth, tenant_id)
        except Exception:
            overview_basic = {"status":"unavailable","data":{}}
        
        try:
            monthly_summary = await _get_json(c, f"{base}/monthly/summary", auth, tenant_id)
        except Exception:
            monthly_summary = {"status":"unavailable","data":{}}
        
        try:
            daily_summary   = await _get_json(c, f"{base}/daily/summary", auth, tenant_id)
        except Exception:
            daily_summary = {"status":"unavailable","data":{}}
        
        try:
            notifications = await _get_json(c, f"{base}/notifications/budgets", auth, tenant_id)
        except Exception:
            notifications = {"status":"unavailable","items":[]}

    return {
        "tenant": {
            "tenant_id": tenant_id,
            "aws_account_id": aws_account_id,
            "role_arn": role_arn,
            "external_id_masked": ext_block.get("external_id_masked"),
            "trust_policy_snippet": ext_block.get("trust_policy_snippet") or ext_block.get("trust_policy_snippet_template")
        },
        "data": {
            "overview_basic":  overview_basic,
            "monthly_summary": monthly_summary,
            "daily_summary":   daily_summary,
            "notifications":   notifications
        },
        "eventbridge": {
            "bus_arn": settings.EVENTBRIDGE_BUS_ARN
        }
    }

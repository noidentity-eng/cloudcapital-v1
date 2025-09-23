import httpx, time, hashlib
from .config import settings
from .cache import r

client = httpx.Client(timeout=20)

def cache_key(kind: str, tenant_id: str, path: str, qs: str=""):
    h = hashlib.sha256((tenant_id+path+qs).encode()).hexdigest()[:16]
    return f"prov:{kind}:{tenant_id}:{h}"

def provider_get(kind: str, tenant_id: str, path: str, ttl: int, params: dict | None = None):
    key = cache_key(kind, tenant_id, path, str(params or {}))
    hit = r.get(key)
    if hit: return hit
    url = f"{settings.AWS_PROVIDER_URL}{path}"
    resp = client.get(url, params=params, headers={"X-Tenant-Id": tenant_id})
    resp.raise_for_status()
    r.setex(key, ttl, resp.text)
    return resp.text











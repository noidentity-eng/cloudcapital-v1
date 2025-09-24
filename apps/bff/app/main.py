import time
import logging
import asyncio
from typing import Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Header, Query, Request, Depends
from fastapi.responses import JSONResponse
import structlog
from .config import settings
from .settings import settings as tenant_settings
from .auth import mint_provider_jwt, public_jwks
from .auth_inbound import validate_widget_jwt
from .provider_client import call_provider

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

app = FastAPI(
    title="CloudCapital BFF",
    description="Backend for Frontend - CloudCapital Widget",
    version="1.0.0"
)

# Startup diagnostics
@app.on_event("startup")
async def startup_event():
    """Log startup configuration"""
    logger.info(
        "BFF startup",
        auth_required=settings.AUTH_REQUIRED,
        cognito_pool=settings.COGNITO_USER_POOL_ID,
        version=settings.APP_VERSION,
        provider_base=str(settings.PROVIDER_BASE_URL),
        bff_env=settings.BFF_ENV
    )

# Soft validation at startup; warn loudly if misconfigured
@app.on_event("startup")
async def _startup_validate():
    if not tenant_settings.PROVIDER_BASE_URL:
        logger.error("BFF misconfig: PROVIDER_BASE_URL is not set. "
                    "Set it in ECS task env or .env.test. Service will run but pass-through/snapshot will fail.")
    if not tenant_settings.EVENTBRIDGE_BUS_ARN:
        logger.warning("EVENTBRIDGE_BUS_ARN not set (only affects /snapshot metadata).")

@app.get("/healthz")
async def health_check():
    """Health check endpoint"""
    return {"ok": True}

@app.get("/.well-known/jwks.json")
async def get_jwks():
    """JWKS endpoint for JWT validation"""
    return public_jwks()

@app.get("/diag/build")
async def get_build_info():
    """Get build/version information"""
    return {"version": settings.APP_VERSION}

@app.get("/diag/config")
async def get_config_info():
    """Get safe configuration subset"""
    return {
        "auth_required": settings.AUTH_REQUIRED,
        "provider_base": str(settings.PROVIDER_BASE_URL),
        "aud": settings.PROVIDER_AUD,
        "bff_env": settings.BFF_ENV
    }

# Routers (make sure these imports come AFTER settings so they can import it)
from .routers import tenants as tenants_router
from .routers import snapshot as snapshot_router
app.include_router(tenants_router.router)
app.include_router(snapshot_router.router)

@app.get("/diag/jwks")
async def get_jwks_diag():
    """Get JWKS key IDs for quick checks"""
    jwks_data = public_jwks()
    return {
        "keys": [key.get("kid") for key in jwks_data.get("keys", [])]
    }

async def require_auth(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    """Dependency to require authentication for protected routes"""
    if not settings.AUTH_REQUIRED:
        # Return mock claims for testing
        return {"sub": "test-user", "email": "test@example.com"}
    
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Missing Authorization header"
        )
    
    return validate_widget_jwt(authorization)

async def proxy_route(
    request: Request,
    path: str,
    claims: Dict[str, Any] = Depends(require_auth),
    x_tenant_id: Optional[str] = Header(None),
    refresh: bool = Query(False),
    request_body: Optional[Dict[str, Any]] = None,
    **query_params
) -> Dict[str, Any]:
    """Common proxy logic for all business routes"""
    start_time = time.time()
    
    # Validate tenant_id header
    if not x_tenant_id:
        logger.error("Missing x-tenant-id header", route=path)
        raise HTTPException(status_code=400, detail="Missing x-tenant-id header")
    
    # Get user sub from validated claims
    user_sub = claims.get("sub")
    if not user_sub:
        logger.error("Missing sub in JWT claims", route=path)
        raise HTTPException(status_code=401, detail="Invalid JWT claims")
    
    # Determine timeout
    timeout_ms = 1500 if refresh else settings.PROVIDER_TIMEOUT_MS
    
    # Mint JWT for provider
    jwt_token = mint_provider_jwt(sub=user_sub, tenant_id=x_tenant_id)
    
    # Prepare headers
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "x-tenant-id": x_tenant_id,
        "Content-Type": "application/json"
    }
    
    # Add request ID for tracing
    if hasattr(request.state, "request_id"):
        headers["x-request-id"] = request.state.request_id
    
    try:
        # Get request body for POST requests
        request_body = None
        if request.method.upper() == "POST":
            try:
                request_body = await request.json()
            except Exception:
                request_body = {}
        
        # Call provider
        response = await call_provider(
            path=path,
            params=dict(request.query_params),
            headers=headers,
            timeout_ms=timeout_ms,
            method=request.method,
            body=request_body
        )
        
        # Log successful request
        latency_ms = int((time.time() - start_time) * 1000)
        logger.info(
            "Provider request successful",
            tenant_id=x_tenant_id,
            user_sub=user_sub,
            route=path,
            latency_ms=latency_ms,
            status=response.get("status", "unknown"),
            cache_status=response.get("cacheStatus", "unknown")
        )
        
        return response
        
    except HTTPException as e:
        # Log and re-raise HTTP exceptions (401, 403, 429, etc.)
        latency_ms = int((time.time() - start_time) * 1000)
        logger.error(
            "Provider request failed",
            tenant_id=x_tenant_id,
            user_sub=user_sub,
            route=path,
            latency_ms=latency_ms,
            status_code=e.status_code,
            detail=e.detail
        )
        raise e
        
    except Exception as e:
        # Log unexpected errors
        latency_ms = int((time.time() - start_time) * 1000)
        logger.error(
            "Provider request error",
            tenant_id=x_tenant_id,
            user_sub=user_sub,
            route=path,
            latency_ms=latency_ms,
            error=str(e)
        )
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/overview/basic")
async def get_overview_basic(
    request: Request,
    claims: Dict[str, Any] = Depends(require_auth),
    x_tenant_id: Optional[str] = Header(None),
    refresh: bool = Query(False)
):
    """Get basic overview data"""
    return await proxy_route(request, "/overview/basic", claims, x_tenant_id, refresh)

@app.get("/alerts/rolling")
async def get_alerts_rolling(
    request: Request,
    claims: Dict[str, Any] = Depends(require_auth),
    x_tenant_id: Optional[str] = Header(None),
    refresh: bool = Query(False)
):
    """Get rolling alerts"""
    return await proxy_route(request, "/alerts/rolling", claims, x_tenant_id, refresh)

@app.get("/costs/top-services")
async def get_costs_top_services(
    request: Request,
    claims: Dict[str, Any] = Depends(require_auth),
    x_tenant_id: Optional[str] = Header(None),
    limit: int = Query(3),
    refresh: bool = Query(False)
):
    """Get top services by cost"""
    return await proxy_route(request, "/costs/top-services", claims, x_tenant_id, refresh, limit=limit)

@app.get("/costs/hotspot")
async def get_costs_hotspot(
    request: Request,
    claims: Dict[str, Any] = Depends(require_auth),
    x_tenant_id: Optional[str] = Header(None),
    refresh: bool = Query(False)
):
    """Get cost hotspot analysis"""
    return await proxy_route(request, "/costs/hotspot", claims, x_tenant_id, refresh)

@app.get("/hygiene/quickwins")
async def get_hygiene_quickwins(
    request: Request,
    claims: Dict[str, Any] = Depends(require_auth),
    x_tenant_id: Optional[str] = Header(None),
    refresh: bool = Query(False)
):
    """Get hygiene quick wins"""
    return await proxy_route(request, "/hygiene/quickwins", claims, x_tenant_id, refresh)

# Tenant External ID Management Routes are now handled by the tenants router

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        log_level=settings.LOG_LEVEL.lower(),
        reload=settings.BFF_ENV == "test"
    )
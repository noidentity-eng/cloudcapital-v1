import structlog
import boto3
import os
from fastapi import FastAPI
from .config import settings
from .routers import basic, monthly, daily, notifications, tenants, tenant_costs
from . import debug_api
from .debug_api import router as debug_router
from .core.security import argon2_hasher, sts_session_cache, JWTValidator, TenantAllowlist
from .core.async_recompute import CacheManager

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

# Create FastAPI app
app = FastAPI(
    title="CloudCapital AWS Provider",
    description="AWS Cost Explorer integration for CloudCapital",
    version="0.2.0"
)

# Include routers with /provider prefix for ALB path-based routing
app.include_router(basic.router, prefix="/provider", tags=["basic"])
app.include_router(monthly.router, prefix="/provider", tags=["monthly"])
app.include_router(daily.router, prefix="/provider", tags=["daily"])
app.include_router(notifications.router, prefix="/provider", tags=["notifications"])
app.include_router(tenants.router)
app.include_router(tenant_costs.router, prefix="/provider", tags=["tenant-costs"])
# Conditionally mount debug router
if os.getenv("DEBUG_MODE", "false").lower() == "true":
    app.include_router(debug_router, prefix="/provider", tags=["debug"])

# Optional: middleware to stash decoded JWT claims for /_debug/whoami
@app.middleware("http")
async def capture_claims(request, call_next):
    # if your existing auth already decoded claims, attach them
    # e.g., request.state.jwt_claims = {...}
    return await call_next(request)


@app.get("/healthz")
async def health_check():
    """
    Health check endpoint
    """
    return {"status": "healthy", "service": "aws-provider"}

@app.get("/provider/healthz")
async def provider_health_check():
    """
    Provider health check endpoint for ALB path-based routing
    """
    return {"status": "healthy", "service": "aws-provider"}


@app.on_event("startup")
async def startup_event():
    """Initialize global components on startup."""
    try:
        # Initialize DynamoDB client
        ddb_client = boto3.client('dynamodb', region_name=settings.AWS_REGION)
        
        # Initialize global components
        global jwt_validator, tenant_allowlist, cache_manager
        
        if settings.JWT_JWKS_URL:
            jwt_validator = JWTValidator(
                jwks_url=settings.JWT_JWKS_URL,
                audience=settings.JWT_AUDIENCE,
                issuer=settings.JWT_ISSUER
            )
        
        tenant_allowlist = TenantAllowlist(
            ddb_client=ddb_client,
            table_name=settings.DDB_TABLE_TENANTS
        )
        
        cache_manager = CacheManager(
            ddb_client=ddb_client,
            cached_cost_table=settings.DDB_TABLE_CACHED_COST
        )
        
        # Log startup info for debugging
        sts = boto3.client('sts')
        try:
            caller_identity = sts.get_caller_identity()
            account = caller_identity.get('Account', 'unknown')
            role = caller_identity.get('Arn', 'unknown')
        except:
            account = 'unknown'
            role = 'unknown'
        
        logger.info("BOOT",
                   table=settings.DDB_TABLE_TENANTS,
                   region=settings.AWS_REGION,
                   account=account,
                   role=role)
        
        logger.info("AWS Provider started successfully", 
                   version="0.2.0",
                   env=settings.PROVIDER_ENV,
                   region=settings.AWS_REGION)
        
    except Exception as e:
        logger.error("Failed to initialize AWS Provider", error=str(e))
        raise

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("CloudCapital AWS Provider shutting down")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        log_level=settings.LOG_LEVEL.lower(),
        reload=settings.PROVIDER_ENV == "test"
    )




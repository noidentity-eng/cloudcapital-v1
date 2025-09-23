from fastapi import APIRouter, Depends, HTTPException, Header
from typing import Optional
from ..auth import get_user_from_token
from ..ddb import DynamoDBClient
from ..sessions import SessionManager
from ..cache import CacheClient
from ..models import Entitlements
import structlog

logger = structlog.get_logger()
router = APIRouter()
ddb = DynamoDBClient()
cache = CacheClient()
session_manager = SessionManager(ddb, cache)


def get_current_user(
    authorization: Optional[str] = Header(None),
    x_device_id: Optional[str] = Header(None),
    x_session_id: Optional[str] = Header(None)
):
    """
    Get current authenticated user
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")
    
    token = authorization[7:]  # Remove "Bearer " prefix
    
    # Verify JWT token
    user_data = get_user_from_token(token)
    if not user_data:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    user_sub = user_data["user_sub"]
    
    # Validate session if provided
    if x_device_id and x_session_id:
        if not session_manager.validate_session(user_sub, x_device_id, x_session_id):
            raise HTTPException(status_code=401, detail="SESSION_REVOKED")
    
    return user_sub


@router.get("/entitlements")
async def get_entitlements(user_sub: str = Depends(get_current_user)):
    """
    Get user entitlements
    """
    # Get tenant for user
    tenant_id = f"tenant-{user_sub[:8]}"  # Simple tenant ID generation
    
    # Check cache first
    cached_entitlements = cache.get_entitlements(tenant_id)
    if cached_entitlements:
        logger.info("Entitlements cache hit", tenant_id=tenant_id)
        return Entitlements(**cached_entitlements)
    
    # Get from DynamoDB
    tenant = ddb.get_tenant(tenant_id)
    if not tenant:
        # Create default tenant
        ddb.create_tenant(tenant_id)
        tenant = ddb.get_tenant(tenant_id)
    
    entitlements = Entitlements(
        plan=tenant.get("plan", "basic"),
        max_seats=tenant.get("max_seats", 1),
        seats_used=tenant.get("seats_used", 1),
        features=tenant.get("features", ["basic_snapshot"])
    )
    
    # Cache the result
    cache.set_entitlements(tenant_id, entitlements.dict())
    
    logger.info("Entitlements retrieved", 
               tenant_id=tenant_id, 
               plan=entitlements.plan,
               features=entitlements.features)
    
    return entitlements















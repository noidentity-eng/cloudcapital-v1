"""Common tenant resolution utilities."""

from typing import Optional, Tuple
from fastapi import HTTPException, Query, Header
import structlog

from ..config import settings
from ..schemas import TenantConfig
from ..tenants import get_tenant_config

logger = structlog.get_logger()


def resolve_tenant(
    tenant_id: Optional[str] = Query(None, description="Tenant ID"),
    x_tenant_id: Optional[str] = Header(None, alias="X-Tenant-Id", description="Tenant ID from header")
) -> Tuple[Optional[str], Optional[TenantConfig]]:
    """Resolve tenant configuration from query param or header.
    
    Args:
        tenant_id: Tenant ID from query parameter
        x_tenant_id: Tenant ID from X-Tenant-Id header
        
    Returns:
        Tuple of (resolved_tenant_id, tenant_config)
        
    Raises:
        HTTPException: If tenant is required but not configured
    """
    # Get tenant_id from query param or header
    resolved_tenant_id = tenant_id or x_tenant_id
    
    # Handle tenant resolution
    tenant_config = None
    if resolved_tenant_id:
        # Multi-tenant mode
        tenant_config = get_tenant_config(resolved_tenant_id)
        if not tenant_config:
            raise HTTPException(status_code=404, detail="TENANT_NOT_CONFIGURED")
    elif settings.CUSTOMER_ROLE_ARN:
        # Single-tenant dev mode with CUSTOMER_ROLE_ARN
        logger.info("Using single-tenant dev mode with CUSTOMER_ROLE_ARN")
    else:
        # No tenant and no CUSTOMER_ROLE_ARN
        raise HTTPException(status_code=400, detail="TENANT_NOT_CONFIGURED")
    
    return resolved_tenant_id, tenant_config











"""Basic overview router for MTD, change vs last month, and EOM projection."""

from fastapi import APIRouter, HTTPException, Header, Query
from datetime import datetime
from typing import Dict, Any, Optional
import structlog

from ..config import settings
from ..core.cache import ttl_cache
from ..core.timeutils import now_utc_iso, minus_one_second_iso
from ..aws.ce_client import CeClient
from ..schemas import BasicSnapshot, ChangeDirection, Meta, TenantConfig
from ..tenants import get_tenant_config, get_tenant_session

logger = structlog.get_logger()
router = APIRouter()

# Initialize CE client
ce_client = CeClient()


@ttl_cache(settings.CACHE_TTL_SECONDS)
def get_basic_snapshot(tenant_config: Optional[TenantConfig] = None) -> Dict[str, Any]:
    """Get basic snapshot data with caching."""
    try:
        # Create CE client with tenant session if available
        if tenant_config:
            session = get_tenant_session(tenant_config.tenant_id)
            if session:
                ce_client = CeClient(session=session)
            else:
                logger.error("Failed to get tenant session", tenant_id=tenant_config.tenant_id)
                raise HTTPException(status_code=500, detail="Failed to assume tenant role")
        else:
            # Use default client (single-tenant dev mode)
            ce_client = CeClient()
        
        # Get current month-to-date cost
        mtd_cost = ce_client.get_cost_mtd()
        
        # Get same day last month cost
        prev_month_cost = ce_client.get_cost_prev_month_same_day()
        
        # Calculate change percentage and direction
        if prev_month_cost > 0:
            change_percent = ((mtd_cost - prev_month_cost) / prev_month_cost) * 100
            if change_percent > 0:
                direction = "up"
            elif change_percent < 0:
                direction = "down"
            else:
                direction = "flat"
        else:
            change_percent = None
            direction = "flat"
        
        # Get EOM forecast
        projected_eom = ce_client.get_forecast_month_eom()
        
        # Get current time for meta
        last_refreshed = now_utc_iso()
        
        # For CE data, we'll use today as the data_through since CE data is typically available up to yesterday
        # In a real implementation, you'd get this from the actual CE response
        from datetime import datetime, timezone
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        data_through = minus_one_second_iso(today.isoformat().replace("+00:00", "Z"))
        
        return {
            "month_to_date": mtd_cost,
            "change_vs_same_day_last_month": {
                "percent": change_percent,
                "direction": direction
            },
            "projected_eom": projected_eom,
            "currency": settings.DEFAULT_CURRENCY,
            "last_updated": datetime.utcnow(),
            "meta": {
                "source": "CE",
                "last_refreshed_at": last_refreshed,
                "data_through": data_through
            }
        }
        
    except Exception as e:
        logger.error("Failed to get basic snapshot", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve basic snapshot data")


@router.get("/overview/basic", response_model=BasicSnapshot)
async def get_basic_overview(
    tenant_id: Optional[str] = Query(None, description="Tenant ID"),
    x_tenant_id: Optional[str] = Header(None, alias="X-Tenant-Id", description="Tenant ID from header")
):
    """Get basic overview with MTD, change vs last month, and EOM projection."""
    try:
        # Get tenant_id from query param or header
        resolved_tenant_id = tenant_id or x_tenant_id
        
        logger.debug("Basic overview request received",
                    tenant_id=tenant_id,
                    x_tenant_id=x_tenant_id,
                    resolved_tenant_id=resolved_tenant_id,
                    has_customer_role_arn=bool(settings.CUSTOMER_ROLE_ARN))
        
        # Handle tenant resolution
        tenant_config = None
        if resolved_tenant_id:
            # Multi-tenant mode
            logger.debug("Multi-tenant mode: looking up tenant config",
                        tenant_id=resolved_tenant_id)
            tenant_config = get_tenant_config(resolved_tenant_id)
            if not tenant_config:
                logger.warning("Tenant not configured",
                              tenant_id=resolved_tenant_id)
                raise HTTPException(status_code=404, detail="TENANT_NOT_CONFIGURED")
            else:
                logger.debug("Tenant config found",
                            tenant_id=resolved_tenant_id,
                            aws_account_id=tenant_config.aws_account_id,
                            role_arn=tenant_config.role_arn,
                            status=tenant_config.status)
        elif settings.CUSTOMER_ROLE_ARN:
            # Single-tenant dev mode with CUSTOMER_ROLE_ARN
            logger.info("Using single-tenant dev mode with CUSTOMER_ROLE_ARN",
                       customer_role_arn=settings.CUSTOMER_ROLE_ARN)
        else:
            # No tenant and no CUSTOMER_ROLE_ARN
            logger.warning("No tenant ID provided and no CUSTOMER_ROLE_ARN configured")
            raise HTTPException(status_code=400, detail="TENANT_NOT_CONFIGURED")
        
        logger.debug("Getting basic snapshot data",
                    tenant_id=resolved_tenant_id,
                    has_tenant_config=bool(tenant_config))
        
        data = get_basic_snapshot(tenant_config)
        
        logger.debug("Basic snapshot data retrieved",
                    mtd_cost=data.get("month_to_date"),
                    change_percent=data.get("change_vs_same_day_last_month", {}).get("percent"),
                    projected_eom=data.get("projected_eom"))
        
        # Convert to response model
        response = BasicSnapshot(
            month_to_date=data["month_to_date"],
            change_vs_same_day_last_month=ChangeDirection(
                percent=data["change_vs_same_day_last_month"]["percent"],
                direction=data["change_vs_same_day_last_month"]["direction"]
            ),
            projected_eom=data["projected_eom"],
            currency=data["currency"],
            last_updated=data["last_updated"],
            meta=Meta(**data["meta"])
        )
        
        logger.info("Basic overview served successfully", 
                   tenant_id=resolved_tenant_id,
                   mtd=data["month_to_date"], 
                   change_percent=data["change_vs_same_day_last_month"]["percent"],
                   projected_eom=data["projected_eom"])
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error in basic overview", 
                    error=str(e),
                    error_type=type(e).__name__,
                    tenant_id=resolved_tenant_id if 'resolved_tenant_id' in locals() else None)
        raise HTTPException(status_code=500, detail="Internal server error")


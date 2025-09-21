"""Monthly view router for top services, accounts, coverage, credits, and savings opportunities."""

from fastapi import APIRouter, HTTPException, Query, Header
from datetime import datetime
from typing import List, Dict, Any, Optional
import structlog

from ..config import settings
from ..core.cache import ttl_cache
from ..core.timeutils import now_utc_iso
from ..aws.ce_client import CeClient
from ..aws.orgs import OrgsClient
from ..aws.athena import AthenaClient
from ..schemas import TenantConfig
from ..tenants import get_tenant_config, get_tenant_session
from ..schemas import (
    RankedServiceList, ServiceItem, AccountList, AccountItem,
    SavingsPlansCoverage, ReservationCoverage, CoverageSummary, UtilizationSummary,
    CreditsSummary, SavingsOpportunities, SavingsOpportunity, Meta
)

logger = structlog.get_logger()
router = APIRouter()

# Initialize clients
ce_client = CeClient()
orgs_client = OrgsClient()
athena_client = AthenaClient() if settings.ATHENA_DATABASE and settings.ATHENA_TABLE else None


@ttl_cache(settings.CACHE_TTL_MONTHLY)
def get_top_services_data(limit: int = 3, tenant_config: Optional[TenantConfig] = None) -> Dict[str, Any]:
    """Get top services data with caching."""
    try:
        # Determine data source and create appropriate clients
        if tenant_config:
            # Use tenant configuration
            datasource = tenant_config.datasource_monthly
            session = get_tenant_session(tenant_config.tenant_id)
            if not session:
                raise HTTPException(status_code=500, detail="Failed to assume tenant role")
        else:
            # Use global settings (single-tenant dev mode)
            datasource = settings.DATASOURCE_MONTHLY
        
        # Create clients with tenant session
        if tenant_config:
            ce_client = CeClient(session=session)
            orgs_client = OrgsClient(session=session)
            athena_client = None
            if tenant_config.athena_database and tenant_config.athena_table:
                athena_client = AthenaClient(session=session)
        else:
            # Use default clients
            ce_client = CeClient()
            orgs_client = OrgsClient()
            athena_client = AthenaClient() if settings.ATHENA_DATABASE and settings.ATHENA_TABLE else None
        
        # Use CUR/Athena if configured, otherwise fall back to CE
        if datasource == "CUR" and athena_client:
            services_data = athena_client.get_top_services_mtd(limit)
            source = "CUR"
            # For CUR, we need to get the max usage timestamp from the raw query results
            # This is a simplified approach - in practice you'd want to get this from the actual query
            data_through = None  # Would be set from max_usage_ts in real implementation
        else:
            services_data = ce_client.get_services_month(limit)
            source = "CE"
            data_through = None  # CE data_through would be set from CE response
        
        # Calculate total cost
        total_cost = sum(service['amount'] for service in services_data)
        
        # Calculate percentages
        for service in services_data:
            service['percentage'] = (service['amount'] / total_cost * 100) if total_cost > 0 else 0
        
        return {
            "services": services_data,
            "total_cost": total_cost,
            "currency": settings.DEFAULT_CURRENCY,
            "last_updated": datetime.utcnow(),
            "meta": {
                "source": source,
                "last_refreshed_at": now_utc_iso(),
                "data_through": data_through
            }
        }
        
    except Exception as e:
        logger.error("Failed to get top services", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve top services data")


@ttl_cache(settings.CACHE_TTL_MONTHLY)
def get_accounts_data() -> Dict[str, Any]:
    """Get accounts data with caching."""
    try:
        # Use CUR/Athena if configured, otherwise fall back to CE
        if settings.DATASOURCE_MONTHLY == "CUR" and athena_client:
            accounts_data = athena_client.get_accounts_mtd()
            source = "CUR"
            data_through = None  # Would be set from max_usage_ts in real implementation
        else:
            accounts_data = ce_client.get_accounts_month()
            source = "CE"
            data_through = None  # CE data_through would be set from CE response
        
        # Get account names from Organizations
        account_names = orgs_client.get_account_names()
        
        # Add account names to the data
        for account in accounts_data:
            account_id = account['account_id']
            account['account_name'] = account_names.get(account_id)
        
        # Calculate total cost and percentages
        total_cost = sum(account['amount'] for account in accounts_data)
        for account in accounts_data:
            account['percentage'] = (account['amount'] / total_cost * 100) if total_cost > 0 else 0
        
        return {
            "accounts": accounts_data,
            "total_cost": total_cost,
            "currency": settings.DEFAULT_CURRENCY,
            "last_updated": datetime.utcnow(),
            "meta": {
                "source": source,
                "last_refreshed_at": now_utc_iso(),
                "data_through": data_through
            }
        }
        
    except Exception as e:
        logger.error("Failed to get accounts data", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve accounts data")


@ttl_cache(settings.CACHE_TTL_MONTHLY)
def get_coverage_data() -> Dict[str, Any]:
    """Get coverage and utilization data with caching."""
    try:
        # Get Savings Plans data
        sp_coverage = ce_client.get_savingsplans_coverage()
        sp_utilization = ce_client.get_savingsplans_utilization()
        
        # Get Reserved Instance data
        ri_coverage = ce_client.get_reservation_coverage()
        ri_utilization = ce_client.get_reservation_utilization()
        
        return {
            "savings_plans": {
                "coverage": sp_coverage,
                "utilization": sp_utilization,
                "last_updated": datetime.utcnow()
            },
            "reservations": {
                "coverage": ri_coverage,
                "utilization": ri_utilization,
                "last_updated": datetime.utcnow()
            }
        }
        
    except Exception as e:
        logger.error("Failed to get coverage data", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve coverage data")


@ttl_cache(settings.CACHE_TTL_MONTHLY)
def get_credits_data() -> Dict[str, Any]:
    """Get credits data with caching."""
    try:
        # Use CUR/Athena if configured, otherwise fall back to CE
        if settings.DATASOURCE_MONTHLY == "CUR" and athena_client:
            credits_data = athena_client.get_credits_mtd()
            source = "CUR"
            data_through = None  # Would be set from max_usage_ts in real implementation
        else:
            credits_data = ce_client.get_credits_month()
            source = "CE"
            data_through = None  # CE data_through would be set from CE response
        
        return {
            "remaining_credits": credits_data['remaining_credits'],
            "nearest_expiry": credits_data['nearest_expiry'],
            "currency": settings.DEFAULT_CURRENCY,
            "last_updated": datetime.utcnow(),
            "meta": {
                "source": source,
                "last_refreshed_at": now_utc_iso(),
                "data_through": data_through
            }
        }
        
    except Exception as e:
        logger.error("Failed to get credits data", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve credits data")


@ttl_cache(settings.CACHE_TTL_MONTHLY)
def get_savings_opportunities_data() -> Dict[str, Any]:
    """Get savings opportunities data with caching (placeholder)."""
    try:
        # Placeholder implementation - returns empty structure for now
        opportunities = []
        
        return {
            "opportunities": opportunities,
            "total_potential_savings": 0.0,
            "currency": settings.DEFAULT_CURRENCY,
            "last_updated": datetime.utcnow()
        }
        
    except Exception as e:
        logger.error("Failed to get savings opportunities", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve savings opportunities")


@router.get("/monthly/top-services", response_model=RankedServiceList)
async def get_top_services(
    limit: int = Query(3, ge=1, le=10, description="Number of top services to return"),
    tenant_id: Optional[str] = Query(None, description="Tenant ID"),
    x_tenant_id: Optional[str] = Header(None, alias="X-Tenant-Id", description="Tenant ID from header")
):
    """Get top services by cost for current month."""
    try:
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
        
        data = get_top_services_data(limit, tenant_config)
        
        # Convert to response model
        services = [
            ServiceItem(
                service=service['service'],
                amount=service['amount'],
                percentage=service['percentage']
            )
            for service in data['services']
        ]
        
        response = RankedServiceList(
            services=services,
            total_cost=data['total_cost'],
            currency=data['currency'],
            last_updated=data['last_updated'],
            meta=Meta(**data['meta'])
        )
        
        logger.info("Top services served", count=len(services), limit=limit)
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error in top services", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/monthly/accounts", response_model=AccountList)
async def get_accounts():
    """Get account breakdown for current month."""
    try:
        data = get_accounts_data()
        
        # Convert to response model
        accounts = [
            AccountItem(
                account_id=account['account_id'],
                account_name=account.get('account_name'),
                amount=account['amount'],
                percentage=account['percentage']
            )
            for account in data['accounts']
        ]
        
        response = AccountList(
            accounts=accounts,
            total_cost=data['total_cost'],
            currency=data['currency'],
            last_updated=data['last_updated'],
            meta=Meta(**data['meta'])
        )
        
        logger.info("Accounts served", count=len(accounts))
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error in accounts", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/monthly/coverage")
async def get_coverage():
    """Get SP and RI coverage/utilization summaries."""
    try:
        data = get_coverage_data()
        
        # Convert to response models
        sp_response = SavingsPlansCoverage(
            coverage=CoverageSummary(
                coverage_percentage=data['savings_plans']['coverage']['coverage_percentage'],
                utilized_percentage=data['savings_plans']['utilization']['utilization_percentage'],
                estimated_waste=data['savings_plans']['coverage']['estimated_waste'],
                currency=settings.DEFAULT_CURRENCY
            ),
            utilization=UtilizationSummary(
                utilization_percentage=data['savings_plans']['utilization']['utilization_percentage'],
                currency=settings.DEFAULT_CURRENCY
            ),
            last_updated=data['savings_plans']['last_updated']
        )
        
        ri_response = ReservationCoverage(
            coverage=CoverageSummary(
                coverage_percentage=data['reservations']['coverage']['coverage_percentage'],
                utilized_percentage=data['reservations']['utilization']['utilization_percentage'],
                estimated_waste=data['reservations']['coverage']['estimated_waste'],
                currency=settings.DEFAULT_CURRENCY
            ),
            utilization=UtilizationSummary(
                utilization_percentage=data['reservations']['utilization']['utilization_percentage'],
                currency=settings.DEFAULT_CURRENCY
            ),
            last_updated=data['reservations']['last_updated']
        )
        
        response = {
            "savings_plans": sp_response,
            "reservations": ri_response
        }
        
        logger.info("Coverage data served")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error in coverage", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/monthly/credits", response_model=CreditsSummary)
async def get_credits():
    """Get remaining credits and nearest expiration."""
    try:
        data = get_credits_data()
        
        response = CreditsSummary(
            remaining_credits=data['remaining_credits'],
            nearest_expiry=data['nearest_expiry'],
            currency=data['currency'],
            last_updated=data['last_updated'],
            meta=Meta(**data['meta'])
        )
        
        logger.info("Credits served", remaining=data['remaining_credits'])
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error in credits", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/monthly/savings-opportunities", response_model=SavingsOpportunities)
async def get_savings_opportunities():
    """Get savings opportunities (placeholder structure)."""
    try:
        data = get_savings_opportunities_data()
        
        # Convert to response model
        opportunities = [
            SavingsOpportunity(
                type=opp['type'],
                description=opp['description'],
                potential_savings=opp['potential_savings'],
                currency=opp['currency']
            )
            for opp in data['opportunities']
        ]
        
        response = SavingsOpportunities(
            opportunities=opportunities,
            total_potential_savings=data['total_potential_savings'],
            currency=data['currency'],
            last_updated=data['last_updated']
        )
        
        logger.info("Savings opportunities served", count=len(opportunities))
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error in savings opportunities", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


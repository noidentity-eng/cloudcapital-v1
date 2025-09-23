"""Notifications router for budget threshold breaches."""

from fastapi import APIRouter, HTTPException
from datetime import datetime
from typing import List, Dict, Any
import structlog

from ..config import settings
from ..core.cache import ttl_cache
from ..core.timeutils import now_utc_iso, minus_one_second_iso
from ..aws.budgets import BudgetsClient
from ..schemas import BudgetNotifications, BudgetAlert, Meta

logger = structlog.get_logger()
router = APIRouter()

# Initialize Budgets client
budgets_client = BudgetsClient()


@ttl_cache(settings.CACHE_TTL_SECONDS)
def get_budget_alerts_data() -> List[Dict[str, Any]]:
    """Get budget alerts data with caching."""
    try:
        budget_alerts = budgets_client.get_budget_breaches()
        return budget_alerts
        
    except Exception as e:
        logger.error("Failed to get budget alerts", error=str(e))
        return []


@router.get("/notifications/budgets", response_model=BudgetNotifications)
async def get_budget_notifications():
    """Get current budget threshold breaches for notifications."""
    try:
        budget_alerts_data = get_budget_alerts_data()
        
        # Convert to response model
        alerts = [
            BudgetAlert(
                budget_name=alert['budget_name'],
                title=alert['title'],
                snippet=alert['snippet'],
                severity=alert['severity'],
                breached=alert['breached'],
                current_amount=alert['current_amount'],
                budget_limit=alert['budget_limit'],
                percentage_used=alert['percentage_used'],
                currency=alert['currency'],
                last_updated=alert['last_updated']
            )
            for alert in budget_alerts_data
        ]
        
        # For budgets, data_through would come from the last performance history entry
        # This is a simplified approach - in practice you'd get this from the actual budget performance data
        data_through = None  # Would be set from budget performance history in real implementation
        
        meta = Meta(
            source="BUDGETS",
            last_refreshed_at=now_utc_iso(),
            data_through=data_through
        )
        
        response = BudgetNotifications(
            alerts=alerts,
            last_updated=datetime.utcnow(),
            meta=meta
        )
        
        logger.info("Budget notifications served", count=len(alerts))
        return response
        
    except Exception as e:
        logger.error("Unexpected error in budget notifications", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


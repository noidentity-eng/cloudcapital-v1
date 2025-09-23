"""Daily view router for anomalies, data transfer hotspots, and first-time charges."""

from fastapi import APIRouter, HTTPException
from datetime import datetime
from typing import List, Dict, Any
import structlog

from ..config import settings
from ..core.cache import ttl_cache
from ..core.timeutils import now_utc_iso
from ..aws.ce_client import CeClient
from ..aws.athena import AthenaClient
from ..schemas import (
    DailySummary, AnomalyItem, DataTransferItem, FirstTimeChargeItem, Meta
)

logger = structlog.get_logger()
router = APIRouter()

# Initialize clients
ce_client = CeClient()
athena_client = AthenaClient() if settings.ATHENA_DATABASE and settings.ATHENA_TABLE else None


@ttl_cache(settings.CACHE_TTL_SECONDS)
def get_anomalies_data() -> List[Dict[str, Any]]:
    """Get anomalies data with caching."""
    try:
        anomalies = ce_client.get_anomalies_yesterday()
        return anomalies
        
    except Exception as e:
        logger.error("Failed to get anomalies", error=str(e))
        return []


@ttl_cache(settings.CACHE_TTL_SECONDS)
def get_data_transfer_data() -> List[Dict[str, Any]]:
    """Get data transfer costs data with caching."""
    try:
        # Use CUR/Athena if configured, otherwise fall back to CE
        if settings.DATASOURCE_DAILY == "CUR" and athena_client:
            data_transfer_items = athena_client.get_yesterday_data_transfer()
        else:
            data_transfer_items = ce_client.get_cost_group_by_usage_yesterday()
        
        return data_transfer_items
        
    except Exception as e:
        logger.error("Failed to get data transfer costs", error=str(e))
        return []


@ttl_cache(settings.CACHE_TTL_SECONDS)
def get_first_time_charges_data() -> List[Dict[str, Any]]:
    """Get first-time charges data with caching."""
    try:
        # Use CUR/Athena if configured, otherwise fall back to CE
        if settings.DATASOURCE_DAILY == "CUR" and athena_client:
            first_time_services = athena_client.get_first_time_charges_yday_vs_30d()
        else:
            # Get services that had costs yesterday
            yesterday_services = ce_client.get_services_yesterday()
            
            # Get services that had costs in the last 30 days
            last_30d_services = ce_client.get_services_last_30d()
            
            # Find services that had costs yesterday but not in the last 30 days
            first_time_services = set(yesterday_services) - set(last_30d_services)
        
        # For now, return placeholder data since we'd need more detailed cost data
        # to get the actual costs for these services
        first_time_charges = []
        for service in first_time_services:
            first_time_charges.append({
                'service': service,
                'cost': 0.0,  # Would need additional API call to get actual cost
                'currency': settings.DEFAULT_CURRENCY,
                'date': datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            })
        
        return first_time_charges
        
    except Exception as e:
        logger.error("Failed to get first-time charges", error=str(e))
        return []


@router.get("/daily/anomalies")
async def get_anomalies():
    """Get cost anomalies for yesterday."""
    try:
        anomalies_data = get_anomalies_data()
        
        # Convert to response model
        anomalies = [
            AnomalyItem(
                severity=str(anomaly['severity']),
                impact=anomaly['impact'],
                service=anomaly['service'],
                description=anomaly['description'],
                link=anomaly.get('link'),
                detected_date=anomaly['detected_date']
            )
            for anomaly in anomalies_data
        ]
        
        logger.info("Anomalies served", count=len(anomalies))
        
        # For CE anomalies, data_through would be yesterday end time
        from datetime import datetime, timezone, timedelta
        yesterday = datetime.now(timezone.utc) - timedelta(days=1)
        yesterday_end = yesterday.replace(hour=23, minute=59, second=59, microsecond=0)
        data_through = yesterday_end.isoformat().replace("+00:00", "Z")
        
        meta = Meta(
            source="CE",
            last_refreshed_at=now_utc_iso(),
            data_through=data_through
        )
        
        return {"anomalies": anomalies, "last_updated": datetime.utcnow(), "meta": meta}
        
    except Exception as e:
        logger.error("Unexpected error in anomalies", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/daily/data-transfer")
async def get_data_transfer():
    """Get data transfer costs for yesterday."""
    try:
        data_transfer_data = get_data_transfer_data()
        
        # Convert to response model
        data_transfer_items = [
            DataTransferItem(
                usage_type=item['usage_type'],
                cost=item['cost'],
                currency=settings.DEFAULT_CURRENCY
            )
            for item in data_transfer_data
        ]
        
        logger.info("Data transfer costs served", count=len(data_transfer_items))
        
        # Determine source and data_through based on data source
        if settings.DATASOURCE_DAILY == "CUR" and athena_client:
            source = "CUR"
            data_through = None  # Would be set from max_usage_ts in real implementation
        else:
            source = "CE"
            # For CE, data_through would be yesterday end time
            from datetime import datetime, timezone, timedelta
            yesterday = datetime.now(timezone.utc) - timedelta(days=1)
            yesterday_end = yesterday.replace(hour=23, minute=59, second=59, microsecond=0)
            data_through = yesterday_end.isoformat().replace("+00:00", "Z")
        
        meta = Meta(
            source=source,
            last_refreshed_at=now_utc_iso(),
            data_through=data_through
        )
        
        return {"data_transfer": data_transfer_items, "last_updated": datetime.utcnow(), "meta": meta}
        
    except Exception as e:
        logger.error("Unexpected error in data transfer", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/daily/first-time-charges")
async def get_first_time_charges():
    """Get first-time charges for yesterday."""
    try:
        first_time_charges_data = get_first_time_charges_data()
        
        # Convert to response model
        first_time_charges = [
            FirstTimeChargeItem(
                service=item['service'],
                cost=item['cost'],
                currency=item['currency'],
                date=item['date']
            )
            for item in first_time_charges_data
        ]
        
        logger.info("First-time charges served", count=len(first_time_charges))
        
        # Determine source and data_through based on data source
        if settings.DATASOURCE_DAILY == "CUR" and athena_client:
            source = "CUR"
            data_through = None  # Would be set from max_usage_ts in real implementation
        else:
            source = "CE"
            # For CE, data_through would be yesterday end time
            from datetime import datetime, timezone, timedelta
            yesterday = datetime.now(timezone.utc) - timedelta(days=1)
            yesterday_end = yesterday.replace(hour=23, minute=59, second=59, microsecond=0)
            data_through = yesterday_end.isoformat().replace("+00:00", "Z")
        
        meta = Meta(
            source=source,
            last_refreshed_at=now_utc_iso(),
            data_through=data_through
        )
        
        return {"first_time_charges": first_time_charges, "last_updated": datetime.utcnow(), "meta": meta}
        
    except Exception as e:
        logger.error("Unexpected error in first-time charges", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/daily/summary", response_model=DailySummary)
async def get_daily_summary():
    """Get complete daily summary with all daily metrics."""
    try:
        # Get all daily data
        anomalies_data = get_anomalies_data()
        data_transfer_data = get_data_transfer_data()
        first_time_charges_data = get_first_time_charges_data()
        
        # Convert to response models
        anomalies = [
            AnomalyItem(
                severity=str(anomaly['severity']),
                impact=anomaly['impact'],
                service=anomaly['service'],
                description=anomaly['description'],
                link=anomaly.get('link'),
                detected_date=anomaly['detected_date']
            )
            for anomaly in anomalies_data
        ]
        
        data_transfer_items = [
            DataTransferItem(
                usage_type=item['usage_type'],
                cost=item['cost'],
                currency=settings.DEFAULT_CURRENCY
            )
            for item in data_transfer_data
        ]
        
        first_time_charges = [
            FirstTimeChargeItem(
                service=item['service'],
                cost=item['cost'],
                currency=item['currency'],
                date=item['date']
            )
            for item in first_time_charges_data
        ]
        
        # For daily summary, we'll use CE as the primary source since anomalies are always CE
        from datetime import datetime, timezone, timedelta
        yesterday = datetime.now(timezone.utc) - timedelta(days=1)
        yesterday_end = yesterday.replace(hour=23, minute=59, second=59, microsecond=0)
        data_through = yesterday_end.isoformat().replace("+00:00", "Z")
        
        meta = Meta(
            source="CE",  # Primary source for daily summary
            last_refreshed_at=now_utc_iso(),
            data_through=data_through
        )
        
        response = DailySummary(
            anomalies=anomalies,
            data_transfer=data_transfer_items,
            first_time_charges=first_time_charges,
            last_updated=datetime.utcnow(),
            meta=meta
        )
        
        logger.info("Daily summary served", 
                   anomalies_count=len(anomalies),
                   data_transfer_count=len(data_transfer_items),
                   first_time_charges_count=len(first_time_charges))
        
        return response
        
    except Exception as e:
        logger.error("Unexpected error in daily summary", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


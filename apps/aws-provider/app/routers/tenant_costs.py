"""Tenant-specific cost router demonstrating the new multi-tenant flow."""

from fastapi import APIRouter, HTTPException, Header, Path
from datetime import datetime
from typing import List, Dict, Any, Optional
import structlog

from ..tenants.ddb import get_tenant_record
from ..aws.assume import assume_for_tenant
from ..aws.clients import ce_client_from_creds
from ..config import get_settings

logger = structlog.get_logger()
router = APIRouter()

def _extract_tenant_id(tenant_id_path: str | None, x_tenant_id_header: str | None) -> str:
    """Extract tenant ID from path parameter or header."""
    return tenant_id_path or x_tenant_id_header

@router.get("/costs/top-services/{tenant_id}")
def top_services(tenant_id: str = Path(default=None), x_tenant_id: str | None = Header(default=None)):
    """Get top services for a specific tenant."""
    tid = _extract_tenant_id(tenant_id, x_tenant_id)
    if not tid:
        raise HTTPException(status_code=400, detail="Missing tenant_id")
    
    try:
        tenant = get_tenant_record(tid)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown tenant_id {tid}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    try:
        creds = assume_for_tenant(tenant)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    ce = ce_client_from_creds(creds)

    # Get top services for the tenant's account
    try:
        # Example: Get cost and usage for the last 30 days
        from datetime import datetime, timedelta
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)
        
        response = ce.get_cost_and_usage(
            TimePeriod={
                'Start': start_date.strftime('%Y-%m-%d'),
                'End': end_date.strftime('%Y-%m-%d')
            },
            Granularity='MONTHLY',
            Metrics=['BlendedCost'],
            GroupBy=[
                {
                    'Type': 'DIMENSION',
                    'Key': 'SERVICE'
                }
            ]
        )
        
        # Process the response to get top services
        services = []
        for result in response.get('ResultsByTime', []):
            for group in result.get('Groups', []):
                service = group['Keys'][0]
                cost = float(group['Metrics']['BlendedCost']['Amount'])
                if cost > 0:
                    services.append({
                        'service': service,
                        'cost': cost,
                        'currency': group['Metrics']['BlendedCost']['Unit']
                    })
        
        # Sort by cost and take top 10
        services.sort(key=lambda x: x['cost'], reverse=True)
        top_services = services[:10]
        
        logger.info("Top services served", tenant_id=tid, count=len(top_services))
        
        return {
            "ok": True, 
            "tenant_id": tid, 
            "data": top_services,
            "last_updated": datetime.utcnow()
        }
        
    except Exception as e:
        logger.error("Failed to get top services", tenant_id=tid, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve cost data")

@router.get("/costs/anomalies/{tenant_id}")
def get_anomalies(tenant_id: str = Path(default=None), x_tenant_id: str | None = Header(default=None)):
    """Get cost anomalies for a specific tenant."""
    tid = _extract_tenant_id(tenant_id, x_tenant_id)
    if not tid:
        raise HTTPException(status_code=400, detail="Missing tenant_id")
    
    try:
        tenant = get_tenant_record(tid)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown tenant_id {tid}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    try:
        creds = assume_for_tenant(tenant)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    ce = ce_client_from_creds(creds)

    # Get anomalies for the tenant's account
    try:
        response = ce.get_anomalies()
        
        anomalies = []
        for anomaly in response.get('Anomalies', []):
            anomalies.append({
                'anomaly_id': anomaly.get('AnomalyId'),
                'anomaly_score': anomaly.get('AnomalyScore', {}).get('MaxScore'),
                'impact': anomaly.get('Impact', {}).get('TotalImpact', {}).get('MaxImpact'),
                'status': anomaly.get('Status'),
                'type': anomaly.get('Type'),
                'dimension_value': anomaly.get('DimensionValue'),
                'start_date': anomaly.get('StartDate'),
                'end_date': anomaly.get('EndDate')
            })
        
        logger.info("Anomalies served", tenant_id=tid, count=len(anomalies))
        
        return {
            "ok": True, 
            "tenant_id": tid, 
            "data": anomalies,
            "last_updated": datetime.utcnow()
        }
        
    except Exception as e:
        logger.error("Failed to get anomalies", tenant_id=tid, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve anomaly data")

@router.get("/costs/account-summary/{tenant_id}")
def get_account_summary(tenant_id: str = Path(default=None), x_tenant_id: str | None = Header(default=None)):
    """Get account summary for a specific tenant."""
    tid = _extract_tenant_id(tenant_id, x_tenant_id)
    if not tid:
        raise HTTPException(status_code=400, detail="Missing tenant_id")
    
    try:
        tenant = get_tenant_record(tid)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown tenant_id {tid}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    try:
        creds = assume_for_tenant(tenant)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    ce = ce_client_from_creds(creds)

    # Get account summary for the tenant's account
    try:
        from datetime import datetime, timedelta
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)
        
        response = ce.get_cost_and_usage(
            TimePeriod={
                'Start': start_date.strftime('%Y-%m-%d'),
                'End': end_date.strftime('%Y-%m-%d')
            },
            Granularity='MONTHLY',
            Metrics=['BlendedCost']
        )
        
        total_cost = 0.0
        currency = 'USD'
        
        for result in response.get('ResultsByTime', []):
            cost = float(result['Total']['BlendedCost']['Amount'])
            total_cost += cost
            currency = result['Total']['BlendedCost']['Unit']
        
        logger.info("Account summary served", tenant_id=tid, total_cost=total_cost)
        
        return {
            "ok": True, 
            "tenant_id": tid, 
            "data": {
                "total_cost": total_cost,
                "currency": currency,
                "period": f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}",
                "aws_account_id": tenant["aws_account_id"]
            },
            "last_updated": datetime.utcnow()
        }
        
    except Exception as e:
        logger.error("Failed to get account summary", tenant_id=tid, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve account summary")

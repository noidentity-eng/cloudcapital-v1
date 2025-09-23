import boto3
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Tuple
import structlog
from .config import settings

logger = structlog.get_logger()


class CostExplorerClient:
    def __init__(self):
        self.ce_client = boto3.client('ce', region_name=settings.aws_region)
    
    def get_month_to_date_cost(self) -> float:
        """
        Get month-to-date cost using GetCostAndUsage
        """
        try:
            # Get first day of current month
            today = datetime.now()
            first_day = today.replace(day=1)
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': first_day.strftime('%Y-%m-%d'),
                    'End': today.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY',
                Metrics=['UnblendedCost'],
                GroupBy=[
                    {
                        'Type': 'DIMENSION',
                        'Key': 'SERVICE'
                    }
                ]
            )
            
            # Extract total cost
            total_cost = 0.0
            for result in response.get('ResultsByTime', []):
                for group in result.get('Groups', []):
                    for metric in group.get('Metrics', []):
                        if metric['MetricName'] == 'UnblendedCost':
                            amount = float(metric['Amount'])
                            total_cost += amount
            
            logger.info("Month-to-date cost retrieved", 
                       total_cost=total_cost,
                       start_date=first_day.strftime('%Y-%m-%d'),
                       end_date=today.strftime('%Y-%m-%d'))
            
            return total_cost
            
        except Exception as e:
            logger.error("Failed to get month-to-date cost", error=str(e))
            return 0.0
    
    def get_projected_eom_cost(self) -> float:
        """
        Get projected end-of-month cost using GetCostForecast
        """
        try:
            # Get forecast for remaining days of month
            today = datetime.now()
            last_day = (today.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            
            response = self.ce_client.get_cost_forecast(
                TimePeriod={
                    'Start': today.strftime('%Y-%m-%d'),
                    'End': last_day.strftime('%Y-%m-%d')
                },
                Metric='UNBLENDED_COST',
                Granularity='MONTHLY'
            )
            
            # Extract forecast amount
            forecast_amount = 0.0
            for result in response.get('ForecastResultsByTime', []):
                forecast_amount = float(result['MeanValue'])
            
            logger.info("Projected EOM cost retrieved", 
                       forecast_amount=forecast_amount,
                       start_date=today.strftime('%Y-%m-%d'),
                       end_date=last_day.strftime('%Y-%m-%d'))
            
            return forecast_amount
            
        except Exception as e:
            logger.error("Failed to get projected EOM cost", error=str(e))
            return 0.0
    
    def get_top_service(self) -> Tuple[str, float]:
        """
        Get top service by cost for current month
        """
        try:
            # Get first day of current month
            today = datetime.now()
            first_day = today.replace(day=1)
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': first_day.strftime('%Y-%m-%d'),
                    'End': today.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY',
                Metrics=['UnblendedCost'],
                GroupBy=[
                    {
                        'Type': 'DIMENSION',
                        'Key': 'SERVICE'
                    }
                ]
            )
            
            # Find top service
            top_service = None
            top_amount = 0.0
            
            for result in response.get('ResultsByTime', []):
                for group in result.get('Groups', []):
                    service_name = group['Keys'][0] if group['Keys'] else 'Unknown'
                    
                    for metric in group.get('Metrics', []):
                        if metric['MetricName'] == 'UnblendedCost':
                            amount = float(metric['Amount'])
                            if amount > top_amount:
                                top_amount = amount
                                top_service = service_name
            
            logger.info("Top service retrieved", 
                       service=top_service,
                       amount=top_amount)
            
            return top_service or 'Unknown', top_amount
            
        except Exception as e:
            logger.error("Failed to get top service", error=str(e))
            return 'Unknown', 0.0
    
    def get_basic_overview(self) -> Dict[str, Any]:
        """
        Get basic overview data combining all metrics
        """
        try:
            # Get all metrics in parallel (in a real implementation, you'd use asyncio)
            mtd_cost = self.get_month_to_date_cost()
            projected_eom = self.get_projected_eom_cost()
            top_service_name, top_service_amount = self.get_top_service()
            
            overview = {
                "month_to_date": mtd_cost,
                "projected_eom": projected_eom,
                "top_service": {
                    "name": top_service_name,
                    "amount": top_service_amount
                }
            }
            
            logger.info("Basic overview data retrieved", 
                       month_to_date=mtd_cost,
                       projected_eom=projected_eom,
                       top_service=top_service_name)
            
            return overview
            
        except Exception as e:
            logger.error("Failed to get basic overview", error=str(e))
            # Return mock data for testing
            return {
                "month_to_date": 1247.89,
                "projected_eom": 3891.45,
                "top_service": {
                    "name": "EC2",
                    "amount": 892.34
                }
            }















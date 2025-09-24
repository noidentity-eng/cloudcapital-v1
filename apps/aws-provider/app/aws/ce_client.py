"""AWS Cost Explorer client with comprehensive cost analysis methods."""

import boto3
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
import structlog
from ..config import settings
from ..core.timeutils import month_bounds_utc, prev_month_same_day_window, yesterday_window, last_30d_before

logger = structlog.get_logger()


class CeClient:
    """AWS Cost Explorer client."""
    
    def __init__(self, session: Optional[boto3.Session] = None):
        """Initialize Cost Explorer client.
        
        Args:
            session: Optional boto3 session (for cross-account access)
        """
        if session:
            self.ce_client = session.client('ce', region_name=settings.AWS_REGION)
        else:
            self.ce_client = boto3.client('ce', region_name=settings.AWS_REGION)
    
    def get_cost_mtd(self) -> float:
        """Get month-to-date cost excluding credits/refunds/RI upfront."""
        try:
            first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
            # Calculate end of month for full month costs
            end_of_month = (first_of_month + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            
            ce_params = {
                'TimePeriod': {
                    'Start': first_of_month.strftime('%Y-%m-%d'),
                    'End': end_of_month.strftime('%Y-%m-%d')
                },
                'Granularity': 'MONTHLY',
                'Metrics': ['UnblendedCost'],
                'Filter': {
                    'Not': {
                        'Dimensions': {
                            'Key': 'RECORD_TYPE',
                            'Values': ['Credit', 'Refund', 'Upfront']
                        }
                    }
                }
            }
            
            logger.debug("Calling Cost Explorer get_cost_and_usage",
                        operation="get_cost_mtd",
                        ce_parameters=ce_params,
                        region=getattr(self.ce_client, '_client_config', {}).get('region_name'))
            
            response = self.ce_client.get_cost_and_usage(**ce_params)
            
            logger.debug("Cost Explorer response received",
                        operation="get_cost_mtd",
                        response_keys=list(response.keys()) if response else None,
                        results_count=len(response.get('ResultsByTime', [])) if response else 0,
                        first_result=response.get('ResultsByTime', [{}])[0] if response.get('ResultsByTime') else None)
            
            total_cost = 0.0
            # With MONTHLY granularity, we get a single result
            for result in response.get('ResultsByTime', []):
                # Access UnblendedCost.Amount directly
                unblended_cost = result.get('Total', {}).get('UnblendedCost', {})
                if unblended_cost and 'Amount' in unblended_cost:
                    total_cost += float(unblended_cost['Amount'])
            
            logger.info("MTD cost retrieved", 
                       total_cost=total_cost,
                       start_date=first_of_month.strftime('%Y-%m-%d'),
                       end_date=today_utc.strftime('%Y-%m-%d'))
            return total_cost
            
        except Exception as e:
            logger.error("Failed to get MTD cost", 
                        error=str(e),
                        error_type=type(e).__name__,
                        ce_parameters=ce_params if 'ce_params' in locals() else None)
            return 0.0
    
    def get_cost_prev_month_same_day(self) -> float:
        """Get cost for same day last month."""
        try:
            first_of_prev_month, same_day_prev_month = prev_month_same_day_window(datetime.utcnow())
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': first_of_prev_month.strftime('%Y-%m-%d'),
                    'End': same_day_prev_month.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY',
                Metrics=['UnblendedCost']
            )
            
            total_cost = 0.0
            for result in response.get('ResultsByTime', []):
                unblended_cost = result.get('Total', {}).get('UnblendedCost', {})
                if unblended_cost and 'Amount' in unblended_cost:
                    total_cost += float(unblended_cost['Amount'])
            
            logger.info("Previous month same day cost retrieved", total_cost=total_cost)
            return total_cost
            
        except Exception as e:
            logger.error("Failed to get previous month same day cost", error=str(e))
            return 0.0
    
    def get_forecast_month_eom(self) -> float:
        """Get forecast for end of month."""
        try:
            today_utc = datetime.utcnow()
            # Get last day of current month
            if today_utc.month == 12:
                next_month = today_utc.replace(year=today_utc.year + 1, month=1, day=1)
            else:
                next_month = today_utc.replace(month=today_utc.month + 1, day=1)
            last_day = next_month - timedelta(days=1)
            
            response = self.ce_client.get_cost_forecast(
                TimePeriod={
                    'Start': today_utc.strftime('%Y-%m-%d'),
                    'End': last_day.strftime('%Y-%m-%d')
                },
                Metric='UNBLENDED_COST',
                Granularity='MONTHLY'
            )
            
            forecast_amount = 0.0
            for result in response.get('ForecastResultsByTime', []):
                forecast_amount = float(result['MeanValue'])
            
            logger.info("EOM forecast retrieved", forecast_amount=forecast_amount)
            return forecast_amount
            
        except Exception as e:
            logger.error("Failed to get EOM forecast", error=str(e))
            return 0.0
    
    def get_services_month(self, limit: int = 3) -> List[Dict[str, Any]]:
        """Get top services for current month."""
        try:
            first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
            
            ce_params = {
                'TimePeriod': {
                    'Start': first_of_month.strftime('%Y-%m-%d'),
                    'End': today_utc.strftime('%Y-%m-%d')
                },
                'Granularity': 'MONTHLY',
                'Metrics': ['UnblendedCost'],
                'GroupBy': [
                    {
                        'Type': 'DIMENSION',
                        'Key': 'SERVICE'
                    }
                ]
            }
            
            logger.debug("Calling Cost Explorer get_cost_and_usage for services",
                        operation="get_services_month",
                        ce_parameters=ce_params,
                        limit=limit,
                        region=getattr(self.ce_client, '_client_config', {}).get('region_name'))
            
            response = self.ce_client.get_cost_and_usage(**ce_params)
            
            logger.debug("Cost Explorer services response received",
                        operation="get_services_month",
                        response_keys=list(response.keys()) if response else None,
                        results_count=len(response.get('ResultsByTime', [])) if response else 0)
            
            services = []
            total_cost = 0.0
            
            for result in response.get('ResultsByTime', []):
                for group in result.get('Groups', []):
                    service_name = group['Keys'][0] if group['Keys'] else 'Unknown'
                    amount = 0.0
                    
                    for metric in group.get('Metrics', []):
                        if metric['MetricName'] == 'UnblendedCost':
                            amount = float(metric['Amount'])
                            total_cost += amount
                    
                    services.append({
                        'service': service_name,
                        'amount': amount
                    })
            
            # Sort by amount and limit
            services.sort(key=lambda x: x['amount'], reverse=True)
            services = services[:limit]
            
            # Calculate percentages
            for service in services:
                service['percentage'] = (service['amount'] / total_cost * 100) if total_cost > 0 else 0
            
            logger.info("Top services retrieved", 
                       count=len(services), 
                       total_cost=total_cost,
                       services=[s['service'] for s in services])
            return services
            
        except Exception as e:
            logger.error("Failed to get top services", 
                        error=str(e),
                        error_type=type(e).__name__,
                        ce_parameters=ce_params if 'ce_params' in locals() else None)
            return []
    
    def get_accounts_month(self) -> List[Dict[str, Any]]:
        """Get account breakdown for current month."""
        try:
            first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': first_of_month.strftime('%Y-%m-%d'),
                    'End': today_utc.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY',
                Metrics=['UnblendedCost'],
                GroupBy=[
                    {
                        'Type': 'DIMENSION',
                        'Key': 'LINKED_ACCOUNT'
                    }
                ]
            )
            
            accounts = []
            total_cost = 0.0
            
            for result in response.get('ResultsByTime', []):
                for group in result.get('Groups', []):
                    account_id = group['Keys'][0] if group['Keys'] else 'Unknown'
                    amount = 0.0
                    
                    for metric in group.get('Metrics', []):
                        if metric['MetricName'] == 'UnblendedCost':
                            amount = float(metric['Amount'])
                            total_cost += amount
                    
                    accounts.append({
                        'account_id': account_id,
                        'amount': amount
                    })
            
            # Sort by amount
            accounts.sort(key=lambda x: x['amount'], reverse=True)
            
            # Calculate percentages
            for account in accounts:
                account['percentage'] = (account['amount'] / total_cost * 100) if total_cost > 0 else 0
            
            logger.info("Account breakdown retrieved", count=len(accounts), total_cost=total_cost)
            return accounts
            
        except Exception as e:
            logger.error("Failed to get account breakdown", error=str(e))
            return []
    
    def get_savingsplans_coverage(self) -> Dict[str, Any]:
        """Get Savings Plans coverage."""
        try:
            first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
            
            response = self.ce_client.get_savings_plans_coverage(
                TimePeriod={
                    'Start': first_of_month.strftime('%Y-%m-%d'),
                    'End': today_utc.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY',
                Metrics=['Coverage']
            )
            
            coverage_percentage = 0.0
            for result in response.get('SavingsPlansCoveragesByTime', []):
                for coverage in result.get('Coverage', {}).get('CoveragePercentage', {}):
                    coverage_percentage = float(coverage['Amount'])
            
            logger.info("Savings Plans coverage retrieved", coverage_percentage=coverage_percentage)
            return {
                'coverage_percentage': coverage_percentage,
                'estimated_waste': 0.0  # Placeholder - would need more complex calculation
            }
            
        except Exception as e:
            logger.error("Failed to get Savings Plans coverage", error=str(e))
            return {'coverage_percentage': 0.0, 'estimated_waste': 0.0}
    
    def get_savingsplans_utilization(self) -> Dict[str, Any]:
        """Get Savings Plans utilization."""
        try:
            first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
            
            response = self.ce_client.get_savings_plans_utilization(
                TimePeriod={
                    'Start': first_of_month.strftime('%Y-%m-%d'),
                    'End': today_utc.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY'
            )
            
            utilization_percentage = 0.0
            for result in response.get('SavingsPlansUtilizationsByTime', []):
                for utilization in result.get('Utilization', {}).get('UtilizationPercentage', {}):
                    utilization_percentage = float(utilization['Amount'])
            
            logger.info("Savings Plans utilization retrieved", utilization_percentage=utilization_percentage)
            return {'utilization_percentage': utilization_percentage}
            
        except Exception as e:
            logger.error("Failed to get Savings Plans utilization", error=str(e))
            return {'utilization_percentage': 0.0}
    
    def get_reservation_coverage(self) -> Dict[str, Any]:
        """Get Reserved Instance coverage."""
        try:
            first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
            
            response = self.ce_client.get_reservation_coverage(
                TimePeriod={
                    'Start': first_of_month.strftime('%Y-%m-%d'),
                    'End': today_utc.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY'
            )
            
            coverage_percentage = 0.0
            for result in response.get('CoveragesByTime', []):
                for coverage in result.get('Groups', []):
                    for metric in coverage.get('Metrics', []):
                        if metric['MetricName'] == 'CoveragePercentage':
                            coverage_percentage = float(metric['Amount'])
            
            logger.info("Reservation coverage retrieved", coverage_percentage=coverage_percentage)
            return {
                'coverage_percentage': coverage_percentage,
                'estimated_waste': 0.0  # Placeholder
            }
            
        except Exception as e:
            logger.error("Failed to get reservation coverage", error=str(e))
            return {'coverage_percentage': 0.0, 'estimated_waste': 0.0}
    
    def get_reservation_utilization(self) -> Dict[str, Any]:
        """Get Reserved Instance utilization."""
        try:
            first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
            
            response = self.ce_client.get_reservation_utilization(
                TimePeriod={
                    'Start': first_of_month.strftime('%Y-%m-%d'),
                    'End': today_utc.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY'
            )
            
            utilization_percentage = 0.0
            for result in response.get('UtilizationsByTime', []):
                for utilization in result.get('Groups', []):
                    for metric in utilization.get('Metrics', []):
                        if metric['MetricName'] == 'UtilizationPercentage':
                            utilization_percentage = float(metric['Amount'])
            
            logger.info("Reservation utilization retrieved", utilization_percentage=utilization_percentage)
            return {'utilization_percentage': utilization_percentage}
            
        except Exception as e:
            logger.error("Failed to get reservation utilization", error=str(e))
            return {'utilization_percentage': 0.0}
    
    def get_credits_month(self) -> Dict[str, Any]:
        """Get credits for current month."""
        try:
            first_of_month, today_utc = month_bounds_utc(datetime.utcnow())
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': first_of_month.strftime('%Y-%m-%d'),
                    'End': today_utc.strftime('%Y-%m-%d')
                },
                Granularity='MONTHLY',
                Metrics=['UnblendedCost'],
                Filter={
                    'Dimensions': {
                        'Key': 'RECORD_TYPE',
                        'Values': ['Credit']
                    }
                }
            )
            
            remaining_credits = 0.0
            for result in response.get('ResultsByTime', []):
                for metric in result.get('Total', {}).get('UnblendedCost', {}):
                    remaining_credits += float(metric['Amount'])
            
            logger.info("Credits retrieved", remaining_credits=remaining_credits)
            return {
                'remaining_credits': remaining_credits,
                'nearest_expiry': None  # Would need additional API calls to get expiry dates
            }
            
        except Exception as e:
            logger.error("Failed to get credits", error=str(e))
            return {'remaining_credits': 0.0, 'nearest_expiry': None}
    
    def get_anomalies_yesterday(self) -> List[Dict[str, Any]]:
        """Get cost anomalies for yesterday."""
        try:
            yesterday_start, yesterday_end = yesterday_window(datetime.utcnow())
            
            response = self.ce_client.get_anomalies(
                DateInterval={
                    'Start': yesterday_start.strftime('%Y-%m-%d'),
                    'End': yesterday_end.strftime('%Y-%m-%d')
                }
            )
            
            anomalies = []
            for anomaly in response.get('Anomalies', []):
                anomalies.append({
                    'severity': anomaly.get('Impact', {}).get('TotalImpact', 0.0),
                    'impact': anomaly.get('Impact', {}).get('TotalImpact', 0.0),
                    'service': anomaly.get('Dimension', 'Unknown'),
                    'description': anomaly.get('AnomalyDetails', {}).get('Details', 'No description available'),
                    'link': None,  # Would need to construct AWS console link
                    'detected_date': yesterday_start
                })
            
            logger.info("Anomalies retrieved", count=len(anomalies))
            return anomalies
            
        except Exception as e:
            logger.error("Failed to get anomalies", error=str(e))
            return []
    
    def get_cost_group_by_usage_yesterday(self) -> List[Dict[str, Any]]:
        """Get cost grouped by usage type for yesterday, filtered for DataTransfer."""
        try:
            yesterday_start, yesterday_end = yesterday_window(datetime.utcnow())
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': yesterday_start.strftime('%Y-%m-%d'),
                    'End': yesterday_end.strftime('%Y-%m-%d')
                },
                Granularity='DAILY',
                Metrics=['UnblendedCost'],
                GroupBy=[
                    {
                        'Type': 'DIMENSION',
                        'Key': 'USAGE_TYPE'
                    }
                ]
            )
            
            data_transfer_items = []
            for result in response.get('ResultsByTime', []):
                for group in result.get('Groups', []):
                    usage_type = group['Keys'][0] if group['Keys'] else 'Unknown'
                    
                    # Filter for DataTransfer usage types
                    if 'DataTransfer' in usage_type:
                        amount = 0.0
                        for metric in group.get('Metrics', []):
                            if metric['MetricName'] == 'UnblendedCost':
                                amount = float(metric['Amount'])
                        
                        if amount > 0:
                            data_transfer_items.append({
                                'usage_type': usage_type,
                                'cost': amount
                            })
            
            # Sort by cost descending
            data_transfer_items.sort(key=lambda x: x['cost'], reverse=True)
            
            logger.info("Data transfer costs retrieved", count=len(data_transfer_items))
            return data_transfer_items
            
        except Exception as e:
            logger.error("Failed to get data transfer costs", error=str(e))
            return []
    
    def get_services_yesterday(self) -> List[str]:
        """Get services that had costs yesterday."""
        try:
            yesterday_start, yesterday_end = yesterday_window(datetime.utcnow())
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': yesterday_start.strftime('%Y-%m-%d'),
                    'End': yesterday_end.strftime('%Y-%m-%d')
                },
                Granularity='DAILY',
                Metrics=['UnblendedCost'],
                GroupBy=[
                    {
                        'Type': 'DIMENSION',
                        'Key': 'SERVICE'
                    }
                ]
            )
            
            services = []
            for result in response.get('ResultsByTime', []):
                for group in result.get('Groups', []):
                    service_name = group['Keys'][0] if group['Keys'] else 'Unknown'
                    amount = 0.0
                    
                    for metric in group.get('Metrics', []):
                        if metric['MetricName'] == 'UnblendedCost':
                            amount = float(metric['Amount'])
                    
                    if amount > 0:
                        services.append(service_name)
            
            logger.info("Yesterday services retrieved", count=len(services))
            return services
            
        except Exception as e:
            logger.error("Failed to get yesterday services", error=str(e))
            return []
    
    def get_services_last_30d(self) -> List[str]:
        """Get services that had costs in the last 30 days."""
        try:
            start_date, end_date = last_30d_before(datetime.utcnow())
            
            response = self.ce_client.get_cost_and_usage(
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
                ],
                Filter={
                    'Not': {
                        'Dimensions': {
                            'Key': 'RECORD_TYPE',
                            'Values': ['Credit', 'Refund', 'Upfront']
                        }
                    }
                }
            )
            
            services = []
            for result in response.get('ResultsByTime', []):
                for group in result.get('Groups', []):
                    service_name = group['Keys'][0] if group['Keys'] else 'Unknown'
                    amount = 0.0
                    
                    for metric in group.get('Metrics', []):
                        if metric['MetricName'] == 'BlendedCost':
                            amount = float(metric['Amount'])
                    
                    if amount > 0:
                        services.append(service_name)
            
            logger.info("Last 30d services retrieved", count=len(services))
            return services
            
        except Exception as e:
            logger.error("Failed to get last 30d services", error=str(e))
            return []
    
    def get_daily_cost_series(self, days: int = 14) -> List[Dict[str, Any]]:
        """Get daily cost series for sparklines and trend analysis."""
        try:
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': start_date.strftime('%Y-%m-%d'),
                    'End': end_date.strftime('%Y-%m-%d')
                },
                Granularity='DAILY',
                Metrics=['BlendedCost'],
                Filter={
                    'Not': {
                        'Dimensions': {
                            'Key': 'RECORD_TYPE',
                            'Values': ['Credit', 'Refund', 'Upfront']
                        }
                    }
                }
            )
            
            daily_costs = []
            for result in response.get('ResultsByTime', []):
                date_str = result['TimePeriod']['Start']
                cost = 0.0
                
                for metric in result.get('Total', {}).get('BlendedCost', {}):
                    cost += float(metric['Amount'])
                
                daily_costs.append({
                    'date': date_str,
                    'cost': cost
                })
            
            # Sort by date and ensure we have exactly the requested number of days
            daily_costs.sort(key=lambda x: x['date'])
            
            # Pad with zeros if we have fewer days than requested
            while len(daily_costs) < days:
                daily_costs.insert(0, {'date': '', 'cost': 0.0})
            
            # Take only the last 'days' entries
            daily_costs = daily_costs[-days:]
            
            logger.info("Daily cost series retrieved", days=len(daily_costs))
            return daily_costs
            
        except Exception as e:
            logger.error("Failed to get daily cost series", error=str(e))
            return []
    
    def get_usage_type_breakdown(self, days: int = 7) -> Dict[str, float]:
        """Get cost breakdown by usage type for hotspot detection."""
        try:
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            
            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    'Start': start_date.strftime('%Y-%m-%d'),
                    'End': end_date.strftime('%Y-%m-%d')
                },
                Granularity='DAILY',
                Metrics=['BlendedCost'],
                GroupBy=[
                    {
                        'Type': 'DIMENSION',
                        'Key': 'USAGE_TYPE'
                    }
                ],
                Filter={
                    'Not': {
                        'Dimensions': {
                            'Key': 'RECORD_TYPE',
                            'Values': ['Credit', 'Refund', 'Upfront']
                        }
                    }
                }
            )
            
            usage_type_costs = {}
            for result in response.get('ResultsByTime', []):
                for group in result.get('Groups', []):
                    usage_type = group['Keys'][0] if group['Keys'] else 'Unknown'
                    cost = 0.0
                    
                    for metric in group.get('Metrics', []):
                        if metric['MetricName'] == 'BlendedCost':
                            cost += float(metric['Amount'])
                    
                    if usage_type not in usage_type_costs:
                        usage_type_costs[usage_type] = 0.0
                    usage_type_costs[usage_type] += cost
            
            logger.info("Usage type breakdown retrieved", count=len(usage_type_costs))
            return usage_type_costs
            
        except Exception as e:
            logger.error("Failed to get usage type breakdown", error=str(e))
            return {}
    
    def get_historical_same_day_costs(self, months_back: int = 3) -> List[Dict[str, Any]]:
        """Get historical same-day costs for forecasting stability caps."""
        try:
            current_date = datetime.utcnow()
            historical_costs = []
            
            for i in range(1, months_back + 1):
                # Calculate same day in previous months
                if current_date.month - i <= 0:
                    year = current_date.year - 1
                    month = 12 + (current_date.month - i)
                else:
                    year = current_date.year
                    month = current_date.month - i
                
                # Ensure day exists in target month
                day = min(current_date.day, 28)  # Use 28th as safe fallback
                
                try:
                    target_date = datetime(year, month, day)
                except ValueError:
                    target_date = datetime(year, month, 28)
                
                # Get cost for that month
                first_of_month = target_date.replace(day=1)
                if month == 12:
                    last_of_month = datetime(year + 1, 1, 1) - timedelta(days=1)
                else:
                    last_of_month = datetime(year, month + 1, 1) - timedelta(days=1)
                
                response = self.ce_client.get_cost_and_usage(
                    TimePeriod={
                        'Start': first_of_month.strftime('%Y-%m-%d'),
                        'End': last_of_month.strftime('%Y-%m-%d')
                    },
                    Granularity='MONTHLY',
                    Metrics=['BlendedCost'],
                    Filter={
                        'Not': {
                            'Dimensions': {
                                'Key': 'RECORD_TYPE',
                                'Values': ['Credit', 'Refund', 'Upfront']
                            }
                        }
                    }
                )
                
                cost = 0.0
                for result in response.get('ResultsByTime', []):
                    for metric in result.get('Total', {}).get('BlendedCost', {}):
                        cost += float(metric['Amount'])
                
                historical_costs.append({
                    'date': target_date.strftime('%Y-%m-%d'),
                    'cost': cost,
                    'day_index': target_date.day,
                    'month': month,
                    'year': year
                })
            
            logger.info("Historical same-day costs retrieved", count=len(historical_costs))
            return historical_costs
            
        except Exception as e:
            logger.error("Failed to get historical same-day costs", error=str(e))
            return []












"""AWS Budgets client for budget monitoring and alerts."""

import boto3
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import structlog
from ..config import settings

logger = structlog.get_logger()


class BudgetsClient:
    """AWS Budgets client."""
    
    def __init__(self, session: Optional[boto3.Session] = None):
        """Initialize Budgets client.
        
        Args:
            session: Optional boto3 session (for cross-account access)
        """
        if session:
            self.budgets_client = session.client('budgets', region_name=settings.AWS_REGION)
        else:
            self.budgets_client = boto3.client('budgets', region_name=settings.AWS_REGION)
    
    def get_budget_performance(self) -> List[Dict[str, Any]]:
        """Get budget performance and breach information."""
        try:
            # Get all budgets
            # Note: AccountId is required but we'll use the current account
            # In a real implementation, you might want to get this from STS GetCallerIdentity
            budgets_response = self.budgets_client.describe_budgets()
            
            budget_alerts = []
            
            for budget in budgets_response.get('Budgets', []):
                budget_name = budget.get('BudgetName', 'Unknown')
                budget_type = budget.get('BudgetType', 'COST')
                
                # Get budget performance history
                try:
                    performance_response = self.budgets_client.describe_budget_performance_history(
                        BudgetName=budget_name
                    )
                    
                    # Analyze performance for breaches
                    current_amount = 0.0
                    budget_limit = 0.0
                    percentage_used = 0.0
                    breached = False
                    last_updated = datetime.utcnow()
                    
                    # Get current budget limit
                    if budget.get('BudgetLimit'):
                        budget_limit = float(budget['BudgetLimit']['Amount'])
                    
                    # Analyze recent performance
                    for performance in performance_response.get('BudgetPerformanceHistory', []):
                        if performance.get('ActualSpend'):
                            current_amount = float(performance['ActualSpend']['Amount'])
                            last_updated = performance.get('TimePeriod', {}).get('End', datetime.utcnow())
                            
                            if budget_limit > 0:
                                percentage_used = (current_amount / budget_limit) * 100
                                breached = percentage_used > 100
                    
                    # Determine severity
                    severity = "LOW"
                    if percentage_used > 150:
                        severity = "HIGH"
                    elif percentage_used > 120:
                        severity = "MEDIUM"
                    
                    budget_alerts.append({
                        'budget_name': budget_name,
                        'title': f"Budget Alert: {budget_name}",
                        'snippet': f"Budget {budget_name} is at {percentage_used:.1f}% of limit",
                        'severity': severity,
                        'breached': breached,
                        'current_amount': current_amount,
                        'budget_limit': budget_limit,
                        'percentage_used': percentage_used,
                        'currency': budget.get('BudgetLimit', {}).get('Unit', 'USD'),
                        'last_updated': last_updated
                    })
                    
                except Exception as e:
                    logger.warning("Failed to get performance for budget", 
                                 budget_name=budget_name, error=str(e))
                    continue
            
            logger.info("Budget performance retrieved", count=len(budget_alerts))
            return budget_alerts
            
        except Exception as e:
            logger.error("Failed to get budget performance", error=str(e))
            return []
    
    def get_budget_breaches(self) -> List[Dict[str, Any]]:
        """Get current budget breaches for notifications."""
        try:
            budget_alerts = self.get_budget_performance()
            
            # Filter for breached budgets only
            breaches = [alert for alert in budget_alerts if alert['breached']]
            
            logger.info("Budget breaches retrieved", count=len(breaches))
            return breaches
            
        except Exception as e:
            logger.error("Failed to get budget breaches", error=str(e))
            return []


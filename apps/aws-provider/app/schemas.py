"""Pydantic models for API responses."""

from datetime import datetime
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field


class Meta(BaseModel):
    """Standard meta object for all API responses."""
    source: Literal["CE", "CUR", "BUDGETS"]
    last_refreshed_at: str  # ISO8601 UTC
    data_through: Optional[str] = None  # ISO8601 UTC


class TenantConfig(BaseModel):
    """Tenant configuration from DynamoDB."""
    tenant_id: str
    tenant_name: Optional[str] = None
    role_arn: str
    external_id: str
    aws_account_id: Optional[str] = None
    datasource_monthly: str = "CE"  # CUR or CE
    datasource_daily: str = "CE"    # CUR or CE
    athena_database: Optional[str] = None
    athena_table: Optional[str] = None
    athena_workgroup: str = "primary"
    athena_output_s3_uri: Optional[str] = None
    cur_payer_account_id: Optional[str] = None
    cur_timezone: str = "UTC"
    created_at: str  # ISO8601 UTC
    updated_at: str  # ISO8601 UTC


class ChangeDirection(BaseModel):
    """Change direction and percentage."""
    percent: Optional[float] = None
    direction: str  # "up", "down", or "flat"


class BasicSnapshot(BaseModel):
    """Basic snapshot response."""
    month_to_date: float
    change_vs_same_day_last_month: ChangeDirection
    projected_eom: float
    currency: str
    last_updated: datetime
    meta: Meta


class ServiceItem(BaseModel):
    """Service cost item."""
    service: str
    amount: float
    percentage: float


class RankedServiceList(BaseModel):
    """Ranked list of services."""
    services: List[ServiceItem]
    total_cost: float
    currency: str
    last_updated: datetime
    meta: Meta


class AccountItem(BaseModel):
    """Account cost item."""
    account_id: str
    account_name: Optional[str] = None
    amount: float
    percentage: float


class AccountList(BaseModel):
    """List of accounts."""
    accounts: List[AccountItem]
    total_cost: float
    currency: str
    last_updated: datetime
    meta: Meta


class CoverageSummary(BaseModel):
    """Coverage summary for SP/RI."""
    coverage_percentage: float
    utilized_percentage: float
    estimated_waste: float  # Approximation
    currency: str


class UtilizationSummary(BaseModel):
    """Utilization summary."""
    utilization_percentage: float
    currency: str


class SavingsPlansCoverage(BaseModel):
    """Savings Plans coverage."""
    coverage: CoverageSummary
    utilization: UtilizationSummary
    last_updated: datetime


class ReservationCoverage(BaseModel):
    """Reserved Instance coverage."""
    coverage: CoverageSummary
    utilization: UtilizationSummary
    last_updated: datetime


class CreditsSummary(BaseModel):
    """Credits summary."""
    remaining_credits: float
    nearest_expiry: Optional[datetime] = None
    currency: str
    last_updated: datetime
    meta: Meta


class SavingsOpportunity(BaseModel):
    """Savings opportunity item."""
    type: str  # "rightsizing", "idle", "sp_gaps", "ri_gaps"
    description: str
    potential_savings: float
    currency: str


class SavingsOpportunities(BaseModel):
    """Savings opportunities list."""
    opportunities: List[SavingsOpportunity]
    total_potential_savings: float
    currency: str
    last_updated: datetime


class MonthlySummary(BaseModel):
    """Monthly summary response."""
    top_services: RankedServiceList
    accounts: AccountList
    savings_plans: SavingsPlansCoverage
    reservations: ReservationCoverage
    credits: CreditsSummary
    savings_opportunities: SavingsOpportunities


class AnomalyItem(BaseModel):
    """Cost anomaly item."""
    severity: str  # "LOW", "MEDIUM", "HIGH"
    impact: float
    service: str
    description: str
    link: Optional[str] = None
    detected_date: datetime


class DataTransferItem(BaseModel):
    """Data transfer cost item."""
    usage_type: str
    cost: float
    currency: str


class FirstTimeChargeItem(BaseModel):
    """First-time charge item."""
    service: str
    cost: float
    currency: str
    date: datetime


class DailySummary(BaseModel):
    """Daily summary response."""
    anomalies: List[AnomalyItem]
    data_transfer: List[DataTransferItem]
    first_time_charges: List[FirstTimeChargeItem]
    last_updated: datetime
    meta: Meta


class BudgetAlert(BaseModel):
    """Budget alert/breach."""
    budget_name: str
    title: str
    snippet: str
    severity: str  # "LOW", "MEDIUM", "HIGH"
    breached: bool
    current_amount: float
    budget_limit: float
    percentage_used: float
    currency: str
    last_updated: datetime


class BudgetNotifications(BaseModel):
    """Budget notifications response."""
    alerts: List[BudgetAlert]
    last_updated: datetime
    meta: Meta


# Error response models
class ErrorResponse(BaseModel):
    """Error response."""
    error: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


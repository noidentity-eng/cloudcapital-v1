from typing import List
from pydantic import BaseModel


class TopService(BaseModel):
    name: str
    amount: float


class OverviewBasic(BaseModel):
    month_to_date: float
    projected_eom: float
    top_service: TopService


class CostUsageResponse(BaseModel):
    month_to_date: float
    top_service: TopService


class CostForecastResponse(BaseModel):
    projected_eom: float















from pydantic import BaseModel
from typing import Any, Dict

class Entitlements(BaseModel):
    plan: str
    trial_active: bool
    features: Dict[str, bool]
    seats: Dict[str, int]

class ApiResponse(BaseModel):
    data: Any
    meta: dict | None = None
    entitlements: Entitlements | None = None
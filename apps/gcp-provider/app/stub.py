from typing import Dict, Any
import structlog
from .models import OverviewBasic, TopService

logger = structlog.get_logger()


class GCPStub:
    """
    Stub implementation for GCP cost data
    """
    
    def get_basic_overview(self) -> Dict[str, Any]:
        """
        Return mock GCP cost data
        """
        logger.info("Returning stub GCP data")
        
        return {
            "month_to_date": 456.78,
            "projected_eom": 1234.56,
            "top_service": {
                "name": "Compute Engine",
                "amount": 234.56
            }
        }















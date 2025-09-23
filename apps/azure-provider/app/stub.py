from typing import Dict, Any
import structlog
from .models import OverviewBasic, TopService

logger = structlog.get_logger()


class AzureStub:
    """
    Stub implementation for Azure cost data
    """
    
    def get_basic_overview(self) -> Dict[str, Any]:
        """
        Return mock Azure cost data
        """
        logger.info("Returning stub Azure data")
        
        return {
            "month_to_date": 789.12,
            "projected_eom": 2345.67,
            "top_service": {
                "name": "Virtual Machines",
                "amount": 345.67
            }
        }















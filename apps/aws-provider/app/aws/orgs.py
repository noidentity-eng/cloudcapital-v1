"""AWS Organizations client for account name mapping."""

import boto3
from typing import Dict, Any, Optional
import structlog
from ..config import settings

logger = structlog.get_logger()


class OrgsClient:
    """AWS Organizations client."""
    
    def __init__(self, session: Optional[boto3.Session] = None):
        """Initialize Organizations client.
        
        Args:
            session: Optional boto3 session (for cross-account access)
        """
        if session:
            self.orgs_client = session.client('organizations', region_name=settings.AWS_REGION)
        else:
            self.orgs_client = boto3.client('organizations', region_name=settings.AWS_REGION)
    
    def get_account_names(self) -> Dict[str, str]:
        """Get mapping of account ID to account name.
        
        Returns:
            Dict mapping account_id -> account_name
        """
        try:
            logger.debug("Calling Organizations list_accounts",
                        region=getattr(self.orgs_client, '_client_config', {}).get('region_name'))
            
            response = self.orgs_client.list_accounts()
            
            logger.debug("Organizations response received",
                        response_keys=list(response.keys()) if response else None,
                        accounts_count=len(response.get('Accounts', [])) if response else 0)
            
            account_mapping = {}
            for account in response.get('Accounts', []):
                account_id = account.get('Id', '')
                account_name = account.get('Name', '')
                if account_id:
                    account_mapping[account_id] = account_name
            
            logger.info("Account names retrieved", 
                       count=len(account_mapping),
                       account_ids=list(account_mapping.keys())[:5])  # Show first 5 for debugging
            return account_mapping
            
        except Exception as e:
            logger.warning("Failed to get account names (may not have Organizations permissions)", 
                         error=str(e),
                         error_type=type(e).__name__,
                         region=getattr(self.orgs_client, '_client_config', {}).get('region_name'))
            return {}
    
    def get_account_name(self, account_id: str) -> Optional[str]:
        """Get account name for a specific account ID.
        
        Args:
            account_id: AWS account ID
            
        Returns:
            Account name if found, None otherwise
        """
        try:
            account_mapping = self.get_account_names()
            return account_mapping.get(account_id)
            
        except Exception as e:
            logger.warning("Failed to get account name", account_id=account_id, error=str(e))
            return None












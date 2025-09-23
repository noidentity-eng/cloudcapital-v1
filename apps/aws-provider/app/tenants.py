"""Multi-tenant configuration and role assumption."""

import boto3
import time
from typing import Optional, Dict, Any
from functools import lru_cache
import structlog
from .config import settings
from .schemas import TenantConfig

logger = structlog.get_logger()


class TenantManager:
    """Manages tenant configurations and role assumptions."""
    
    def __init__(self):
        """Initialize tenant manager."""
        self.ddb_client = boto3.client('dynamodb', region_name=settings.AWS_REGION)
        # Use DDB_TABLE env var if available, otherwise fall back to env-based naming
        import os
        self.table_name = os.getenv('DDB_TABLE', f"cloudcapital-core-{settings.PROVIDER_ENV}")
        
        # LRU cache for tenant configs (max 100 entries, 5 minute TTL)
        self._config_cache: Dict[str, tuple] = {}
        self._session_cache: Dict[str, tuple] = {}
        self._cache_ttl = 300  # 5 minutes
    
    def _is_cache_valid(self, cache_entry: tuple) -> bool:
        """Check if cache entry is still valid."""
        if not cache_entry:
            return False
        _, timestamp = cache_entry
        return time.time() - timestamp < self._cache_ttl
    
    def get_tenant_config(self, tenant_id: str) -> Optional[TenantConfig]:
        """Get tenant configuration from DynamoDB with caching.
        
        Args:
            tenant_id: Tenant identifier
            
        Returns:
            TenantConfig or None if not found
        """
        try:
            # Check cache first
            if tenant_id in self._config_cache:
                config, timestamp = self._config_cache[tenant_id]
                if self._is_cache_valid((config, timestamp)):
                    logger.debug("Tenant config cache hit", tenant_id=tenant_id)
                    return config
                else:
                    # Remove expired entry
                    del self._config_cache[tenant_id]
            
            # Fetch from DynamoDB
            logger.info("Fetching tenant config from DynamoDB", tenant_id=tenant_id)
            
            response = self.ddb_client.get_item(
                TableName=self.table_name,
                Key={
                    'PK': {'S': f'TENANT#{tenant_id}'},
                    'SK': {'S': 'CONFIG#v1'}
                }
            )
            
            if 'Item' not in response:
                logger.warning("Tenant config not found", tenant_id=tenant_id)
                return None
            
            # Convert DynamoDB item to dict
            item = {}
            for key, value in response['Item'].items():
                if 'S' in value:
                    item[key] = value['S']
                elif 'N' in value:
                    item[key] = value['N']
                elif 'BOOL' in value:
                    item[key] = value['BOOL']
            
            # Create TenantConfig object
            config = TenantConfig(**item)
            
            # Cache the result
            self._config_cache[tenant_id] = (config, time.time())
            
            logger.info("Tenant config loaded", tenant_id=tenant_id, tenant_name=config.tenant_name)
            return config
            
        except Exception as e:
            logger.error("Failed to get tenant config", tenant_id=tenant_id, error=str(e))
            return None
    
    def assume_tenant_role(self, config: TenantConfig) -> Optional[boto3.Session]:
        """Assume tenant role and return boto3 session.
        
        Args:
            config: Tenant configuration
            
        Returns:
            boto3.Session or None if assumption failed
        """
        try:
            # Check cache first
            cache_key = f"{config.tenant_id}:{config.role_arn}"
            if cache_key in self._session_cache:
                session, timestamp = self._session_cache[cache_key]
                if self._is_cache_valid((session, timestamp)):
                    logger.debug("Tenant session cache hit", tenant_id=config.tenant_id)
                    return session
                else:
                    # Remove expired entry
                    del self._session_cache[cache_key]
            
            # Assume role
            logger.info("Assuming tenant role", tenant_id=config.tenant_id, role_arn=config.role_arn)
            
            sts_client = boto3.client('sts', region_name=settings.AWS_REGION)
            
            response = sts_client.assume_role(
                RoleArn=config.role_arn,
                RoleSessionName=f"cc-{config.tenant_id}",
                ExternalId=config.external_id,
                DurationSeconds=3600  # 1 hour
            )
            
            # Create session with assumed role credentials
            session = boto3.Session(
                aws_access_key_id=response['Credentials']['AccessKeyId'],
                aws_secret_access_key=response['Credentials']['SecretAccessKey'],
                aws_session_token=response['Credentials']['SessionToken'],
                region_name=settings.AWS_REGION
            )
            
            # Cache the session
            self._session_cache[cache_key] = (session, time.time())
            
            logger.info("Tenant role assumed successfully", tenant_id=config.tenant_id)
            return session
            
        except Exception as e:
            logger.error("Failed to assume tenant role", 
                        tenant_id=config.tenant_id, 
                        role_arn=config.role_arn, 
                        error=str(e))
            return None
    
    def get_tenant_session(self, tenant_id: str) -> Optional[boto3.Session]:
        """Get tenant session (config + role assumption).
        
        Args:
            tenant_id: Tenant identifier
            
        Returns:
            boto3.Session or None if failed
        """
        config = self.get_tenant_config(tenant_id)
        if not config:
            return None
        
        return self.assume_tenant_role(config)
    
    def clear_cache(self, tenant_id: Optional[str] = None):
        """Clear cache for specific tenant or all tenants.
        
        Args:
            tenant_id: Specific tenant to clear, or None for all
        """
        if tenant_id:
            # Clear specific tenant
            self._config_cache.pop(tenant_id, None)
            # Clear sessions for this tenant
            keys_to_remove = [k for k in self._session_cache.keys() if k.startswith(f"{tenant_id}:")]
            for key in keys_to_remove:
                del self._session_cache[key]
            logger.info("Cache cleared for tenant", tenant_id=tenant_id)
        else:
            # Clear all
            self._config_cache.clear()
            self._session_cache.clear()
            logger.info("All tenant cache cleared")


# Global tenant manager instance
tenant_manager = TenantManager()


def get_tenant_config(tenant_id: str) -> Optional[TenantConfig]:
    """Get tenant configuration.
    
    Args:
        tenant_id: Tenant identifier
        
    Returns:
        TenantConfig or None if not found
    """
    return tenant_manager.get_tenant_config(tenant_id)


def assume_tenant_role(config: TenantConfig) -> Optional[boto3.Session]:
    """Assume tenant role.
    
    Args:
        config: Tenant configuration
        
    Returns:
        boto3.Session or None if failed
    """
    return tenant_manager.assume_tenant_role(config)


def get_tenant_session(tenant_id: str) -> Optional[boto3.Session]:
    """Get tenant session.
    
    Args:
        tenant_id: Tenant identifier
        
    Returns:
        boto3.Session or None if failed
    """
    return tenant_manager.get_tenant_session(tenant_id)

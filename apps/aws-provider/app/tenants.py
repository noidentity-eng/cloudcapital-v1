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
            logger.debug("Getting tenant config", 
                        tenant_id=tenant_id,
                        table_name=self.table_name,
                        cache_size=len(self._config_cache))
            
            # Check cache first
            if tenant_id in self._config_cache:
                config, timestamp = self._config_cache[tenant_id]
                if self._is_cache_valid((config, timestamp)):
                    logger.debug("Tenant config cache hit", 
                                tenant_id=tenant_id,
                                cache_age=time.time() - timestamp)
                    return config
                else:
                    # Remove expired entry
                    del self._config_cache[tenant_id]
                    logger.debug("Removed expired cache entry", tenant_id=tenant_id)
            
            # Fetch from DynamoDB
            logger.info("Fetching tenant config from DynamoDB", 
                       tenant_id=tenant_id,
                       table_name=self.table_name)
            
            ddb_key = {
                'PK': {'S': tenant_id},
                'SK': {'S': 'TENANT'}
            }
            
            logger.debug("DynamoDB get_item parameters",
                        tenant_id=tenant_id,
                        table_name=self.table_name,
                        key=ddb_key,
                        consistent_read=True)
            
            response = self.ddb_client.get_item(
                TableName=self.table_name,
                Key=ddb_key,
                ConsistentRead=True
            )
            
            logger.debug("DynamoDB response received",
                        tenant_id=tenant_id,
                        has_item='Item' in response,
                        response_keys=list(response.keys()) if response else None)
            
            if 'Item' not in response:
                logger.warning("Tenant config not found in DynamoDB", 
                              tenant_id=tenant_id,
                              table_name=self.table_name,
                              key=ddb_key)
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
            
            logger.debug("Converted DynamoDB item to dict",
                        tenant_id=tenant_id,
                        item_keys=list(item.keys()),
                        item_values={k: v for k, v in item.items() if k not in ['external_id']})  # Hide sensitive data
            
            # Create TenantConfig object
            config = TenantConfig(**item)
            
            # Cache the result
            self._config_cache[tenant_id] = (config, time.time())
            
            logger.info("Tenant config loaded successfully", 
                       tenant_id=tenant_id, 
                       tenant_name=config.tenant_name,
                       aws_account_id=config.aws_account_id,
                       role_arn=config.role_arn,
                       status=config.status)
            return config
            
        except Exception as e:
            logger.error("Failed to get tenant config", 
                        tenant_id=tenant_id, 
                        error=str(e),
                        error_type=type(e).__name__,
                        table_name=self.table_name)
            return None
    
    def assume_tenant_role(self, config: TenantConfig) -> Optional[boto3.Session]:
        """Assume tenant role and return boto3 session.
        
        Args:
            config: Tenant configuration
            
        Returns:
            boto3.Session or None if assumption failed
        """
        try:
            logger.debug("Starting tenant role assumption",
                        tenant_id=config.tenant_id,
                        role_arn=config.role_arn,
                        external_id=config.external_id,
                        aws_region=settings.AWS_REGION)
            
            # Check cache first
            cache_key = f"{config.tenant_id}:{config.role_arn}"
            if cache_key in self._session_cache:
                session, timestamp = self._session_cache[cache_key]
                if self._is_cache_valid((session, timestamp)):
                    logger.debug("Tenant session cache hit", 
                                tenant_id=config.tenant_id,
                                cache_age=time.time() - timestamp)
                    return session
                else:
                    # Remove expired entry
                    del self._session_cache[cache_key]
                    logger.debug("Removed expired session cache entry", tenant_id=config.tenant_id)
            
            # Assume role
            logger.info("Assuming tenant role", 
                       tenant_id=config.tenant_id, 
                       role_arn=config.role_arn,
                       external_id=config.external_id)
            
            sts_client = boto3.client('sts', region_name=settings.AWS_REGION)
            
            assume_role_params = {
                'RoleArn': config.role_arn,
                'RoleSessionName': f"cc-{config.tenant_id}",
                'ExternalId': config.external_id,
                'DurationSeconds': 3600  # 1 hour
            }
            
            logger.debug("STS AssumeRole parameters",
                        tenant_id=config.tenant_id,
                        sts_parameters=assume_role_params,
                        sts_region=settings.AWS_REGION)
            
            response = sts_client.assume_role(**assume_role_params)
            
            logger.debug("STS AssumeRole response received",
                        tenant_id=config.tenant_id,
                        response_keys=list(response.keys()) if response else None,
                        has_credentials='Credentials' in response if response else False)
            
            # Create session with assumed role credentials
            session = boto3.Session(
                aws_access_key_id=response['Credentials']['AccessKeyId'],
                aws_secret_access_key=response['Credentials']['SecretAccessKey'],
                aws_session_token=response['Credentials']['SessionToken'],
                region_name=settings.AWS_REGION
            )
            
            # Cache the session
            self._session_cache[cache_key] = (session, time.time())
            
            logger.info("Tenant role assumed successfully", 
                       tenant_id=config.tenant_id,
                       access_key_id=response['Credentials']['AccessKeyId'][:8] + "...",
                       expires_at=response['Credentials']['Expiration'].isoformat() if 'Expiration' in response['Credentials'] else None)
            return session
            
        except Exception as e:
            logger.error("Failed to assume tenant role", 
                        tenant_id=config.tenant_id, 
                        role_arn=config.role_arn,
                        external_id=config.external_id,
                        error=str(e),
                        error_type=type(e).__name__,
                        assume_role_params=assume_role_params if 'assume_role_params' in locals() else None)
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

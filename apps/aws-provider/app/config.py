import os
from typing import List, Optional
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Environment
    PROVIDER_ENV: str = "test"
    PORT: int = 8080
    LOG_LEVEL: str = "INFO"
    
    # AWS
    AWS_REGION: str = "us-east-1"
    DEFAULT_CURRENCY: str = "USD"
    CUSTOMER_ROLE_ARN: Optional[str] = None  # optional cross-account
    
    # DynamoDB Tables
    DDB_TABLE_TENANTS: str = "cloudcapital-aws-provider-test-tenants"
    DDB_TABLE_CACHED_COST: str = "cloudcapital-aws-provider-test-cached-cost"
    TENANTS_TABLE: str = "cloudcapital-core-test"  # Use BFF's table
    DDB_TABLE_NAME: str = "cloudcapital-core-test"  # Tenant metadata table
    
    # Provider Configuration
    PROVIDER_ACCOUNT_ID: Optional[str] = None
    PROVIDER_ROLE_NAME: Optional[str] = None
    
    # Cache TTL settings
    CACHE_TTL_SECONDS: int = 900      # 15 minutes
    ASSUME_ROLE_TTL_SECONDS: int = 900  # 15 minutes
    ALERTS_DEDUPE_TTL_SECONDS: int = 86400  # 24 hours
    
    # Tenant-specific settings
    DEFAULT_TENANT_ROLE_NAME: str = "CloudCapitalMonitoredRole"
    ASSUME_ROLE_SESSION_NAME: str = "cloudcapital-provider"
    ASSUME_ROLE_DURATION_SECONDS: int = 3600
    CRED_CACHE_TTL_SECONDS: int = 3300  # Must be <= duration seconds
    
    # Data source configuration (fallback defaults for single-tenant dev mode)
    DATASOURCE_MONTHLY: str = "CE"    # CUR or CE (fallback default)
    DATASOURCE_DAILY: str = "CE"      # CUR or CE (fallback default)
    
    # CUR / Athena (fallback defaults for single-tenant dev mode)
    ATHENA_DATABASE: Optional[str] = None
    ATHENA_TABLE: Optional[str] = None
    ATHENA_WORKGROUP: str = "primary"
    ATHENA_OUTPUT_S3_URI: Optional[str] = None  # s3://bucket/prefix/
    CUR_PAYER_ACCOUNT_ID: Optional[str] = None  # if aggregating org-wide
    CUR_TIMEZONE: str = "UTC"
    
    # JWT Validation
    JWT_JWKS_URL: Optional[str] = None
    JWT_AUDIENCE: str = "cloudcapital-provider"
    JWT_ISSUER: str = "cloudcapital-bff"
    
    # Kill Switch Flags
    ENABLE_COST_EXPLORER: bool = True
    ENABLE_CACHING: bool = True
    ENABLE_MULTI_TENANT: bool = True
    ENABLE_HOTSPOT_DETECTION: bool = True
    ENABLE_ALERT_GENERATION: bool = True
    
    class Config:
        env_file = ".env.test"
        case_sensitive = False


settings = Settings()


@lru_cache()
def get_settings() -> Settings:
    return Settings()



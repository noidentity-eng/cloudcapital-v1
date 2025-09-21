import os
from typing import List, Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Environment
    ENV: str = "test"
    PORT: int = 8080
    LOG_LEVEL: str = "INFO"
    
    # AWS
    AWS_REGION: str = "us-east-1"
    DEFAULT_CURRENCY: str = "USD"
    CUSTOMER_ROLE_ARN: Optional[str] = None  # optional cross-account
    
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
    
    # Cache TTL settings
    CACHE_TTL_BASIC: int = 900      # 15 minutes
    CACHE_TTL_MONTHLY: int = 1800   # 30 minutes
    CACHE_TTL_DAILY: int = 900      # 15 minutes
    CACHE_TTL_NOTIFS: int = 300     # 5 minutes
    
    class Config:
        env_file = ".env.test"
        case_sensitive = False


settings = Settings()




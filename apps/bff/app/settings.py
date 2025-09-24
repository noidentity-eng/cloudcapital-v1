from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Make optional with defaults; we validate at startup where needed
    PROVIDER_BASE_URL: Optional[AnyHttpUrl] = None
    PROVIDER_HOST_HEADER: Optional[str] = None
    EVENTBRIDGE_BUS_ARN: Optional[str] = None

    class Config:
        case_sensitive = True

settings = Settings()

import os
from typing import List
from pydantic import BaseSettings


class Settings(BaseSettings):
    # Environment
    env: str = "test"
    port: int = 8083
    log_level: str = "INFO"
    
    class Config:
        env_file = ".env.test"
        case_sensitive = False


settings = Settings()















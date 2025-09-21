from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    ENV: str = "test"
    PORT: int = 8080
    LOG_LEVEL: str = "INFO"
    AWS_REGION: str = "us-east-1"

    # Cognito
    COGNITO_REGION: str
    COGNITO_USER_POOL_ID: str
    COGNITO_APP_CLIENT_ID: str

    # Data plane
    AWS_PROVIDER_URL: str  # http://<aws-provider-internal-alb>
    DDB_TABLE: str = "cloudcapital-core-test"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # Plans / trials
    PLAN_DEFAULT: str = "basic"
    TRIAL_DAYS: int = 30
    ONE_DEVICE_ONLY: bool = True

    # Caching
    JWKS_TTL: int = 3600   # sec
    PROVIDER_TTL_BASIC: int = 300
    PROVIDER_TTL_MONTHLY: int = 900
    PROVIDER_TTL_DAILY: int = 900
    PROVIDER_TTL_NOTIFS: int = 180

    class Config:
        env_file = ".env"

settings = Settings()
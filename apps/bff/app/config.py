import os
import base64
from typing import Optional
from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings
from cryptography.hazmat.primitives import serialization

class Settings(BaseSettings):
    # Environment
    BFF_ENV: str = "test"
    PORT: int = 8080
    LOG_LEVEL: str = "INFO"
    APP_VERSION: str = Field(default="unknown", description="Application version/build identifier")
    
    # Inbound (Cognito) configuration
    COGNITO_REGION: str = Field(..., description="AWS Cognito region")
    COGNITO_USER_POOL_ID: str = Field(..., description="Cognito User Pool ID")
    COGNITO_AUDIENCE: str = Field(..., description="Cognito App Client ID for ID tokens")
    COGNITO_TOKEN_TYPE: str = Field(default="id", description="Token type to validate (id or access)")
    COGNITO_CLOCK_SKEW_S: int = Field(default=60, description="Clock skew tolerance in seconds")
    AUTH_REQUIRED: bool = Field(default=False, description="Require authentication for protected routes")
    
    # Outbound (Provider) configuration
    PROVIDER_BASE_URL: HttpUrl = Field(..., description="AWS Provider ALB URL")
    PROVIDER_AUD: str = Field(default="cloudcapital-provider", description="JWT audience for provider")
    
    # JWT configuration
    JWT_PRIVATE_KEY_PEM_BASE64: str = Field(..., description="Base64 encoded RSA private key")
    JWT_KID: str = Field(default="bff-1", description="JWT key identifier")
    JWT_ISS: str = Field(default="https://bff.cloudcapital.test", description="JWT issuer")
    
    # Timeout configuration
    PROVIDER_TIMEOUT_MS: int = Field(default=350, description="Default provider timeout in ms")
    RETRY_BACKOFF_MIN_MS: int = Field(default=50, description="Minimum retry backoff in ms")
    RETRY_BACKOFF_MAX_MS: int = Field(default=150, description="Maximum retry backoff in ms")
    
    # Cached decoded private key
    _private_key_pem: Optional[str] = None
    _private_key: Optional[object] = None
    
    class Config:
        env_file = ".env.test"
        case_sensitive = True
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Decode base64 PEM at startup
        try:
            self._private_key_pem = base64.b64decode(self.JWT_PRIVATE_KEY_PEM_BASE64).decode('utf-8')
            self._private_key = serialization.load_pem_private_key(
                self._private_key_pem.encode(),
                password=None
            )
        except Exception as e:
            raise ValueError(f"Failed to decode JWT_PRIVATE_KEY_PEM_BASE64: {e}")
    
    @property
    def private_key_pem(self) -> str:
        """Get the decoded private key PEM"""
        if self._private_key_pem is None:
            raise ValueError("Private key not initialized")
        return self._private_key_pem
    
    @property
    def private_key(self):
        """Get the cryptography private key object"""
        if self._private_key is None:
            raise ValueError("Private key not initialized")
        return self._private_key
    
    @property
    def cognito_jwks_url(self) -> str:
        """Get the Cognito JWKS URL"""
        return f"https://cognito-idp.{self.COGNITO_REGION}.amazonaws.com/{self.COGNITO_USER_POOL_ID}/.well-known/jwks.json"
    
    @property
    def cognito_iss(self) -> str:
        """Get the Cognito issuer URL"""
        return f"https://cognito-idp.{self.COGNITO_REGION}.amazonaws.com/{self.COGNITO_USER_POOL_ID}"

settings = Settings()
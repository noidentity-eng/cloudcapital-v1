"""Security utilities for tenant management and JWT validation."""

import hashlib
import secrets
import time
from typing import Dict, Optional, Any
from datetime import datetime, timezone
import structlog
import jwt
import requests
from functools import lru_cache

from ..config import settings

logger = structlog.get_logger()


class Argon2Hasher:
    """Argon2id hashing for ExternalId storage."""
    
    def __init__(self):
        try:
            from argon2 import PasswordHasher
            self.hasher = PasswordHasher(
                memory_cost=65536,  # 64 MB
                time_cost=3,        # 3 iterations
                parallelism=1,      # 1 thread
                hash_len=32,        # 32 bytes
                salt_len=16         # 16 bytes
            )
        except ImportError:
            logger.error("argon2-cffi not installed. Install with: pip install argon2-cffi")
            raise
    
    def hash_external_id(self, external_id: str) -> Dict[str, str]:
        """Hash ExternalId with Argon2id and return hash + salt info."""
        try:
            # Generate random salt
            salt = secrets.token_hex(16)  # 32 hex chars = 16 bytes
            
            # Hash with Argon2id
            hash_result = self.hasher.hash(external_id + salt)
            
            # Extract hash and salt from the result
            # Argon2 format: $argon2id$v=19$m=65536,t=3,p=1$salt$hash
            parts = hash_result.split('$')
            if len(parts) >= 5:
                salt_b64 = parts[4]
                hash_b64 = parts[5]
            else:
                raise ValueError("Invalid Argon2 hash format")
            
            return {
                'external_id_hash': hash_b64,
                'salt': salt_b64,
                'algo': 'argon2id-64MBx3p1',
                'created_at': datetime.now(timezone.utc).isoformat()
            }
        except Exception as e:
            logger.error("Failed to hash ExternalId", error=str(e))
            raise
    
    def verify_external_id(self, external_id: str, stored_hash: str, salt: str) -> bool:
        """Verify ExternalId against stored hash."""
        try:
            # Reconstruct the full hash string
            full_hash = f"$argon2id$v=19$m=65536,t=3,p=1${salt}${stored_hash}"
            
            # Verify
            return self.hasher.verify(full_hash, external_id + salt)
        except Exception as e:
            logger.error("Failed to verify ExternalId", error=str(e))
            return False


class STSSessionCache:
    """In-memory LRU cache for STS AssumeRole sessions."""
    
    def __init__(self, max_size: int = 1000):
        self.max_size = max_size
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._access_times: Dict[str, float] = {}
    
    def get_session(self, tenant_id: str) -> Optional[Dict[str, Any]]:
        """Get cached STS session for tenant."""
        if tenant_id not in self._cache:
            return None
        
        # Check if session is expired
        session = self._cache[tenant_id]
        if time.time() > session['expire_at']:
            self._remove_session(tenant_id)
            return None
        
        # Update access time for LRU
        self._access_times[tenant_id] = time.time()
        return session
    
    def put_session(self, tenant_id: str, credentials: Dict[str, Any], ttl_seconds: int):
        """Cache STS session for tenant."""
        # Add jitter to TTL (±10%)
        jitter = int(ttl_seconds * 0.1 * (2 * secrets.randbelow(1000) / 1000 - 1))
        actual_ttl = max(60, ttl_seconds + jitter)  # Minimum 1 minute
        
        expire_at = time.time() + actual_ttl
        
        session = {
            'credentials': credentials,
            'expire_at': expire_at,
            'created_at': time.time()
        }
        
        # Evict LRU if at capacity
        if len(self._cache) >= self.max_size:
            self._evict_lru()
        
        self._cache[tenant_id] = session
        self._access_times[tenant_id] = time.time()
        
        logger.info("Cached STS session", tenant_id=tenant_id, ttl_seconds=actual_ttl)
    
    def _remove_session(self, tenant_id: str):
        """Remove session from cache."""
        self._cache.pop(tenant_id, None)
        self._access_times.pop(tenant_id, None)
    
    def _evict_lru(self):
        """Evict least recently used session."""
        if not self._access_times:
            return
        
        lru_tenant = min(self._access_times.items(), key=lambda x: x[1])[0]
        self._remove_session(lru_tenant)
        logger.info("Evicted LRU session", tenant_id=lru_tenant)
    
    def clear_expired(self):
        """Clear all expired sessions."""
        current_time = time.time()
        expired_tenants = [
            tenant_id for tenant_id, session in self._cache.items()
            if current_time > session['expire_at']
        ]
        
        for tenant_id in expired_tenants:
            self._remove_session(tenant_id)
        
        if expired_tenants:
            logger.info("Cleared expired sessions", count=len(expired_tenants))


class JWTValidator:
    """JWT validation for BFF↔Provider authentication."""
    
    def __init__(self, jwks_url: str, audience: str, issuer: str):
        self.jwks_url = jwks_url
        self.audience = audience
        self.issuer = issuer
        self._jwks_cache: Optional[Dict[str, Any]] = None
        self._jwks_cache_time: float = 0
        self._jwks_ttl = 600  # 10 minutes
    
    @lru_cache(maxsize=100)
    def _get_jwks(self) -> Dict[str, Any]:
        """Get JWKS with caching."""
        current_time = time.time()
        
        # Check if cache is valid
        if (self._jwks_cache and 
            current_time - self._jwks_cache_time < self._jwks_ttl):
            return self._jwks_cache
        
        try:
            response = requests.get(self.jwks_url, timeout=10)
            response.raise_for_status()
            self._jwks_cache = response.json()
            self._jwks_cache_time = current_time
            logger.info("Refreshed JWKS cache")
            return self._jwks_cache
        except Exception as e:
            logger.error("Failed to fetch JWKS", error=str(e))
            if self._jwks_cache:
                logger.warning("Using stale JWKS cache")
                return self._jwks_cache
            raise
    
    def validate_jwt(self, token: str) -> Optional[Dict[str, Any]]:
        """Validate JWT token and return claims."""
        try:
            # Decode header to get key ID
            header = jwt.get_unverified_header(token)
            kid = header.get('kid')
            if not kid:
                logger.error("JWT missing key ID")
                return None
            
            # Get JWKS
            jwks = self._get_jwks()
            
            # Find the key
            key = None
            for jwk in jwks.get('keys', []):
                if jwk.get('kid') == kid:
                    key = jwt.algorithms.RSAAlgorithm.from_jwk(jwk)
                    break
            
            if not key:
                logger.error("JWT key not found in JWKS", kid=kid)
                return None
            
            # Decode and validate token
            payload = jwt.decode(
                token,
                key,
                algorithms=['RS256'],
                audience=self.audience,
                issuer=self.issuer,
                options={
                    'verify_exp': True,
                    'verify_nbf': True,
                    'verify_aud': True,
                    'verify_iss': True
                }
            )
            
            # Validate required claims
            if 'tenant_id' not in payload:
                logger.error("JWT missing tenant_id claim")
                return None
            
            logger.info("JWT validated successfully", tenant_id=payload.get('tenant_id'))
            return payload
            
        except jwt.ExpiredSignatureError:
            logger.error("JWT token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.error("Invalid JWT token", error=str(e))
            return None
        except Exception as e:
            logger.error("JWT validation failed", error=str(e))
            return None


class TenantAllowlist:
    """Tenant allowlist validation."""
    
    def __init__(self, ddb_client, table_name: str):
        self.ddb_client = ddb_client
        self.table_name = table_name
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_ttl = 300  # 5 minutes
        self._cache_times: Dict[str, float] = {}
    
    def is_tenant_allowed(self, tenant_id: str) -> bool:
        """Check if tenant is in allowlist and active."""
        current_time = time.time()
        
        # Check cache first
        if (tenant_id in self._cache and 
            current_time - self._cache_times.get(tenant_id, 0) < self._cache_ttl):
            tenant_config = self._cache[tenant_id]
            return tenant_config.get('status') == 'active'
        
        try:
            # Query DynamoDB
            response = self.ddb_client.get_item(
                TableName=self.table_name,
                Key={
                    'PK': {'S': f'TENANT#{tenant_id}'}
                }
            )
            
            if 'Item' not in response:
                logger.warning("Tenant not found in allowlist", tenant_id=tenant_id)
                return False
            
            # Parse tenant config
            item = response['Item']
            tenant_config = {
                'tenant_id': item['PK']['S'].replace('TENANT#', ''),
                'status': item.get('status', {}).get('S', 'inactive'),
                'role_arn': item.get('role_arn', {}).get('S', ''),
                'external_id_hash': item.get('external_id_hash', {}).get('S', ''),
                'salt': item.get('salt', {}).get('S', ''),
                'algo': item.get('algo', {}).get('S', ''),
                'created_at': item.get('created_at', {}).get('S', ''),
                'updated_at': item.get('updated_at', {}).get('S', '')
            }
            
            # Cache the result
            self._cache[tenant_id] = tenant_config
            self._cache_times[tenant_id] = current_time
            
            is_active = tenant_config['status'] == 'active'
            logger.info("Tenant allowlist check", 
                       tenant_id=tenant_id, 
                       status=tenant_config['status'],
                       allowed=is_active)
            
            return is_active
            
        except Exception as e:
            logger.error("Failed to check tenant allowlist", 
                        tenant_id=tenant_id, error=str(e))
            return False


# Global instances
argon2_hasher = Argon2Hasher()
sts_session_cache = STSSessionCache()
jwt_validator = None  # Will be initialized with config
tenant_allowlist = None  # Will be initialized with DDB client

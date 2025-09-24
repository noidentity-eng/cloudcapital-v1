import time
import boto3
from botocore.exceptions import ClientError
from app.config import get_settings
import structlog

logger = structlog.get_logger()

class _CachedCreds:
    __slots__ = ("access_key", "secret_key", "session_token", "expires_at")
    def __init__(self, ak, sk, tok, expires_at):
        self.access_key = ak
        self.secret_key = sk
        self.session_token = tok
        self.expires_at = expires_at

# In-proc cache keyed by tenant_id
_ASSUMED_CACHE: dict[str, _CachedCreds] = {}

def _now() -> float:
    return time.time()

def _build_role_arn(aws_account_id: str, role_name: str) -> str:
    return f"arn:aws:iam::{aws_account_id}:role/{role_name}"

def assume_for_tenant(tenant: dict) -> dict:
    """
    Returns dict: { 'aws_access_key_id', 'aws_secret_access_key', 'aws_session_token' }
    Uses simple TTL cache to reduce STS calls.
    """
    settings = get_settings()
    tenant_id = tenant["tenant_id"]
    
    logger.debug("Starting AssumeRole process", 
                tenant_id=tenant_id,
                tenant_data=tenant,
                cache_size=len(_ASSUMED_CACHE))
    
    cached = _ASSUMED_CACHE.get(tenant_id)
    if cached and cached.expires_at - 30 > _now():  # 30s safety buffer
        logger.debug("Using cached credentials", 
                    tenant_id=tenant_id,
                    expires_at=cached.expires_at,
                    current_time=_now())
        return {
            "aws_access_key_id": cached.access_key,
            "aws_secret_access_key": cached.secret_key,
            "aws_session_token": cached.session_token,
        }

    role_arn = tenant.get("role_arn")
    role_name = tenant.get("role_name") or settings.default_tenant_role_name
    if not role_arn:
        role_arn = _build_role_arn(tenant["aws_account_id"], role_name)

    logger.debug("Building AssumeRole parameters",
                tenant_id=tenant_id,
                role_arn=role_arn,
                role_name=role_name,
                aws_account_id=tenant.get("aws_account_id"),
                external_id=tenant.get("external_id"),
                session_name=settings.assume_role_session_name,
                duration_seconds=settings.assume_role_duration_seconds,
                aws_region=settings.aws_region)

    sts = boto3.client("sts", region_name=settings.aws_region)
    
    assume_role_params = {
        "RoleArn": role_arn,
        "RoleSessionName": settings.assume_role_session_name,
        "ExternalId": tenant["external_id"],
        "DurationSeconds": settings.assume_role_duration_seconds,
    }
    
    logger.debug("Calling STS AssumeRole",
                tenant_id=tenant_id,
                sts_parameters=assume_role_params,
                sts_region=settings.aws_region)
    
    try:
        resp = sts.assume_role(**assume_role_params)
        logger.info("AssumeRole successful",
                   tenant_id=tenant_id,
                   role_arn=role_arn,
                   response_keys=list(resp.keys()) if resp else None)
    except ClientError as e:
        logger.error("AssumeRole failed",
                    tenant_id=tenant_id,
                    role_arn=role_arn,
                    error_code=e.response.get('Error', {}).get('Code'),
                    error_message=e.response.get('Error', {}).get('Message'),
                    full_error_response=e.response,
                    assume_role_params=assume_role_params)
        raise PermissionError(f"AssumeRole failed for {tenant_id} ({role_arn}): {e}") from e
    except Exception as e:
        logger.error("Unexpected error during AssumeRole",
                    tenant_id=tenant_id,
                    role_arn=role_arn,
                    error_type=type(e).__name__,
                    error_message=str(e),
                    assume_role_params=assume_role_params)
        raise

    c = resp["Credentials"]
    expires = c["Expiration"].timestamp()
    creds = _CachedCreds(
        ak=c["AccessKeyId"],
        sk=c["SecretAccessKey"],
        tok=c["SessionToken"],
        expires_at=min(expires, _now() + settings.cred_cache_ttl_seconds),
    )
    _ASSUMED_CACHE[tenant_id] = creds
    
    logger.info("Credentials cached successfully",
               tenant_id=tenant_id,
               access_key_id=c["AccessKeyId"][:8] + "...",  # Only show first 8 chars for security
               expires_at=expires,
               cache_ttl=settings.cred_cache_ttl_seconds)
    
    return {
        "aws_access_key_id": creds.access_key,
        "aws_secret_access_key": creds.secret_key,
        "aws_session_token": creds.session_token,
    }

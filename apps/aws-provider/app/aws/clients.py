import boto3
from app.config import get_settings
import structlog

logger = structlog.get_logger()

def ce_client_from_creds(creds: dict):
    region = get_settings().aws_region
    
    logger.debug("Creating Cost Explorer client with assumed credentials",
                region=region,
                access_key_id=creds.get("aws_access_key_id", "")[:8] + "..." if creds.get("aws_access_key_id") else None,
                has_secret_key=bool(creds.get("aws_secret_access_key")),
                has_session_token=bool(creds.get("aws_session_token")))
    
    client = boto3.client(
        "ce",
        region_name=region,
        aws_access_key_id=creds["aws_access_key_id"],
        aws_secret_access_key=creds["aws_secret_access_key"],
        aws_session_token=creds["aws_session_token"],
    )
    
    logger.debug("Cost Explorer client created successfully",
                region=region,
                client_region=getattr(client, '_client_config', {}).get('region_name'))
    
    return client

def s3_client_from_creds(creds: dict):
    region = get_settings().aws_region
    
    logger.debug("Creating S3 client with assumed credentials",
                region=region,
                access_key_id=creds.get("aws_access_key_id", "")[:8] + "..." if creds.get("aws_access_key_id") else None)
    
    client = boto3.client(
        "s3",
        region_name=region,
        aws_access_key_id=creds["aws_access_key_id"],
        aws_secret_access_key=creds["aws_secret_access_key"],
        aws_session_token=creds["aws_session_token"],
    )
    
    logger.debug("S3 client created successfully", region=region)
    return client

def orgs_client_from_creds(creds: dict):
    region = get_settings().aws_region
    
    logger.debug("Creating Organizations client with assumed credentials",
                region=region,
                access_key_id=creds.get("aws_access_key_id", "")[:8] + "..." if creds.get("aws_access_key_id") else None)
    
    client = boto3.client(
        "organizations",
        region_name=region,
        aws_access_key_id=creds["aws_access_key_id"],
        aws_secret_access_key=creds["aws_secret_access_key"],
        aws_session_token=creds["aws_session_token"],
    )
    
    logger.debug("Organizations client created successfully", region=region)
    return client

def budgets_client_from_creds(creds: dict):
    region = get_settings().aws_region
    return boto3.client(
        "budgets",
        region_name=region,
        aws_access_key_id=creds["aws_access_key_id"],
        aws_secret_access_key=creds["aws_secret_access_key"],
        aws_session_token=creds["aws_session_token"],
    )

def athena_client_from_creds(creds: dict):
    region = get_settings().aws_region
    return boto3.client(
        "athena",
        region_name=region,
        aws_access_key_id=creds["aws_access_key_id"],
        aws_secret_access_key=creds["aws_secret_access_key"],
        aws_session_token=creds["aws_session_token"],
    )

def glue_client_from_creds(creds: dict):
    region = get_settings().aws_region
    return boto3.client(
        "glue",
        region_name=region,
        aws_access_key_id=creds["aws_access_key_id"],
        aws_secret_access_key=creds["aws_secret_access_key"],
        aws_session_token=creds["aws_session_token"],
    )

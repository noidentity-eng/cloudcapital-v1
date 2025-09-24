import os
import base64
import secrets
from datetime import datetime
from typing import Optional, Dict, Any
import boto3
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.auth import get_current_user, get_current_user_optional
from app.config import settings

router = APIRouter(prefix="/provider/tenants", tags=["tenants"])

# DynamoDB client
ddb = boto3.resource('dynamodb')
tenants_table = ddb.Table(settings.TENANTS_TABLE)

# Pydantic models
class ExternalIdResponse(BaseModel):
    external_id: str
    trust_policy: Dict[str, Any]
    tenant_handoff_files: Dict[str, str]

class TenantResponse(BaseModel):
    tenant_id: str
    external_id: str  # masked
    role_arn: Optional[str] = None
    aws_account_id: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

class RotateExternalIdResponse(BaseModel):
    external_id: str
    trust_policy: Dict[str, Any]
    tenant_handoff_files: Dict[str, str]

# Helper functions
def _mask(external_id: str) -> str:
    """Mask external ID: first 4 + last 4 characters"""
    if len(external_id) < 8:
        return "***"
    return f"{external_id[:4]}***{external_id[-4:]}"

def _gen_external_id() -> str:
    """Generate 32 bytes random, base64url encoded (no padding)"""
    random_bytes = secrets.token_bytes(32)
    encoded = base64.urlsafe_b64encode(random_bytes).decode('ascii')
    # Remove padding '=' characters
    return encoded.rstrip('=')

def _trust_policy_snippet(external_id: str) -> Dict[str, Any]:
    """Generate trust policy JSON snippet"""
    return {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {
                    "AWS": f"arn:aws:iam::{settings.PROVIDER_ACCOUNT_ID}:role/{settings.PROVIDER_ROLE_NAME}"
                },
                "Action": "sts:AssumeRole",
                "Condition": {
                    "StringEquals": {
                        "sts:ExternalId": external_id
                    }
                }
            }
        ]
    }

def _get_tenant_handoff_files() -> Dict[str, str]:
    """Get tenant handoff file paths and provider bus ARN"""
    return {
        "trust_policy_template_path": "/docs/tenant-handoff/TRUST_POLICY_TEMPLATE.json",
        "eventbridge_tf_path": "/docs/tenant-handoff/eventbridge_rule.tf",
        "provider_bus_arn": f"arn:aws:events:{settings.AWS_REGION}:{settings.PROVIDER_ACCOUNT_ID}:event-bus/cloudcapital-test-event-bus"
    }

# Routes
@router.post("/{tenant_id}/external-id", response_model=ExternalIdResponse)
async def create_external_id(
    tenant_id: str,
    current_user: Optional[dict] = Depends(get_current_user_optional)
):
    """Create external ID if missing; return id + trust policy JSON"""
    
    if not settings.PROVIDER_ACCOUNT_ID or not settings.PROVIDER_ROLE_NAME:
        raise HTTPException(
            status_code=500, 
            detail="Provider configuration missing: PROVIDER_ACCOUNT_ID or PROVIDER_ROLE_NAME not set"
        )
    
    try:
        # Check if tenant exists
        response = tenants_table.get_item(Key={'PK': tenant_id})
        
        if 'Item' in response:
            # Tenant exists, return existing external_id
            existing_external_id = response['Item'].get('external_id')
            if existing_external_id:
                return ExternalIdResponse(
                    external_id=existing_external_id,
                    trust_policy=_trust_policy_snippet(existing_external_id),
                    tenant_handoff_files=_get_tenant_handoff_files()
                )
        
        # Generate new external_id
        external_id = _gen_external_id()
        now = datetime.utcnow().isoformat() + 'Z'
        
        # Create or update tenant with external_id
        tenants_table.put_item(
            Item={
                'PK': tenant_id,
                'tenant_id': tenant_id,
                'external_id': external_id,
                'created_at': now,
                'updated_at': now
            },
            ConditionExpression='attribute_not_exists(PK) OR attribute_not_exists(external_id)'
        )
        
        return ExternalIdResponse(
            external_id=external_id,
            trust_policy=_trust_policy_snippet(external_id),
            tenant_handoff_files=_get_tenant_handoff_files()
        )
        
    except tenants_table.meta.client.exceptions.ConditionalCheckFailedException:
        # Item exists with external_id, get it
        response = tenants_table.get_item(Key={'PK': tenant_id})
        existing_external_id = response['Item'].get('external_id')
        return ExternalIdResponse(
            external_id=existing_external_id,
            trust_policy=_trust_policy_snippet(existing_external_id),
            tenant_handoff_files=_get_tenant_handoff_files()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create external ID: {str(e)}")

@router.post("/{tenant_id}/rotate-external-id", response_model=RotateExternalIdResponse)
async def rotate_external_id(
    tenant_id: str,
    current_user: Optional[dict] = Depends(get_current_user_optional)
):
    """Rotate external ID; return new id + trust policy JSON"""
    
    if not settings.PROVIDER_ACCOUNT_ID or not settings.PROVIDER_ROLE_NAME:
        raise HTTPException(
            status_code=500, 
            detail="Provider configuration missing: PROVIDER_ACCOUNT_ID or PROVIDER_ROLE_NAME not set"
        )
    
    try:
        # Generate new external_id
        new_external_id = _gen_external_id()
        now = datetime.utcnow().isoformat() + 'Z'
        
        # Update tenant with new external_id
        tenants_table.update_item(
            Key={'PK': tenant_id},
            UpdateExpression='SET external_id = :new_id, updated_at = :now',
            ExpressionAttributeValues={
                ':new_id': new_external_id,
                ':now': now
            },
            ConditionExpression='attribute_exists(tenant_id)'
        )
        
        return RotateExternalIdResponse(
            external_id=new_external_id,
            trust_policy=_trust_policy_snippet(new_external_id),
            tenant_handoff_files=_get_tenant_handoff_files()
        )
        
    except tenants_table.meta.client.exceptions.ConditionalCheckFailedException:
        raise HTTPException(status_code=404, detail="Tenant not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to rotate external ID: {str(e)}")

@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: str,
    current_user: Optional[dict] = Depends(get_current_user_optional)
):
    """Get tenant info with masked external_id + metadata"""
    
    try:
        response = tenants_table.get_item(Key={'PK': tenant_id})
        
        if 'Item' not in response:
            raise HTTPException(status_code=404, detail="Tenant not found")
        
        item = response['Item']
        external_id = item.get('external_id', '')
        
        return TenantResponse(
            tenant_id=tenant_id,
            external_id=_mask(external_id) if external_id else '',
            role_arn=item.get('role_arn'),
            aws_account_id=item.get('aws_account_id'),
            created_at=item.get('created_at'),
            updated_at=item.get('updated_at')
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get tenant: {str(e)}")

#!/usr/bin/env python3
"""
Test script to demonstrate debug logging for AWS provider service.
This script shows how to test the debug logging with the failing tenant_id.
"""

import os
import sys
import asyncio
import structlog
from datetime import datetime

# Add the app directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app.config import settings
from app.tenants import get_tenant_config, get_tenant_session
from app.aws.assume import assume_for_tenant
from app.aws.ce_client import CeClient

# Configure structured logging for testing
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

async def test_tenant_debug_logging():
    """Test debug logging for the failing tenant_id."""
    
    # The failing tenant_id from your error
    failing_tenant_id = "t_74f844b8-9001-706d-2266-52d5b8883256"
    
    print(f"Testing debug logging for tenant: {failing_tenant_id}")
    print("=" * 80)
    
    try:
        # Step 1: Test tenant config retrieval
        logger.info("Step 1: Testing tenant config retrieval")
        tenant_config = get_tenant_config(failing_tenant_id)
        
        if not tenant_config:
            logger.error("Tenant config not found", tenant_id=failing_tenant_id)
            return
        
        logger.info("Tenant config retrieved successfully",
                   tenant_id=tenant_config.tenant_id,
                   aws_account_id=tenant_config.aws_account_id,
                   role_arn=tenant_config.role_arn,
                   status=tenant_config.status)
        
        # Step 2: Test role assumption
        logger.info("Step 2: Testing role assumption")
        tenant_session = get_tenant_session(failing_tenant_id)
        
        if not tenant_session:
            logger.error("Failed to get tenant session", tenant_id=failing_tenant_id)
            return
        
        logger.info("Tenant session created successfully", tenant_id=failing_tenant_id)
        
        # Step 3: Test AWS service calls
        logger.info("Step 3: Testing AWS service calls")
        ce_client = CeClient(session=tenant_session)
        
        # Test a simple Cost Explorer call
        logger.info("Testing Cost Explorer get_cost_mtd call")
        mtd_cost = ce_client.get_cost_mtd()
        logger.info("Cost Explorer call successful", mtd_cost=mtd_cost)
        
    except Exception as e:
        logger.error("Test failed", 
                    error=str(e),
                    error_type=type(e).__name__,
                    tenant_id=failing_tenant_id)

def test_assume_role_directly():
    """Test AssumeRole directly with debug logging."""
    
    failing_tenant_id = "t_74f844b8-9001-706d-2266-52d5b8883256"
    
    print(f"Testing AssumeRole directly for tenant: {failing_tenant_id}")
    print("=" * 80)
    
    # This would be the tenant data from DynamoDB
    # You'll need to replace this with actual data from your DynamoDB table
    tenant_data = {
        "tenant_id": failing_tenant_id,
        "aws_account_id": "941377115419",  # From your error message
        "external_id": "your-external-id-here",  # Replace with actual external ID
        "role_name": "CloudCapitalMonitoredRole"
    }
    
    try:
        logger.info("Testing AssumeRole with tenant data", tenant_data=tenant_data)
        credentials = assume_for_tenant(tenant_data)
        logger.info("AssumeRole successful", 
                   access_key_id=credentials.get("aws_access_key_id", "")[:8] + "...")
        
    except Exception as e:
        logger.error("AssumeRole failed", 
                   error=str(e),
                   error_type=type(e).__name__,
                   tenant_data=tenant_data)

if __name__ == "__main__":
    print("AWS Provider Debug Logging Test")
    print("=" * 80)
    print(f"Timestamp: {datetime.now().isoformat()}")
    print(f"Settings: AWS_REGION={settings.AWS_REGION}")
    print(f"Settings: DDB_TABLE_TENANTS={settings.DDB_TABLE_TENANTS}")
    print("=" * 80)
    
    # Test 1: Direct AssumeRole test
    test_assume_role_directly()
    
    print("\n" + "=" * 80)
    
    # Test 2: Full tenant flow test
    asyncio.run(test_tenant_debug_logging())
    
    print("\n" + "=" * 80)
    print("Debug logging test completed!")
    print("Check the JSON logs above for detailed debugging information.")

"""Unit tests for tenant DDB operations."""

import pytest
from unittest.mock import Mock, patch
from botocore.exceptions import ClientError
from app.tenants.ddb import get_tenant_record


class TestTenantDDB:
    
    def test_get_tenant_record_success(self):
        """Test successful tenant record retrieval."""
        mock_item = {
            'tenant_id': {'S': 'test-tenant-123'},
            'aws_account_id': {'S': '123456789012'},
            'external_id': {'S': 'ext-123'},
            'role_name': {'S': 'CloudCapitalMonitoredRole'},
            'role_arn': {'S': 'arn:aws:iam::123456789012:role/CloudCapitalMonitoredRole'},
            'status': {'S': 'ACTIVE'}
        }
        
        mock_response = {'Item': mock_item}
        
        with patch('app.tenants.ddb.boto3.client') as mock_boto:
            mock_ddb = Mock()
            mock_ddb.get_item.return_value = mock_response
            mock_boto.return_value = mock_ddb
            
            result = get_tenant_record('test-tenant-123')
            
            assert result['tenant_id'] == 'test-tenant-123'
            assert result['aws_account_id'] == '123456789012'
            assert result['external_id'] == 'ext-123'
            assert result['role_name'] == 'CloudCapitalMonitoredRole'
            assert result['role_arn'] == 'arn:aws:iam::123456789012:role/CloudCapitalMonitoredRole'
            assert result['status'] == 'ACTIVE'
            
            # Verify DDB call
            mock_ddb.get_item.assert_called_once_with(
                TableName='cloudcapital-core-test',
                Key={'PK': {'S': 'TENANT#test-tenant-123'}, 'SK': {'S': 'META'}},
                ConsistentRead=True
            )
    
    def test_get_tenant_record_not_found(self):
        """Test tenant not found scenario."""
        mock_response = {}  # No Item key
        
        with patch('app.tenants.ddb.boto3.client') as mock_boto:
            mock_ddb = Mock()
            mock_ddb.get_item.return_value = mock_response
            mock_boto.return_value = mock_ddb
            
            with pytest.raises(KeyError, match="Tenant not found: test-tenant-123"):
                get_tenant_record('test-tenant-123')
    
    def test_get_tenant_record_ddb_error(self):
        """Test DDB client error handling."""
        with patch('app.tenants.ddb.boto3.client') as mock_boto:
            mock_ddb = Mock()
            mock_ddb.get_item.side_effect = ClientError(
                {'Error': {'Code': 'ResourceNotFoundException'}}, 
                'GetItem'
            )
            mock_boto.return_value = mock_ddb
            
            with pytest.raises(RuntimeError, match="DDB get_item failed"):
                get_tenant_record('test-tenant-123')
    
    def test_get_tenant_record_incomplete_data(self):
        """Test incomplete tenant record validation."""
        mock_item = {
            'tenant_id': {'S': 'test-tenant-123'},
            'aws_account_id': {'S': ''},  # Empty account ID
            'external_id': {'S': 'ext-123'},
            'status': {'S': 'ACTIVE'}
        }
        
        mock_response = {'Item': mock_item}
        
        with patch('app.tenants.ddb.boto3.client') as mock_boto:
            mock_ddb = Mock()
            mock_ddb.get_item.return_value = mock_response
            mock_boto.return_value = mock_ddb
            
            with pytest.raises(ValueError, match="Incomplete tenant record for test-tenant-123"):
                get_tenant_record('test-tenant-123')
    
    def test_get_tenant_record_missing_external_id(self):
        """Test missing external ID validation."""
        mock_item = {
            'tenant_id': {'S': 'test-tenant-123'},
            'aws_account_id': {'S': '123456789012'},
            'external_id': {'S': ''},  # Empty external ID
            'status': {'S': 'ACTIVE'}
        }
        
        mock_response = {'Item': mock_item}
        
        with patch('app.tenants.ddb.boto3.client') as mock_boto:
            mock_ddb = Mock()
            mock_ddb.get_item.return_value = mock_response
            mock_boto.return_value = mock_ddb
            
            with pytest.raises(ValueError, match="Incomplete tenant record for test-tenant-123"):
                get_tenant_record('test-tenant-123')

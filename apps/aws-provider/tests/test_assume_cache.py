"""Unit tests for STS AssumeRole with caching."""

import pytest
import time
from unittest.mock import Mock, patch
from botocore.exceptions import ClientError
from app.aws.assume import assume_for_tenant, _ASSUMED_CACHE


class TestAssumeRoleCache:
    
    def setup_method(self):
        """Clear cache before each test."""
        _ASSUMED_CACHE.clear()
    
    def test_assume_for_tenant_success(self):
        """Test successful role assumption."""
        tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123',
            'role_name': 'CloudCapitalMonitoredRole'
        }
        
        mock_credentials = {
            'AccessKeyId': 'AKIAIOSFODNN7EXAMPLE',
            'SecretAccessKey': 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY',
            'SessionToken': 'FwoGZXIvYXdzEBYaD...',
            'Expiration': Mock()
        }
        mock_credentials['Expiration'].timestamp.return_value = time.time() + 3600
        
        mock_response = {'Credentials': mock_credentials}
        
        with patch('app.aws.assume.boto3.client') as mock_boto:
            mock_sts = Mock()
            mock_sts.assume_role.return_value = mock_response
            mock_boto.return_value = mock_sts
            
            result = assume_for_tenant(tenant)
            
            assert result['aws_access_key_id'] == 'AKIAIOSFODNN7EXAMPLE'
            assert result['aws_secret_access_key'] == 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY'
            assert result['aws_session_token'] == 'FwoGZXIvYXdzEBYaD...'
            
            # Verify STS call
            mock_sts.assume_role.assert_called_once_with(
                RoleArn='arn:aws:iam::123456789012:role/CloudCapitalMonitoredRole',
                RoleSessionName='cloudcapital-provider',
                ExternalId='ext-123',
                DurationSeconds=3600
            )
    
    def test_assume_for_tenant_with_role_arn(self):
        """Test role assumption with explicit role ARN."""
        tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123',
            'role_arn': 'arn:aws:iam::123456789012:role/CustomRole'
        }
        
        mock_credentials = {
            'AccessKeyId': 'AKIAIOSFODNN7EXAMPLE',
            'SecretAccessKey': 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY',
            'SessionToken': 'FwoGZXIvYXdzEBYaD...',
            'Expiration': Mock()
        }
        mock_credentials['Expiration'].timestamp.return_value = time.time() + 3600
        
        mock_response = {'Credentials': mock_credentials}
        
        with patch('app.aws.assume.boto3.client') as mock_boto:
            mock_sts = Mock()
            mock_sts.assume_role.return_value = mock_response
            mock_boto.return_value = mock_sts
            
            result = assume_for_tenant(tenant)
            
            # Verify STS call uses explicit role ARN
            mock_sts.assume_role.assert_called_once_with(
                RoleArn='arn:aws:iam::123456789012:role/CustomRole',
                RoleSessionName='cloudcapital-provider',
                ExternalId='ext-123',
                DurationSeconds=3600
            )
    
    def test_assume_for_tenant_cache_hit(self):
        """Test cache hit scenario."""
        tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123'
        }
        
        # Pre-populate cache
        from app.aws.assume import _CachedCreds
        cached_creds = _CachedCreds(
            ak='cached-key',
            sk='cached-secret',
            tok='cached-token',
            expires_at=time.time() + 3600
        )
        _ASSUMED_CACHE['test-tenant-123'] = cached_creds
        
        with patch('app.aws.assume.boto3.client') as mock_boto:
            mock_sts = Mock()
            mock_boto.return_value = mock_sts
            
            result = assume_for_tenant(tenant)
            
            # Should return cached credentials
            assert result['aws_access_key_id'] == 'cached-key'
            assert result['aws_secret_access_key'] == 'cached-secret'
            assert result['aws_session_token'] == 'cached-token'
            
            # Should not call STS
            mock_sts.assume_role.assert_not_called()
    
    def test_assume_for_tenant_cache_expired(self):
        """Test cache expiry scenario."""
        tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123'
        }
        
        # Pre-populate cache with expired credentials
        from app.aws.assume import _CachedCreds
        cached_creds = _CachedCreds(
            ak='cached-key',
            sk='cached-secret',
            tok='cached-token',
            expires_at=time.time() - 100  # Expired
        )
        _ASSUMED_CACHE['test-tenant-123'] = cached_creds
        
        mock_credentials = {
            'AccessKeyId': 'new-key',
            'SecretAccessKey': 'new-secret',
            'SessionToken': 'new-token',
            'Expiration': Mock()
        }
        mock_credentials['Expiration'].timestamp.return_value = time.time() + 3600
        
        mock_response = {'Credentials': mock_credentials}
        
        with patch('app.aws.assume.boto3.client') as mock_boto:
            mock_sts = Mock()
            mock_sts.assume_role.return_value = mock_response
            mock_boto.return_value = mock_sts
            
            result = assume_for_tenant(tenant)
            
            # Should return new credentials
            assert result['aws_access_key_id'] == 'new-key'
            assert result['aws_secret_access_key'] == 'new-secret'
            assert result['aws_session_token'] == 'new-token'
            
            # Should call STS for new credentials
            mock_sts.assume_role.assert_called_once()
    
    def test_assume_for_tenant_sts_error(self):
        """Test STS AssumeRole error handling."""
        tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123'
        }
        
        with patch('app.aws.assume.boto3.client') as mock_boto:
            mock_sts = Mock()
            mock_sts.assume_role.side_effect = ClientError(
                {'Error': {'Code': 'AccessDenied'}}, 
                'AssumeRole'
            )
            mock_boto.return_value = mock_sts
            
            with pytest.raises(PermissionError, match="AssumeRole failed for test-tenant-123"):
                assume_for_tenant(tenant)

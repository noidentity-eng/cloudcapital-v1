"""Unit tests for tenant-specific endpoints."""

import pytest
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from app.main import app


class TestTenantEndpoints:
    
    def setup_method(self):
        """Setup test client."""
        self.client = TestClient(app)
    
    @patch('app.routers.tenant_costs.assume_for_tenant')
    @patch('app.routers.tenant_costs.get_tenant_record')
    def test_top_services_success(self, mock_get_tenant, mock_assume):
        """Test successful top services endpoint."""
        # Mock tenant record
        mock_tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123'
        }
        mock_get_tenant.return_value = mock_tenant
        
        # Mock assumed credentials
        mock_creds = {
            'aws_access_key_id': 'AKIAIOSFODNN7EXAMPLE',
            'aws_secret_access_key': 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY',
            'aws_session_token': 'FwoGZXIvYXdzEBYaD...'
        }
        mock_assume.return_value = mock_creds
        
        # Mock CE client response
        mock_ce_response = {
            'ResultsByTime': [
                {
                    'Groups': [
                        {
                            'Keys': ['Amazon S3'],
                            'Metrics': {
                                'BlendedCost': {
                                    'Amount': '100.50',
                                    'Unit': 'USD'
                                }
                            }
                        },
                        {
                            'Keys': ['Amazon EC2'],
                            'Metrics': {
                                'BlendedCost': {
                                    'Amount': '75.25',
                                    'Unit': 'USD'
                                }
                            }
                        }
                    ]
                }
            ]
        }
        
        with patch('app.aws.clients.ce_client_from_creds') as mock_ce_client:
            mock_ce = Mock()
            mock_ce.get_cost_and_usage.return_value = mock_ce_response
            mock_ce_client.return_value = mock_ce
            
            response = self.client.get("/provider/costs/top-services/test-tenant-123")
            
            assert response.status_code == 200
            data = response.json()
            assert data['ok'] is True
            assert data['tenant_id'] == 'test-tenant-123'
            assert len(data['data']) == 2
            assert data['data'][0]['service'] == 'Amazon S3'
            assert data['data'][0]['cost'] == 100.50
            assert data['data'][1]['service'] == 'Amazon EC2'
            assert data['data'][1]['cost'] == 75.25
    
    @patch('app.routers.tenant_costs.get_tenant_record')
    def test_top_services_tenant_not_found(self, mock_get_tenant):
        """Test tenant not found scenario."""
        mock_get_tenant.side_effect = KeyError("Tenant not found: test-tenant-123")
        
        response = self.client.get("/provider/costs/top-services/test-tenant-123")
        
        assert response.status_code == 404
        data = response.json()
        assert "Unknown tenant_id test-tenant-123" in data['detail']
    
    @patch('app.routers.tenant_costs.assume_for_tenant')
    @patch('app.routers.tenant_costs.get_tenant_record')
    def test_top_services_assume_role_failed(self, mock_get_tenant, mock_assume):
        """Test AssumeRole failure scenario."""
        mock_tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123'
        }
        mock_get_tenant.return_value = mock_tenant
        mock_assume.side_effect = PermissionError("AssumeRole failed")
        
        response = self.client.get("/provider/costs/top-services/test-tenant-123")
        
        assert response.status_code == 403
        data = response.json()
        assert "AssumeRole failed" in data['detail']
    
    def test_top_services_missing_tenant_id(self):
        """Test missing tenant ID scenario."""
        response = self.client.get("/provider/costs/top-services/")
        
        assert response.status_code == 404  # FastAPI path not found
    
    @patch('app.routers.tenant_costs.assume_for_tenant')
    @patch('app.routers.tenant_costs.get_tenant_record')
    def test_anomalies_success(self, mock_get_tenant, mock_assume):
        """Test successful anomalies endpoint."""
        mock_tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123'
        }
        mock_get_tenant.return_value = mock_tenant
        
        mock_creds = {
            'aws_access_key_id': 'AKIAIOSFODNN7EXAMPLE',
            'aws_secret_access_key': 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY',
            'aws_session_token': 'FwoGZXIvYXdzEBYaD...'
        }
        mock_assume.return_value = mock_creds
        
        mock_anomalies_response = {
            'Anomalies': [
                {
                    'AnomalyId': 'anomaly-123',
                    'AnomalyScore': {'MaxScore': 0.95},
                    'Impact': {'TotalImpact': {'MaxImpact': 100.0}},
                    'Status': 'OPEN',
                    'Type': 'CAUSAL',
                    'DimensionValue': 'Amazon S3',
                    'StartDate': '2023-01-01',
                    'EndDate': '2023-01-02'
                }
            ]
        }
        
        with patch('app.aws.clients.ce_client_from_creds') as mock_ce_client:
            mock_ce = Mock()
            mock_ce.get_anomalies.return_value = mock_anomalies_response
            mock_ce_client.return_value = mock_ce
            
            response = self.client.get("/provider/costs/anomalies/test-tenant-123")
            
            assert response.status_code == 200
            data = response.json()
            assert data['ok'] is True
            assert data['tenant_id'] == 'test-tenant-123'
            assert len(data['data']) == 1
            assert data['data'][0]['anomaly_id'] == 'anomaly-123'
            assert data['data'][0]['anomaly_score'] == 0.95
    
    @patch('app.routers.tenant_costs.assume_for_tenant')
    @patch('app.routers.tenant_costs.get_tenant_record')
    def test_account_summary_success(self, mock_get_tenant, mock_assume):
        """Test successful account summary endpoint."""
        mock_tenant = {
            'tenant_id': 'test-tenant-123',
            'aws_account_id': '123456789012',
            'external_id': 'ext-123'
        }
        mock_get_tenant.return_value = mock_tenant
        
        mock_creds = {
            'aws_access_key_id': 'AKIAIOSFODNN7EXAMPLE',
            'aws_secret_access_key': 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY',
            'aws_session_token': 'FwoGZXIvYXdzEBYaD...'
        }
        mock_assume.return_value = mock_creds
        
        mock_cost_response = {
            'ResultsByTime': [
                {
                    'Total': {
                        'BlendedCost': {
                            'Amount': '500.75',
                            'Unit': 'USD'
                        }
                    }
                }
            ]
        }
        
        with patch('app.aws.clients.ce_client_from_creds') as mock_ce_client:
            mock_ce = Mock()
            mock_ce.get_cost_and_usage.return_value = mock_cost_response
            mock_ce_client.return_value = mock_ce
            
            response = self.client.get("/provider/costs/account-summary/test-tenant-123")
            
            assert response.status_code == 200
            data = response.json()
            assert data['ok'] is True
            assert data['tenant_id'] == 'test-tenant-123'
            assert data['data']['total_cost'] == 500.75
            assert data['data']['currency'] == 'USD'
            assert data['data']['aws_account_id'] == '123456789012'

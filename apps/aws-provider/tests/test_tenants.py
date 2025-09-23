import pytest
import base64
from app.routers.tenants import _gen_external_id, _mask, _trust_policy_snippet
from app.config import settings


class TestTenantsHelpers:
    """Test helper functions for tenants functionality"""
    
    def test_gen_external_id_format(self):
        """Test that _gen_external_id generates proper base64url format"""
        external_id = _gen_external_id()
        
        # Should be base64url encoded (no padding)
        assert isinstance(external_id, str)
        assert len(external_id) > 0
        assert '=' not in external_id  # No padding
        
        # Should be valid base64url
        try:
            # Add padding back for decoding
            padding = 4 - (len(external_id) % 4)
            if padding != 4:
                padded = external_id + '=' * padding
            else:
                padded = external_id
            decoded = base64.urlsafe_b64decode(padded)
            assert len(decoded) == 32  # 32 bytes
        except Exception as e:
            pytest.fail(f"Generated external_id is not valid base64url: {e}")
    
    def test_gen_external_id_uniqueness(self):
        """Test that _gen_external_id generates unique values"""
        ids = set()
        for _ in range(100):
            external_id = _gen_external_id()
            assert external_id not in ids, "Generated duplicate external_id"
            ids.add(external_id)
    
    def test_mask_short_string(self):
        """Test masking of short strings"""
        assert _mask("") == "***"
        assert _mask("a") == "***"
        assert _mask("ab") == "***"
        assert _mask("abc") == "***"
        assert _mask("abcd") == "***"
        assert _mask("abcde") == "***"
        assert _mask("abcdef") == "***"
        assert _mask("abcdefg") == "***"
    
    def test_mask_normal_string(self):
        """Test masking of normal length strings"""
        assert _mask("abcdefgh") == "abcd***h"
        assert _mask("abcdefghi") == "abcd***hi"
        assert _mask("abcdefghij") == "abcd***hij"
        assert _mask("abcdefghijk") == "abcd***hijk"
        assert _mask("abcdefghijkl") == "abcd***hijk"
        assert _mask("abcdefghijklm") == "abcd***hijk"
    
    def test_mask_long_string(self):
        """Test masking of long strings"""
        long_id = "abcdefghijklmnopqrstuvwxyz1234567890"
        expected = "abcd***7890"
        assert _mask(long_id) == expected
    
    def test_trust_policy_snippet_structure(self):
        """Test that trust policy snippet has correct structure"""
        external_id = "test_external_id_123"
        policy = _trust_policy_snippet(external_id)
        
        # Check structure
        assert "Version" in policy
        assert "Statement" in policy
        assert policy["Version"] == "2012-10-17"
        assert len(policy["Statement"]) == 1
        
        statement = policy["Statement"][0]
        assert statement["Effect"] == "Allow"
        assert statement["Action"] == "sts:AssumeRole"
        assert "Principal" in statement
        assert "Condition" in statement
        
        # Check Principal
        principal = statement["Principal"]
        assert "AWS" in principal
        expected_arn = f"arn:aws:iam::{settings.PROVIDER_ACCOUNT_ID}:role/{settings.PROVIDER_ROLE_NAME}"
        assert principal["AWS"] == expected_arn
        
        # Check Condition
        condition = statement["Condition"]
        assert "StringEquals" in condition
        assert condition["StringEquals"]["sts:ExternalId"] == external_id
    
    def test_trust_policy_snippet_with_different_external_id(self):
        """Test trust policy with different external IDs"""
        external_id1 = "test_id_1"
        external_id2 = "test_id_2"
        
        policy1 = _trust_policy_snippet(external_id1)
        policy2 = _trust_policy_snippet(external_id2)
        
        # Should have same structure but different external_id
        assert policy1["Statement"][0]["Condition"]["StringEquals"]["sts:ExternalId"] == external_id1
        assert policy2["Statement"][0]["Condition"]["StringEquals"]["sts:ExternalId"] == external_id2
        assert policy1 != policy2

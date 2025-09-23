# JWKS Key Rotation Guide

This document describes the process for rotating JWT signing keys in the CloudCapital BFF service to maintain security and enable zero-downtime key rotation.

## Overview

The BFF service uses RSA keys to sign JWTs for provider authentication. The public keys are exposed via JWKS (JSON Web Key Set) at `/.well-known/jwks.json`. Providers validate BFF JWTs by fetching the JWKS and verifying signatures using the appropriate key identified by the `kid` (key ID) in the JWT header.

## Key Rotation Process

### Step 1: Generate New Keypair

Generate a new RSA keypair for the next rotation:

```bash
# Generate new private key
openssl genrsa -out apps/bff/keys/bff_private_NEW.pem 2048

# Extract public key
openssl rsa -in apps/bff/keys/bff_private_NEW.pem -pubout -out apps/bff/keys/bff_public_NEW.pem

# Generate JWKS entry for new key
python3 scripts/jwks_from_pem.py apps/bff/keys/bff_public_NEW.pem bff-test-2025q4 > tmp_new_jwks.json
```

### Step 2: Add New Key to JWKS

Merge the new key into the existing JWKS file:

```bash
# Backup current JWKS
cp apps/bff/app/jwks.json apps/bff/app/jwks.json.backup

# Add new key to existing JWKS (manual merge required)
# Copy the new key from tmp_new_jwks.json["keys"][0] into apps/bff/app/jwks.json["keys"] array
```

The `apps/bff/app/jwks.json` should now contain both the old and new keys:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "bff-test-stable",
      "alg": "RS256",
      "use": "sig",
      "n": "<old_key_n>",
      "e": "<old_key_e>"
    },
    {
      "kty": "RSA",
      "kid": "bff-test-2025q4",
      "alg": "RS256",
      "use": "sig",
      "n": "<new_key_n>",
      "e": "<new_key_e>"
    }
  ]
}
```

### Step 3: Deploy BFF with New JWKS

Deploy the BFF service with the updated JWKS file. The JWKS endpoint will now expose both keys, allowing providers to validate tokens signed with either key.

```bash
# Deploy BFF (method depends on your deployment process)
# The JWKS endpoint /.well-known/jwks.json will now return both keys
```

### Step 4: Update BFF to Use New Key

Update the BFF configuration to use the new private key for signing:

1. Store the new private key in AWS SSM:

   ```bash
   # Base64 encode the new private key
   base64 < apps/bff/keys/bff_private_NEW.pem > bff_jwt_private_NEW.pem.b64

   # Store in SSM
   aws ssm put-parameter \
     --name "/cloudcapital/test/bff/JWT_PRIVATE_KEY_PEM_BASE64" \
     --type "SecureString" \
     --value "$(cat bff_jwt_private_NEW.pem.b64)" \
     --overwrite
   ```

2. Update BFF environment variable `JWT_KID` to `bff-test-2025q4`

3. Redeploy BFF - it will now sign new tokens with the new key

### Step 5: Clean Up Old Key

After the maximum token TTL has passed (typically 5 minutes for provider JWTs), remove the old key from the JWKS:

1. Remove the old key entry from `apps/bff/app/jwks.json`
2. Deploy BFF with the cleaned JWKS
3. Clean up temporary files:
   ```bash
   rm apps/bff/keys/bff_private_NEW.pem
   rm apps/bff/keys/bff_public_NEW.pem
   rm tmp_new_jwks.json
   rm bff_jwt_private_NEW.pem.b64
   ```

## Verification

### Check JWKS Endpoint

Verify the JWKS endpoint returns the expected keys:

```bash
curl https://<bff-host>/.well-known/jwks.json | jq
```

### Check Key IDs

Use the diagnostic endpoint to quickly check available key IDs:

```bash
curl https://<bff-host>/diag/jwks | jq
```

### Test Provider Validation

Ensure provider requests with BFF-signed tokens still validate successfully. Check provider logs for any JWT validation errors.

## Environment Variables

### BFF Service

- `JWT_KID`: The key ID to use for signing new tokens
- `JWT_ISS`: The issuer claim (e.g., "https://bff.test.cloudcapital.io")
- `JWT_PRIVATE_KEY_PEM_BASE64`: Base64-encoded private key from SSM

### Provider Service

- `JWT_JWKS_URL`: URL to fetch JWKS from BFF (e.g., "http://bff-alb/.well-known/jwks.json")
- `JWT_AUDIENCE`: Expected audience claim (e.g., "cloudcapital-provider")
- `JWT_ISSUER`: Expected issuer claim (e.g., "https://bff.test.cloudcapital.io")

## Security Considerations

1. **Key Storage**: Private keys are stored in AWS SSM as SecureString parameters
2. **Key Rotation**: Regular rotation (quarterly recommended) maintains security
3. **Zero Downtime**: The rotation process allows both old and new keys to coexist
4. **Cache TTL**: Providers cache JWKS for 10 minutes, so key changes may take up to 10 minutes to propagate
5. **Token TTL**: Provider JWTs have a 5-minute TTL, so old keys can be removed after 5+ minutes

## Troubleshooting

### Provider Can't Validate Tokens

1. Check if JWKS URL is accessible from provider
2. Verify JWKS contains the expected key ID
3. Check provider logs for JWT validation errors
4. Ensure issuer/audience claims match configuration

### Key Not Found in JWKS

1. Verify the key ID in the JWT header matches a key in JWKS
2. Check if JWKS cache needs to be refreshed (10-minute TTL)
3. Ensure the key was properly added to the JWKS file

### Network Issues

1. Verify network connectivity between provider and BFF
2. Check security groups allow HTTP/HTTPS traffic
3. Ensure DNS resolution works for BFF hostname

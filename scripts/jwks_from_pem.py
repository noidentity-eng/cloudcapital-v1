#!/usr/bin/env python3
import base64, json, sys
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

if len(sys.argv) < 3:
    print("Usage: jwks_from_pem.py <public_key_pem_path> <kid>", file=sys.stderr)
    sys.exit(1)

pub_pem_path, kid = sys.argv[1], sys.argv[2]
with open(pub_pem_path, "rb") as f:
    pub = serialization.load_pem_public_key(f.read())
if not isinstance(pub, rsa.RSAPublicKey):
    raise SystemExit("Public key must be RSA")

nums = pub.public_numbers()
n = nums.n.to_bytes((nums.n.bit_length() + 7)//8, "big")
e = nums.e.to_bytes((nums.e.bit_length() + 7)//8, "big")

jwk = {
  "kty": "RSA",
  "kid": kid,
  "alg": "RS256",
  "use": "sig",
  "n": b64u(n),
  "e": b64u(e)
}
print(json.dumps({"keys": [jwk]}, indent=2))

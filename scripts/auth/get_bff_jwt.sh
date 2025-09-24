#!/usr/bin/env bash
set -euo pipefail

# Load from env or .env.test (edit path if you store elsewhere)
COGNITO_DOMAIN="${COGNITO_DOMAIN:-}"
COGNITO_CLIENT_ID="${COGNITO_CLIENT_ID:-}"
COGNITO_REDIRECT_URI="${COGNITO_REDIRECT_URI:-http://localhost:5317/callback}"
COGNITO_SCOPES="${COGNITO_SCOPES:-openid%20email%20profile}"

if [[ -z "$COGNITO_DOMAIN" || -z "$COGNITO_CLIENT_ID" ]]; then
  echo "Set COGNITO_DOMAIN and COGNITO_CLIENT_ID in apps/bff/.env.test or export them before running."
  exit 1
fi

AUTH_URL="https://${COGNITO_DOMAIN}/oauth2/authorize"
TOKEN_URL="https://${COGNITO_DOMAIN}/oauth2/token"

# Generate PKCE verifier/challenge
CODE_VERIFIER="$(python3 - <<'PY'
import os, base64
raw = os.urandom(64)
print(base64.urlsafe_b64encode(raw).decode().rstrip('='))
PY
)"
CODE_CHALLENGE="$(CODE_VERIFIER="$CODE_VERIFIER" python3 - <<PY
import hashlib, base64, os
v = os.environ['CODE_VERIFIER'].encode()
d = hashlib.sha256(v).digest()
print(base64.urlsafe_b64encode(d).decode().rstrip('='))
PY
)"
export CODE_VERIFIER

# Start a tiny local server to capture ?code=
python3 - <<'PY' &
import http.server, socketserver, urllib.parse, os, sys
PORT = 5317
CODE_FILE = "/tmp/cognito_code.txt"
class H(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        parts = urllib.parse.urlparse(self.path)
        if parts.path == "/callback":
            qs = urllib.parse.parse_qs(parts.query)
            code = qs.get("code", [""])[0]
            with open(CODE_FILE, "w") as f: f.write(code)
            self.send_response(200); self.end_headers()
            self.wfile.write(b"OK. You can close this tab.")
        else:
            self.send_response(404); self.end_headers()
with socketserver.TCPServer(("127.0.0.1", PORT), H) as httpd:
    try: httpd.serve_forever()
    except KeyboardInterrupt: pass
PY
SRV_PID=$!

# Open browser to Cognito Hosted UI
AUTH_REQ="${AUTH_URL}?response_type=code&client_id=${COGNITO_CLIENT_ID}&redirect_uri=${COGNITO_REDIRECT_URI}&scope=${COGNITO_SCOPES}&code_challenge=${CODE_CHALLENGE}&code_challenge_method=S256"
echo "Opening browser for login..."
( command -v open >/dev/null && open "$AUTH_REQ" ) || ( command -v xdg-open >/dev/null && xdg-open "$AUTH_REQ" ) || echo "Go to: $AUTH_REQ"

# Wait for code
echo "Waiting for redirect with authorization code..."
while [ ! -s /tmp/cognito_code.txt ]; do sleep 1; done
AUTH_CODE="$(cat /tmp/cognito_code.txt)"
kill $SRV_PID >/dev/null 2>&1 || true

# Exchange code for tokens
echo "Exchanging code for tokens..."
TOKENS_JSON="$(curl -sS -X POST "$TOKEN_URL" \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d "grant_type=authorization_code&client_id=${COGNITO_CLIENT_ID}&code=${AUTH_CODE}&redirect_uri=${COGNITO_REDIRECT_URI}&code_verifier=${CODE_VERIFIER}")"

echo "$TOKENS_JSON" | jq . > /tmp/cognito_tokens.json
ID_TOKEN="$(jq -r '.id_token' /tmp/cognito_tokens.json)"
ACCESS_TOKEN="$(jq -r '.access_token' /tmp/cognito_tokens.json)"

if [[ "$ID_TOKEN" == "null" ]]; then
  echo "Failed to obtain id_token. Full response in /tmp/cognito_tokens.json"; exit 1
fi

echo
echo "Success. Copy this and export as BFF_JWT:"
echo "export BFF_JWT='${ID_TOKEN}'"
echo
echo "Tokens saved to /tmp/cognito_tokens.json"
echo "Access token (short): $(echo "$ACCESS_TOKEN" | cut -c1-20)..."

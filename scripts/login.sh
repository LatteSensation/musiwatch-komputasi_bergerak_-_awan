#!/usr/bin/env bash
set -euo pipefail
: "${LOGIN_USERNAME:?set LOGIN_USERNAME}"
: "${LOGIN_PASSWORD:?set LOGIN_PASSWORD}"
BASE_URL="${BASE_URL:-https://localhost:8443}"
CA="${CA:-$(mkcert -CAROOT)/rootCA.pem}"
BODY=$(python -c 'import json,os; print(json.dumps({"username":os.environ["LOGIN_USERNAME"],"password":os.environ["LOGIN_PASSWORD"]}))')
curl -fsS --cacert "$CA" -H 'Content-Type: application/json' -d "$BODY" "$BASE_URL/v1/auth/login" |
  python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])'

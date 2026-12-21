#!/usr/bin/env bash
# P4a-authenticated smoke test for the P3 sync contract.
set -euo pipefail
BASE_URL="${BASE_URL:-https://localhost:8443}"
CA="${CA:-$(mkcert -CAROOT)/rootCA.pem}"
TOKEN="${TOKEN:-$(bash scripts/login.sh)}"
ID="$(python -c 'import uuid; print(uuid.uuid4())')"
STAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
post() { curl -fsS --cacert "$CA" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d "$1" "$BASE_URL/v1/sync/push"; }

echo "1) create"
post "{\"changes\":[{\"id\":\"$ID\",\"station_id\":\"S-001\",\"ph\":7.2,\"turbidity_ntu\":12.5,\"temp_c\":29.1,\"note\":\"uji P4\",\"measured_at\":\"$STAMP\"}]}" | tee /tmp/p4-create.json
echo "2) retry create: duplicate"
post "{\"changes\":[{\"id\":\"$ID\",\"station_id\":\"S-001\",\"ph\":7.2,\"turbidity_ntu\":12.5,\"temp_c\":29.1,\"note\":\"uji P4\",\"measured_at\":\"$STAMP\"}]}" | tee /tmp/p4-duplicate.json
echo "3) update base_version=1"
post "{\"changes\":[{\"id\":\"$ID\",\"base_version\":1,\"station_id\":\"S-001\",\"ph\":7.5,\"note\":\"diubah\",\"measured_at\":\"$STAMP\"}]}" | tee /tmp/p4-update.json
echo "4) stale update base_version=1: conflict"
post "{\"changes\":[{\"id\":\"$ID\",\"base_version\":1,\"station_id\":\"S-001\",\"ph\":6.0,\"measured_at\":\"$STAMP\"}]}" | tee /tmp/p4-conflict.json
echo "5) tombstone base_version=2"
post "{\"changes\":[{\"id\":\"$ID\",\"base_version\":2,\"station_id\":\"S-001\",\"ph\":7.5,\"note\":\"dihapus lokal\",\"measured_at\":\"$STAMP\",\"deleted\":true}]}" | tee /tmp/p4-delete.json
echo "6) pull all"
curl -fsS --cacert "$CA" -H "Authorization: Bearer $TOKEN" "$BASE_URL/v1/sync/pull?since=0&limit=500" | tee /tmp/p4-pull.json
echo
echo "Periksa hasil: created, duplicate, updated, conflict, tombstone."

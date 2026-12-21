#!/usr/bin/env bash
# Smoke test for P3 sync contract. Requires curl and jq.
set -euo pipefail
BASE_URL="${BASE_URL:-http://localhost:8000}"
ID="$(python -c 'import uuid; print(uuid.uuid4())')"
STAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
post() { curl -fsS -H 'Content-Type: application/json' -d "$1" "$BASE_URL/v1/sync/push"; }

echo "1) create"
post "{\"changes\":[{\"id\":\"$ID\",\"station_id\":\"S-001\",\"officer_id\":\"u-118\",\"ph\":7.2,\"turbidity_ntu\":12.5,\"temp_c\":29.1,\"note\":\"uji P3\",\"measured_at\":\"$STAMP\"}]}" | tee /tmp/p3-create.json
echo "2) retry create: duplicate"
post "{\"changes\":[{\"id\":\"$ID\",\"station_id\":\"S-001\",\"officer_id\":\"u-118\",\"ph\":7.2,\"turbidity_ntu\":12.5,\"temp_c\":29.1,\"note\":\"uji P3\",\"measured_at\":\"$STAMP\"}]}" | tee /tmp/p3-duplicate.json
echo "3) update base_version=1"
post "{\"changes\":[{\"id\":\"$ID\",\"base_version\":1,\"station_id\":\"S-001\",\"officer_id\":\"u-118\",\"ph\":7.5,\"turbidity_ntu\":12.5,\"temp_c\":29.1,\"note\":\"diubah\",\"measured_at\":\"$STAMP\"}]}" | tee /tmp/p3-update.json
echo "4) stale update base_version=1: conflict"
post "{\"changes\":[{\"id\":\"$ID\",\"base_version\":1,\"station_id\":\"S-001\",\"officer_id\":\"u-118\",\"ph\":6.0,\"measured_at\":\"$STAMP\"}]}" | tee /tmp/p3-conflict.json
echo "5) tombstone base_version=2"
post "{\"changes\":[{\"id\":\"$ID\",\"base_version\":2,\"station_id\":\"S-001\",\"officer_id\":\"u-118\",\"ph\":7.5,\"turbidity_ntu\":12.5,\"temp_c\":29.1,\"note\":\"dihapus lokal\",\"measured_at\":\"$STAMP\",\"deleted\":true}]}" | tee /tmp/p3-delete.json
echo "6) pull all"
curl -fsS "$BASE_URL/v1/sync/pull?since=0&limit=500" | tee /tmp/p3-pull.json
echo
echo "Periksa hasil: created, duplicate, updated, conflict, updated(deleted=true)."

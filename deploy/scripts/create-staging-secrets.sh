#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

command -v kubectl >/dev/null || { echo "kubectl tidak ditemukan" >&2; exit 1; }
command -v openssl >/dev/null || { echo "openssl tidak ditemukan" >&2; exit 1; }

DB_PASSWORD="$(openssl rand -hex 24)"
TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

kubectl create configmap db-schema \
  --from-file=001_init.sql=api/db/001_init.sql \
  --from-file=002_users.sql=api/db/002_users.sql \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl create secret generic db-secret \
  --from-literal="password=$DB_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl create secret generic api-secret \
  --from-literal="DATABASE_URL=postgresql://musiwatch:${DB_PASSWORD}@db:5432/musiwatch" \
  --dry-run=client -o yaml | kubectl apply -f -

openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$TMP_DIR/jwt_private.pem" 2>/dev/null
openssl rsa -in "$TMP_DIR/jwt_private.pem" -pubout -out "$TMP_DIR/jwt_public.pem" 2>/dev/null
chmod 600 "$TMP_DIR/jwt_private.pem" "$TMP_DIR/jwt_public.pem"

kubectl create secret generic jwt-keys \
  --from-file=jwt_private.pem="$TMP_DIR/jwt_private.pem" \
  --from-file=jwt_public.pem="$TMP_DIR/jwt_public.pem" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Staging ConfigMap dan secret berhasil dibuat/ diperbarui. Nilai secret tidak dicetak."

#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

for command in docker kind kubectl openssl python; do
  command -v "$command" >/dev/null || { echo "Perintah wajib tidak ditemukan: $command" >&2; exit 1; }
done

CLUSTER_NAME="${CLUSTER_NAME:-rollback-demo}"
KEEP_CLUSTER="${KEEP_CLUSTER:-0}"
TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_DIR"
  if [[ "$KEEP_CLUSTER" == "1" ]]; then
    echo "Cluster dipertahankan: kind-$CLUSTER_NAME"
  else
    kind delete cluster --name "$CLUSTER_NAME" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

if kind get clusters | grep -Fxq "$CLUSTER_NAME"; then
  echo "Cluster kind '$CLUSTER_NAME' sudah ada. Hapus atau pilih CLUSTER_NAME lain." >&2
  exit 1
fi

GOOD_IMAGE="musiwatch/api:v0.5.0"
BAD_IMAGE="musiwatch/api:v0.5.1"
BAD_CONTEXT="$TMP_DIR/bad-api"
mkdir -p "$BAD_CONTEXT"
cp -a api/. "$BAD_CONTEXT/"

python - "$BAD_CONTEXT/app/main.py" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text()
needle = "def ready():\n    if not DATABASE_URL"
replacement = (
    "def ready():\n"
    '    raise HTTPException(status_code=503, detail="intentional rollback demonstration")\n'
    "    if not DATABASE_URL"
)
if needle not in source:
    raise SystemExit("Tidak menemukan fungsi ready() yang diharapkan; demo dibatalkan.")
path.write_text(source.replace(needle, replacement, 1))
PY

echo "Membangun versi baik dan versi rusak untuk demonstrasi..."
docker build -t "$GOOD_IMAGE" api
docker build -t "$BAD_IMAGE" "$BAD_CONTEXT"

kind create cluster --name "$CLUSTER_NAME" --wait 90s
kubectl config use-context "kind-$CLUSTER_NAME"
kind load docker-image "$GOOD_IMAGE" "$BAD_IMAGE" --name "$CLUSTER_NAME"

kubectl apply -f deploy/k8s/staging/
./deploy/scripts/create-staging-secrets.sh
kubectl rollout status deployment/db --timeout=180s

kubectl apply -f deploy/k8s/api.yaml
kubectl set resources deployment/musiwatch-api --requests=cpu=100m,memory=128Mi --limits=cpu=500m,memory=512Mi
kubectl scale deployment/musiwatch-api --replicas=2
kubectl set image deployment/musiwatch-api api="$GOOD_IMAGE"
kubectl rollout status deployment/musiwatch-api --timeout=180s
echo "Versi baik siap: $GOOD_IMAGE"

echo "Menerapkan versi rusak; rollout harus tertahan oleh readiness probe..."
kubectl set image deployment/musiwatch-api api="$BAD_IMAGE"
if kubectl rollout status deployment/musiwatch-api --timeout=45s; then
  echo "Versi rusak justru siap; kondisi demo tidak sesuai harapan." >&2
  exit 1
else
  echo "Rollout versi rusak gagal/timeout seperti yang diharapkan."
fi

echo "Melakukan rollback..."
START_SECONDS="$(date +%s)"
kubectl rollout undo deployment/musiwatch-api
kubectl rollout status deployment/musiwatch-api --timeout=180s
END_SECONDS="$(date +%s)"
echo "Waktu pemulihan terukur: $((END_SECONDS - START_SECONDS)) detik"
kubectl rollout history deployment/musiwatch-api
kubectl get pods -l app=musiwatch-api -o wide

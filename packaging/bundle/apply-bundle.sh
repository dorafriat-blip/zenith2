#!/usr/bin/env bash
# Apply a signed offline upgrade bundle
set -euo pipefail

BUNDLE="${1:?Usage: apply-bundle.sh <bundle.tar>}"
PUBLIC_KEY="${PUBLIC_KEY_PATH:-certs/bundle-signing.pub}"

echo "==> Verifying signature..."
SIG="${BUNDLE}.sig"
if [[ ! -f "$SIG" ]]; then
  echo "ERROR: Signature file not found: $SIG" >&2
  exit 1
fi

HASH=$(sha256sum "$BUNDLE" | awk '{print $1}')
openssl pkeyutl -verify \
  -pubin -inkey "$PUBLIC_KEY" \
  -in <(echo "$HASH") \
  -sigfile "$SIG" || { echo "ERROR: Signature verification FAILED" >&2; exit 1; }

echo "==> Signature valid."
echo "==> Extracting bundle..."
TMPDIR=$(mktemp -d)
tar -xf "$BUNDLE" -C "$TMPDIR"

echo "==> Loading Docker images..."
docker load -i "$TMPDIR/images.tar"

echo "==> Applying services..."
docker compose up -d --remove-orphans

echo "==> Running database migrations..."
docker compose run --rm core-service alembic upgrade head

rm -rf "$TMPDIR"
echo "==> Upgrade complete."

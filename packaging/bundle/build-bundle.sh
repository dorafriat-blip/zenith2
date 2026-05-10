#!/usr/bin/env bash
# Build a signed offline upgrade bundle for air-gapped deployment
set -euo pipefail

VERSION="${1:?Usage: build-bundle.sh <version>}"
BUNDLE_NAME="zenith-bundle-${VERSION}.tar"
SIGNING_KEY="${SIGNING_KEY_PATH:-certs/bundle-signing.key}"
OUT_DIR="${OUT_DIR:-dist}"

mkdir -p "$OUT_DIR"

IMAGES=(
  "zenith/api-gateway:${VERSION}"
  "zenith/auth-service:${VERSION}"
  "zenith/vault-service:${VERSION}"
  "zenith/core-service:${VERSION}"
  "zenith/graph-service:${VERSION}"
  "zenith/metrics-service:${VERSION}"
  "zenith/terminal-service:${VERSION}"
  "zenith/orchestration-service:${VERSION}"
  "zenith/upgrade-service:${VERSION}"
  "zenith/adapter-vmware:${VERSION}"
  "zenith/adapter-kubernetes:${VERSION}"
  "zenith/adapter-netapp:${VERSION}"
  "zenith/adapter-network:${VERSION}"
  "zenith/adapter-veeam:${VERSION}"
  "zenith/adapter-k10:${VERSION}"
  "zenith/adapter-commvault:${VERSION}"
)

echo "==> Saving Docker images..."
TMPDIR=$(mktemp -d)
docker save "${IMAGES[@]}" -o "$TMPDIR/images.tar"

echo "==> Creating bundle manifest..."
cat > "$TMPDIR/manifest.json" << EOF
{
  "version": "${VERSION}",
  "built_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "images": $(printf '%s\n' "${IMAGES[@]}" | jq -R . | jq -s .)
}
EOF

echo "==> Packaging bundle..."
tar -cf "$OUT_DIR/$BUNDLE_NAME" -C "$TMPDIR" images.tar manifest.json
rm -rf "$TMPDIR"

echo "==> Signing bundle with Ed25519..."
openssl pkeyutl -sign \
  -inkey "$SIGNING_KEY" \
  -in <(sha256sum "$OUT_DIR/$BUNDLE_NAME" | awk '{print $1}') \
  -out "$OUT_DIR/$BUNDLE_NAME.sig"

echo "==> Bundle ready: $OUT_DIR/$BUNDLE_NAME"
echo "==> Signature:   $OUT_DIR/$BUNDLE_NAME.sig"
echo "    SHA256: $(sha256sum "$OUT_DIR/$BUNDLE_NAME" | awk '{print $1}')"

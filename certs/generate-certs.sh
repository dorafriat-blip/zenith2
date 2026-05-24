#!/usr/bin/env bash
# Generate self-signed CA and per-service certificates for mTLS
set -euo pipefail

CERTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DAYS="${TLS_CERT_DAYS:-3650}"

SERVICES=(
  api-gateway
  auth-service
  vault-service
  core-service
  graph-service
  metrics-service
  terminal-service
  orchestration-service
  upgrade-service
  nginx
  vmware-adapter
  kubernetes-adapter
  netapp-adapter
  network-adapter
  veeam-adapter
  k10-adapter
  commvault-adapter
  physical-server-adapter
  dr-service
)

echo "==> Generating CA..."
openssl genrsa -out "$CERTS_DIR/ca.key" 4096
openssl req -new -x509 -days "$DAYS" -key "$CERTS_DIR/ca.key" \
  -out "$CERTS_DIR/ca.crt" \
  -subj "/C=US/O=Zenith/CN=Zenith-Internal-CA"

for SVC in "${SERVICES[@]}"; do
  echo "==> Generating cert for $SVC..."
  openssl genrsa -out "$CERTS_DIR/$SVC.key" 2048
  openssl req -new -key "$CERTS_DIR/$SVC.key" \
    -out "$CERTS_DIR/$SVC.csr" \
    -subj "/C=US/O=Zenith/CN=$SVC"
  openssl x509 -req -days "$DAYS" \
    -in "$CERTS_DIR/$SVC.csr" \
    -CA "$CERTS_DIR/ca.crt" \
    -CAkey "$CERTS_DIR/ca.key" \
    -CAcreateserial \
    -out "$CERTS_DIR/$SVC.crt" \
    -extfile <(printf "subjectAltName=DNS:%s,DNS:localhost" "$SVC")
  rm "$CERTS_DIR/$SVC.csr"
done

# Bundle signing keypair (Ed25519)
echo "==> Generating bundle signing keypair..."
openssl genpkey -algorithm ed25519 -out "$CERTS_DIR/bundle-signing.key"
openssl pkey -in "$CERTS_DIR/bundle-signing.key" -pubout -out "$CERTS_DIR/bundle-signing.pub"

echo "==> Done. Certificates in $CERTS_DIR"
echo "==> IMPORTANT: Keep ca.key and bundle-signing.key secure. Never commit them."

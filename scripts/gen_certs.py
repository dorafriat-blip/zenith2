"""Generate self-signed CA + per-service certs for dev/prod mTLS."""
import datetime
import ipaddress
import os
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, ed25519
from cryptography.x509.oid import NameOID

CERTS_DIR = Path(__file__).parent.parent / "certs"
CERTS_DIR.mkdir(exist_ok=True)

DAYS = 3650
NOW = datetime.datetime.now(datetime.timezone.utc)
EXPIRY = NOW + datetime.timedelta(days=DAYS)

SERVICES = [
    "api-gateway", "auth-service", "vault-service", "core-service",
    "graph-service", "metrics-service", "terminal-service",
    "orchestration-service", "upgrade-service", "nginx",
    "vmware-adapter", "kubernetes-adapter", "netapp-adapter",
    "network-adapter", "veeam-adapter", "k10-adapter", "commvault-adapter",
]


def gen_rsa_key(bits=2048):
    return rsa.generate_private_key(public_exponent=65537, key_size=bits)


def save_key(key, path: Path):
    path.write_bytes(key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    ))


def save_cert(cert, path: Path):
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def build_name(cn: str):
    return x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Zenith"),
        x509.NameAttribute(NameOID.COMMON_NAME, cn),
    ])


print("==> Generating CA...")
ca_key = gen_rsa_key(4096)
ca_name = build_name("Zenith-Internal-CA")
ca_cert = (
    x509.CertificateBuilder()
    .subject_name(ca_name)
    .issuer_name(ca_name)
    .public_key(ca_key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(NOW)
    .not_valid_after(EXPIRY)
    .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
    .sign(ca_key, hashes.SHA256())
)
save_key(ca_key, CERTS_DIR / "ca.key")
save_cert(ca_cert, CERTS_DIR / "ca.crt")
print("   ca.key + ca.crt")

for svc in SERVICES:
    svc_key = gen_rsa_key(2048)
    svc_cert = (
        x509.CertificateBuilder()
        .subject_name(build_name(svc))
        .issuer_name(ca_name)
        .public_key(svc_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(NOW)
        .not_valid_after(EXPIRY)
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName(svc),
                x509.DNSName("localhost"),
                x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
            ]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    save_key(svc_key, CERTS_DIR / f"{svc}.key")
    save_cert(svc_cert, CERTS_DIR / f"{svc}.crt")
    print(f"   {svc}.key + {svc}.crt")

print("==> Generating Ed25519 bundle-signing keypair...")
signing_key = ed25519.Ed25519PrivateKey.generate()
(CERTS_DIR / "bundle-signing.key").write_bytes(
    signing_key.private_bytes(serialization.Encoding.PEM,
                              serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption())
)
(CERTS_DIR / "bundle-signing.pub").write_bytes(
    signing_key.public_key().public_bytes(serialization.Encoding.PEM,
                                           serialization.PublicFormat.SubjectPublicKeyInfo)
)
print("   bundle-signing.key + bundle-signing.pub")
print(f"\nDone. {len(list(CERTS_DIR.glob('*.crt')))} certs in {CERTS_DIR}")

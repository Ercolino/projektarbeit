"""Erzeugt lokale Secrets und ein selbstsigniertes TLS-Zertifikat (nur Entwicklung).

Aufruf:  python scripts/init_secrets.py [--force]

- Secrets: kryptographisch zufällig (``secrets``-Modul), Dateirechte 0600.
- Zertifikat: ECDSA P-256, SAN=localhost, 90 Tage.
In der Cloud werden Secrets stattdessen im Key Vault erzeugt/gespeichert (siehe infra/terraform).
"""
from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import os
import secrets
import stat
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

ROOT = Path(__file__).resolve().parents[1]
SECRETS = ROOT / "secrets"
CERTS = ROOT / "infra" / "gateway" / "certs"


def _write(path: Path, content: str | bytes, force: bool) -> None:
    if path.exists() and not force:
        print(f"  = {path.relative_to(ROOT)} (existiert, übersprungen)")
        return
    data = content.encode() if isinstance(content, str) else content
    path.write_bytes(data)
    try:
        # Datei lesbar für die (unterschiedlichen) Container-UIDs; der Schutz gegenüber
        # anderen Host-Benutzern erfolgt über das Verzeichnis (0700).
        os.chmod(path, 0o644)
    except OSError:
        pass
    print(f"  + {path.relative_to(ROOT)}")


def make_secrets(force: bool) -> None:
    SECRETS.mkdir(exist_ok=True)
    try:
        os.chmod(SECRETS, stat.S_IRWXU)
    except OSError:
        pass
    shop_db_pw_file = SECRETS / "shop_db_password.txt"
    if shop_db_pw_file.exists() and not force:
        shop_db_pw = shop_db_pw_file.read_text().strip()
    else:
        shop_db_pw = secrets.token_urlsafe(32)
    _write(shop_db_pw_file, shop_db_pw, force)
    _write(SECRETS / "shop_database_url.txt", f"postgresql+psycopg://shop:{shop_db_pw}@shop-db:5432/shop", force)
    _write(SECRETS / "pseudonym_key.txt", secrets.token_urlsafe(48), force)
    _write(SECRETS / "sentiment_token.txt", secrets.token_urlsafe(48), force)
    _write(SECRETS / "keycloak_db_password.txt", secrets.token_urlsafe(32), force)
    _write(SECRETS / "keycloak_admin_password.txt", secrets.token_urlsafe(24), force)


def make_cert(force: bool) -> None:
    CERTS.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=5))
        .not_valid_after(now + dt.timedelta(days=90))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    _write(
        CERTS / "server.key",
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()),
        force,
    )
    _write(CERTS / "server.crt", cert.public_bytes(serialization.Encoding.PEM), force)
    try:
        os.chmod(CERTS, stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)
    except OSError:
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="vorhandene Dateien überschreiben (Rotation)")
    args = ap.parse_args()
    print("Secrets:")
    make_secrets(args.force)
    print("TLS-Zertifikat:")
    make_cert(args.force)
    print("Fertig. Diese Dateien NIEMALS committen (siehe .gitignore).")




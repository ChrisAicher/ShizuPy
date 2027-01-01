"""Authenticated local Android operations."""
import argparse
import json
import os
import re
import ssl
import subprocess
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.x509.oid import ExtendedKeyUsageOID as Usage, NameOID

HOST = "127.0.0.1"
PORT = 8765
SHARED = Path("/storage/emulated/0/PYTHON")
PHONE_QUERY = ("content query --uri content://com.android.contacts/data/phones "
               "--projection contact_id:data1:display_name")


def directory(role):
    base = Path("/data/user/0/ru.iiec.pydroid3/files") if role == "client" else Path.home()
    return base / ".shizupy" / role


def save(path, data):
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
        f.write(data)


def identity(role, home):
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    keyfile, certfile = home / "key.pem", home / "cert.pem"
    if not keyfile.exists():
        if certfile.exists():
            raise RuntimeError("Missing private key. Reset and pair again.")
        key = Ed25519PrivateKey.generate()
        save(keyfile, key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()))
    if not certfile.exists():
        key = ser.load_pem_private_key(keyfile.read_bytes(), None)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ShizuPy " + role)])
        now = datetime.now(timezone.utc)
        kind = Usage.SERVER_AUTH if role == "server" else Usage.CLIENT_AUTH
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(days=365))
                .add_extension(x509.BasicConstraints(False, None), critical=True)
                .add_extension(x509.ExtendedKeyUsage([kind]), critical=False)
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address(HOST))]), False)
                .sign(key, None))
        save(certfile, cert.public_bytes(ser.Encoding.PEM))
    return certfile.read_bytes()


def fingerprint(pem):
    return x509.load_pem_x509_certificate(pem).fingerprint(hashes.SHA256()).hex(" ", 4)


def pair(role, shared=SHARED):
    home = directory(role)
    own = identity(role, home)
    shared.mkdir(parents=True, exist_ok=True)
    export = shared / f"shizupy-{role}.pem"
    export.write_bytes(own)
    print("My SHA-256", fingerprint(own), flush=True)
    other = "server" if role == "client" else "client"
    path = shared / f"shizupy-{other}.pem"
    if not path.exists():
        print(f"Run pairing in {other}, then rerun here.")
        return
    peer = x509.load_pem_x509_certificate(path.read_bytes()).public_bytes(ser.Encoding.PEM)
    print("Peer SHA-256", fingerprint(peer))
    pin = home / "peer.pem"
    if pin.exists():
        if pin.read_bytes() != peer:
            raise RuntimeError("Peer changed. Existing trust preserved.")
        print("Already paired.")
    elif input("Matches the other app's My SHA-256? Type yes to trust: ") == "yes":
        save(pin, peer)
        print("Paired.")


def context(role):
    home = directory(role)
    server = role == "server"
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_cert_chain(home / "cert.pem", home / "key.pem")
    ctx.load_verify_locations(cafile=str(home / "peer.pem"))
    return ctx


def run(command, *, allow_empty=False):
    result = subprocess.run(["rish", "-c", command], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, timeout=180, check=True)
    if "Error while accessing provider:" in result.stdout:
        raise RuntimeError("Android provider request failed")
    if not allow_empty and not result.stdout.strip():
        raise RuntimeError("Rish returned no output")
    return result.stdout


from .android import parse_apps, parse_contacts
from .server import Server
from .client import ShizuPy


def read_contacts():
    return parse_contacts(run(PHONE_QUERY))



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("pair").add_argument("role", choices=["client", "server"])
    sub.add_parser("server")
    for action in ("status", "contacts", "apps", "sources"):
        sub.add_parser(action)
    sub.add_parser("apps-info")
    sub.add_parser("app-info").add_argument("package")
    sub.add_parser("permissions").add_argument("package", nargs="?")
    sub.add_parser("import-vcard").add_argument("source")
    sub.add_parser("export-vcard").add_argument("destination")
    apk = sub.add_parser("export-apk")
    apk.add_argument("package")
    apk.add_argument("destination")
    for action in ("device", "battery", "storage", "display", "sensors", "hardware",
                   "network", "system", "diagnostics"):
        sub.add_parser(action)
    args = parser.parse_args()
    if args.action == "pair":
        pair(args.role)
    elif args.action == "server":
        with Server() as server:
            print(f"ShizuPy listening on {HOST}:{PORT}", flush=True)
            server.serve_forever()
    else:
        client = ShizuPy()
        if args.action == "apps-info":
            result = client.get_apps()
        elif args.action == "permissions":
            from .apps import get_permissions
            result = get_permissions(args.package, client)
        elif args.action == "import-vcard":
            from .contacts import import_vcard
            result = import_vcard(args.source, client)
        elif args.action == "export-vcard":
            from .contacts import export_vcard
            result = str(export_vcard(args.destination, client=client))
        elif args.action == "app-info":
            result = client.app_info(args.package)
        elif args.action == "export-apk":
            result = str(client.export_apk(args.package, args.destination))
        elif args.action in ("device", "battery", "storage", "display", "sensors", "hardware",
                             "network", "system", "diagnostics"):
            result = client._get("/device/" + args.action)
        else:
            result = getattr(client, args.action)()
        print(json.dumps(result, ensure_ascii=False, indent=2))

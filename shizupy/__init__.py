"""Authenticated local Android operations."""
import argparse
import http.client
import json
import os
import re
import ssl
import subprocess
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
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


def run(command):
    result = subprocess.run(["rish", "-c", command], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, timeout=30, check=True)
    if not result.stdout.strip():
        raise RuntimeError("Rish returned no output")
    return result.stdout


def parse_contacts(data, contact_id):
    if data.strip() == "No result found.":
        return []
    records = set()
    for line in data.splitlines():
        match = re.fullmatch(
            r"Row: \d+ contact_id=(\d+), data1=(.*?), display_name=(.*)", line
        )
        if not match:
            continue
        cid, number, name = match.groups()
        if int(cid) == contact_id and number not in ("", "NULL"):
            records.add((int(cid), name, number))
    if not records:
        raise ValueError("Unexpected provider response")
    return [
        {"contact_id": cid, "display_name": name, "phone_number": number}
        for cid, name, number in sorted(records)
    ]


def read_contacts(contact_ids):
    records = []
    for contact_id in contact_ids:
        query = f'{PHONE_QUERY} --where "contact_id = {contact_id}"'
        records.extend(parse_contacts(run(query), contact_id))
    return records


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        try:
            if self.path == "/status":
                uid = run("id").split()[0]
                if not uid.startswith("uid="):
                    raise ValueError
                result = {"identity": uid, "contacts_enabled": bool(self.server.contact_ids)}
            elif self.path == "/contacts" and bool(self.server.contact_ids):
                result = read_contacts(self.server.contact_ids)
            else:
                return self.send_error(404)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            return self.send_error(502, "Check Termux Rish and provider access")
        body = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Server(HTTPServer):
    def __init__(self, contact_ids=(), port=PORT):
        self.contact_ids = tuple(sorted(set(contact_ids)))
        if any(type(cid) is not int or cid <= 0 for cid in self.contact_ids):
            raise ValueError("Contact IDs must be positive integers")
        self.ctx = context("server")
        super().__init__((HOST, port), Handler)

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(5)
        return self.ctx.wrap_socket(sock, server_side=True), addr


class ShizuPy:
    def pair(self):
        pair("client")

    def _get(self, path):
        conn = http.client.HTTPSConnection(HOST, PORT, context=context("client"), timeout=40)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"{response.status} {response.reason}")
            return json.loads(response.read())
        finally:
            conn.close()

    def status(self):
        return self._get("/status")

    def contacts(self):
        return self._get("/contacts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("pair").add_argument("role", choices=["client", "server"])
    sub.add_parser("server").add_argument(
        "--contact-id", type=int, action="append", default=[],
        help="Permit reading the specified local contact; repeat for additional contacts"
    )
    sub.add_parser("status")
    sub.add_parser("contacts")
    args = parser.parse_args()
    if args.action == "pair":
        pair(args.role)
    elif args.action == "server":
        with Server(args.contact_id) as server:
            print(f"ShizuPy listening on {HOST}:{PORT}", flush=True)
            server.serve_forever()
    elif args.action == "status":
        print(ShizuPy().status())
    else:
        print(json.dumps(ShizuPy().contacts(), ensure_ascii=False, indent=2))

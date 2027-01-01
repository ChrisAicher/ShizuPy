"""Loopback HTTPS server for fixed Android operations."""
import base64
import json
import shlex
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from . import HOST, PORT, context
from . import android, inventory, telemetry


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self, result, status=200):
        body = json.dumps(result, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        from . import run
        url = urlsplit(self.path)
        query = parse_qs(url.query, strict_parsing=False)
        try:
            if url.path == "/status":
                uid = run("id").split()[0]
                if not uid.startswith("uid="):
                    raise ValueError("Unexpected identity response")
                result = {"identity": uid, "contacts_enabled": True, "apps_enabled": True}
            elif url.path == "/contacts":
                result = android.parse_contacts(run(android.PHONE_QUERY))
            elif url.path == "/contacts/sources":
                result = android.sources(run)
            elif url.path == "/apps":
                result = android.parse_apps(run("pm list packages"))
            elif url.path == "/apps/info":
                result = inventory.get_apps(run, query.get("package", [None])[0])
            elif url.path == "/apps/apks":
                result = android.apk_entries(run, query["package"][0])
            elif url.path == "/apps/apk":
                path, size, digest = android.apk_file(run, query["package"][0], int(query["index"][0]))
                return self.send_apk(path, size, digest)
            elif url.path.startswith("/device/") and url.path[8:] in telemetry.OPERATIONS:
                result = telemetry.OPERATIONS[url.path[8:]](run)
            else:
                return self.send_json({"error": "Unknown operation"}, 404)
        except (KeyError, ValueError):
            return self.send_json({"error": "Invalid request or Android response"}, 400)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            return self.send_json({"error": "Check Termux Rish and provider access"}, 502)
        self.send_json(result)

    def send_apk(self, path, size, digest):
        command = "base64 < " + shlex.quote(path)
        with subprocess.Popen(["rish", "-c", command], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT) as process:
            self.send_response(200)
            self.send_header("Content-Type", "application/vnd.android.package-archive")
            self.send_header("Content-Length", str(size))
            self.send_header("X-Content-SHA256", digest)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            pending = b""
            try:
                while chunk := process.stdout.read(64 * 1024):
                    pending += b"".join(chunk.split())
                    length = len(pending) // 4 * 4
                    if length:
                        self.wfile.write(base64.b64decode(pending[:length], validate=True))
                        pending = pending[length:]
                if pending or process.wait(timeout=30):
                    self.close_connection = True
            except (OSError, ValueError, subprocess.SubprocessError):
                self.close_connection = True
                process.kill()
                process.wait()

    def do_POST(self):
        from . import run
        if self.path != "/contacts":
            return self.send_json({"error": "Unknown operation"}, 404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024 * 1024:
                raise ValueError("Invalid request size")
            body = json.loads(self.rfile.read(size))
            result = android.add_contact(run, body["name"], body["phone_numbers"])
        except (KeyError, TypeError, ValueError):
            return self.send_json({"error": "Invalid contact data"}, 400)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            message = str(exc) if str(exc).startswith("Contact partially created;") else (
                "Contact provider write failed. Check Rish and contact permissions."
            )
            return self.send_json({"error": message}, 502)
        self.send_json(result)


class Server(HTTPServer):
    def __init__(self, port=PORT):
        self.ctx = context("server")
        super().__init__((HOST, port), Handler)

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(5)
        try:
            secured = self.ctx.wrap_socket(sock, server_side=True)
        except BaseException:
            sock.close()
            raise
        secured.settimeout(300)
        return secured, addr

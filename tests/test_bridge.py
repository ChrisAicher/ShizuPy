import unittest
from unittest.mock import patch
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory
import shizupy as s

ROWS = """Row: 0 contact_id=1, data1=123, display_name=Example A, B
Row: 1 contact_id=2, data1=456, display_name=Example C"""

class Bridge(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        p = patch.object(s, "directory", lambda role: root / role)
        p.start()
        self.addCleanup(p.stop)
        with patch("builtins.input", return_value="yes"), patch("builtins.print"):
            for role in ["server", "client", "server"]:
                s.pair(role, root / "exchange")
        self.client = s.ShizuPy()

    def serve(self, contact_ids=()):
        server = s.Server(contact_ids, 0)
        self.addCleanup(server.server_close)
        p = patch.object(s, "PORT", server.server_port)
        p.start()
        self.addCleanup(p.stop)
        Thread(target=server.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(server.shutdown)

    def test_default(self):
        self.serve()
        with patch.object(s, "run", return_value="uid=2000(shell) gid=2000") as run:
            self.assertFalse(self.client.status()["contacts_enabled"])
            with self.assertRaisesRegex(RuntimeError, "404"):
                self.client.contacts()
            run.assert_called_once_with("id")

    def test_contacts(self):
        self.serve((1,))
        with patch.object(s, "run", return_value=ROWS) as run:
            self.assertEqual(self.client.contacts(), [
                {"contact_id": 1, "display_name": "Example A, B", "phone_number": "123"}
            ])
            run.assert_called_once_with(s.PHONE_QUERY + ' --where "contact_id = 1"')

    def test_no_contact(self):
        self.assertEqual(s.parse_contacts("No result found.", 1), [])

    def test_bad_contact_ids(self):
        with self.assertRaises(ValueError):
            s.Server(("1 OR 1=1",), 0)

    def test_untrusted(self):
        self.serve()
        home = s.directory("client")
        for file in ("key.pem", "cert.pem"):
            (home / file).unlink()
        s.identity("client", home)
        with self.assertRaises((s.ssl.SSLError, ConnectionError)):
            self.client.status()

    def test_reuse(self):
        home = s.directory("client")
        self.assertEqual(s.identity("client", home), (home / "cert.pem").read_bytes())
        self.assertEqual((home / "key.pem").stat().st_mode & 0o777, 0o600)

    def test_rish_stderr(self):
        self.serve()
        root = s.directory("server")
        fake = root / "rish"
        fake.write_text("#!/bin/sh\nprintf 'uid=2000(shell) gid=2000(shell)\\n' >&2\n")
        fake.chmod(0o700)
        with patch.dict(s.os.environ, {"PATH": str(root) + ":" + s.os.environ["PATH"]}):
            self.assertEqual(self.client.status()["identity"], "uid=2000(shell)")

    def test_rish_nonzero(self):
        self.serve()
        root = s.directory("server")
        fake = root / "rish"
        fake.write_text("#!/bin/sh\nprintf 'failure\\n' >&2\nexit 1\n")
        fake.chmod(0o700)
        with patch.dict(s.os.environ, {"PATH": str(root) + ":" + s.os.environ["PATH"]}):
            with self.assertRaisesRegex(RuntimeError, "502"):
                self.client.status()

    def test_rish_empty(self):
        self.serve()
        root = s.directory("server")
        fake = root / "rish"
        fake.write_text("#!/bin/sh\nexit 0\n")
        fake.chmod(0o700)
        with patch.dict(s.os.environ, {"PATH": str(root) + ":" + s.os.environ["PATH"]}):
            with self.assertRaisesRegex(RuntimeError, "502"):
                self.client.status()

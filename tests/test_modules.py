import hashlib
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from zipfile import ZipFile

import shizupy as s
from shizupy import android, apps, contacts, inventory, telemetry


DUMP = """Packages:
  Package [com.example.app] (abcd):
    versionCode=42 minSdk=23 targetSdk=35
    versionName=1.2
    firstInstallTime=2025-01-01 12:00:00
    lastUpdateTime=2025-02-01 12:00:00
    codePath=/data/app/example
    InstallSource{installerPackageName=com.android.vending}
    flags=[ SYSTEM HAS_CODE ]
    requested permissions:
      android.permission.CAMERA
    install permissions:
      android.permission.INTERNET: granted=true
    User 0: installed=true
      runtime permissions:
        android.permission.CAMERA: granted=false, flags=[]
"""


class Modules(unittest.TestCase):
    def test_inventory(self):
        app = inventory.parse_packages(DUMP)["com.example.app"]
        self.assertEqual((app["version_code"], app["version_name"], app["target_sdk"]), (42, "1.2", 35))
        self.assertTrue(app["system"])
        self.assertEqual(app["installer_package_name"], "com.android.vending")
        self.assertEqual(app["permissions"], {
            "requested": ["android.permission.CAMERA"],
            "install": {"android.permission.INTERNET": True},
            "users": {"0": {"android.permission.CAMERA": False}},
        })
        def run(command):
            return "package:com.example.app\npackage:com.missing" if command == "pm list packages" else DUMP
        self.assertFalse(inventory.get_apps(run)[1]["metadata_available"])
        self.assertEqual(inventory.get_apps(run, "com.example.app")["version_code"], 42)

    def test_sources(self):
        def run(command):
            if command == android.RAW_QUERY:
                return ("Row: 0 _id=9, contact_id=3, account_type=com.whatsapp, "
                        "account_name=Local, deleted=0, dirty=1\n"
                        "Row: 1 _id=10, contact_id=NULL, account_type=NULL, "
                        "account_name=NULL, deleted=1, dirty=1")
            return ("Row: 0 raw_contact_id=9, mimetype=vnd.android.cursor.item/name\n"
                    "Row: 1 raw_contact_id=9, mimetype=vnd.android.cursor.item/vnd.com.whatsapp.profile")
        records = android.sources(run)
        self.assertEqual(records[0]["contact_id"], 3)
        self.assertIn("vnd.android.cursor.item/vnd.com.whatsapp.profile", records[0]["mimetypes"])
        self.assertTrue(records[1]["deleted"])
        self.assertIsNone(records[1]["account_type"])

    def test_add_contact_quotes_and_tracks_own_row(self):
        calls = []
        def run(command, *, allow_empty=False):
            calls.append(shlex.split(command))
            if command.startswith("content query"):
                return "Row: 0 _id=27"
            self.assertTrue(allow_empty)
            return ""
        self.assertEqual(android.add_contact(run, "A: O'Neil\\Test", ["+49123"]), {"raw_contact_id": 27})
        self.assertIn("data1:s:A\\: O'Neil\\\\Test", calls[2])
        self.assertIn("raw_contact_id:l:27", calls[2])
        self.assertIn("sync1:n:", calls[-1])

    def test_partial_contact_error(self):
        def run(command, *, allow_empty=False):
            if command.startswith("content query"):
                return "Row: 0 _id=27"
            if "vnd.android.cursor.item/name" in command:
                raise RuntimeError("denied")
            return ""
        with self.assertRaisesRegex(RuntimeError, "raw_contact_id=27"):
            android.add_contact(run, "Example", ["123"])

    def test_vcard_round_trip(self):
        data = [{"contact_id": 1, "display_name": "Müller, A; B", "phone_number": "123"},
                {"contact_id": 1, "display_name": "Müller, A; B", "phone_number": "456"}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "contacts.vcf"
            contacts.export_vcard(path, data)
            self.assertEqual(contacts.parse_vcards(path.read_text(encoding="utf-8")),
                             [{"name": "Müller, A; B", "numbers": ["123", "456"]}])
            with self.assertRaises(FileExistsError):
                contacts.export_vcard(path, data)

    def test_telemetry(self):
        self.assertEqual(telemetry.meminfo("MemTotal: 1024 kB\nHugePages_Total: 0\n"),
                         {"MemTotal": 1048576, "HugePages_Total": 0})
        self.assertEqual(telemetry.battery(lambda _: "  level: 81\n  AC powered: false"),
                         {"level": 81, "ac_powered": False})
        self.assertEqual(telemetry.device(lambda _: "[ro.product.model]: [Example]")["model"], "Example")

    def test_package_validation(self):
        for name in ("com.example; id", "../base.apk", "a b", ""):
            with self.assertRaises(ValueError):
                android.package_name(name)


class APKBridge(unittest.TestCase):
    def test_stream_split_apks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("server", "client"):
                with patch.object(s, "directory", lambda role: root / role), \
                     patch("builtins.input", return_value="yes"), patch("builtins.print"):
                    s.pair(name, root / "exchange")
            with patch.object(s, "directory", lambda role: root / role), \
                 patch("builtins.input", return_value="yes"), patch("builtins.print"):
                s.pair("server", root / "exchange")
                base = root / "base.apk"
                split = root / "split.apk"
                base.write_bytes(b"base\x00" * 15000)
                split.write_bytes(b"split\xff" * 10000)
                rish = root / "rish"
                rish.write_text('#!/bin/sh\nexec /bin/sh -c "$2"\n')
                rish.chmod(0o700)

                def run(command):
                    if command == "pm path com.example":
                        return f"package:{base}\npackage:{split}\n"
                    return subprocess.check_output(command, shell=True, text=True)

                with patch.object(s, "run", run), patch.dict(s.os.environ, {"PATH": str(root) + ":" + s.os.environ["PATH"]}):
                    server = s.Server(0)
                    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True)
                    thread.start()
                    try:
                        with patch.object(s, "PORT", server.server_port):
                            dest = root / "app.zip"
                            apps.export_apk("com.example", dest)
                            with ZipFile(dest) as archive:
                                self.assertEqual(archive.read("base.apk"), base.read_bytes())
                                self.assertEqual(archive.read("split.apk"), split.read_bytes())
                            with self.assertRaises(ValueError):
                                apps.export_apk("com.example", root / "app.apk")
                    finally:
                        server.shutdown()
                        server.server_close()


if __name__ == "__main__":
    unittest.main()

"""Installed application inventory and APK export."""
import hashlib
from pathlib import Path
from urllib.parse import quote
from zipfile import ZIP_DEFLATED, ZipFile


def _client(client):
    if client is None:
        from . import ShizuPy
        return ShizuPy()
    return client


def get_apps(client=None):
    return _client(client)._get("/apps/info")


def get_app_info(package, client=None):
    return _client(client)._get("/apps/info?package=" + quote(package, safe=""))


def get_permissions(package=None, client=None):
    if package is not None:
        return get_app_info(package, client)["permissions"]
    return {app["package_name"]: app.get("permissions")
            for app in get_apps(client)}


def export_apk(package, destination, client=None):
    """Write a single .apk or a .zip containing all APK splits."""
    client = _client(client)
    query = "?package=" + quote(package, safe="")
    entries = client._get("/apps/apks" + query)
    path = Path(destination)
    if path.suffix.lower() not in (".apk", ".zip"):
        raise ValueError("Destination must end in .apk or .zip")
    if path.suffix.lower() == ".apk" and len(entries) != 1:
        raise ValueError("This app has split APKs. Use a .zip destination.")

    def copy(entry, output):
        conn, response = client._open("/apps/apk" + query + "&index=" + str(entry["index"]))
        try:
            expected = response.getheader("X-Content-SHA256")
            if not expected:
                raise RuntimeError("APK checksum missing")
            digest = hashlib.sha256()
            while chunk := response.read(64 * 1024):
                digest.update(chunk)
                output.write(chunk)
            if digest.hexdigest() != expected:
                raise RuntimeError("APK checksum mismatch")
        finally:
            conn.close()

    created = False
    try:
        with path.open("xb") as file:
            created = True
            if path.suffix.lower() == ".apk":
                copy(entries[0], file)
            else:
                with ZipFile(file, "w", compression=ZIP_DEFLATED, compresslevel=1) as archive:
                    for entry in entries:
                        name = Path(entry["name"]).name
                        if not name or name in (".", "..") or "\\" in name:
                            raise ValueError("Invalid APK filename")
                        with archive.open(name, "w") as target:
                            copy(entry, target)
    except BaseException:
        if created:
            path.unlink(missing_ok=True)
        raise
    return path

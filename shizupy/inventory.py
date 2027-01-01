"""Parse Android's package manager diagnostics."""
import re

from .android import package_name, parse_apps

HEADER = re.compile(r"^\s*Package \[([^\]]+)\] \([^\n]*\):\s*$")
GRANT = re.compile(r"^\s*([\w.]+): granted=(true|false)(?:,.*)?\s*$")


def parse_packages(data):
    packages = {}
    current = None
    section = None
    section_indent = -1
    user = None
    in_packages = False
    for line in data.splitlines():
        if line.strip() == "Packages:":
            in_packages = True
            continue
        if line and not line[0].isspace():
            in_packages = False
            current = None
        if not in_packages:
            continue
        header = HEADER.match(line)
        if header:
            name = header.group(1)
            current = {
                "package_name": name, "version_name": None, "version_code": None,
                "min_sdk": None, "target_sdk": None, "first_install_time": None,
                "last_update_time": None, "installer_package_name": None,
                "code_path": None, "display_name": None, "system": False, "flags": [],
                "permissions": {"requested": [], "install": {}, "users": {}},
            }
            packages[name] = current
            section = None
            user = None
            continue
        if current is None:
            continue
        if line and not line[0].isspace():
            current = None
            continue
        stripped = line.strip()
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip())
        user_match = re.match(r"User (\d+):", stripped)
        if user_match:
            user = user_match.group(1)
        if stripped in ("requested permissions:", "install permissions:", "runtime permissions:"):
            section = stripped
            section_indent = indent
            continue
        if section and indent > section_indent:
            if section == "requested permissions:":
                if re.fullmatch(r"[\w.]+", stripped):
                    current["permissions"]["requested"].append(stripped)
            else:
                grant = GRANT.match(line)
                if grant:
                    target = current["permissions"]["install"]
                    if section == "runtime permissions:":
                        target = current["permissions"]["users"].setdefault(user or "unknown", {})
                    target[grant.group(1)] = grant.group(2) == "true"
            continue
        section = None
        for key, field in (
            ("versionName=", "version_name"), ("firstInstallTime=", "first_install_time"),
            ("lastUpdateTime=", "last_update_time"), ("installerPackageName=", "installer_package_name"),
            ("codePath=", "code_path"), ("nonLocalizedLabel=", "display_name"),
        ):
            if stripped.startswith(key):
                value = stripped[len(key):]
                current[field] = None if value == "null" else value
        for key, field in (("versionCode", "version_code"), ("minSdk", "min_sdk"),
                           ("targetSdk", "target_sdk")):
            match = re.search(r"(?:^|\s)" + key + r"=(\d+)", stripped)
            if match:
                current[field] = int(match.group(1))
        installer = re.search(r"\binstallerPackageName=([^\s,}]+)", stripped)
        if installer:
            current["installer_package_name"] = None if installer.group(1) == "null" else installer.group(1)
        flags = re.match(r"(?:pkgFlags|flags)=\[([^\]]*)\]", stripped)
        if flags:
            current["flags"] = flags.group(1).split()
            current["system"] = "SYSTEM" in current["flags"]
    return packages


def get_apps(run, package=None):
    if package is not None:
        package = package_name(package)
        parsed = parse_packages(run(f"dumpsys package {package}"))
        if package not in parsed:
            raise RuntimeError("Package metadata unavailable")
        return parsed[package]
    installed = [p["package_name"] for p in parse_apps(run("pm list packages"))]
    parsed = parse_packages(run("dumpsys package"))
    # Preserve every installed package even when the device omits its dump.
    return [parsed.get(name, {"package_name": name, "metadata_available": False})
            for name in installed]

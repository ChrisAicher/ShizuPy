"""Read-only device information from fixed Android commands."""
import re
import subprocess

DEVICE_PROPERTIES = {
    "manufacturer": "ro.product.manufacturer",
    "brand": "ro.product.brand",
    "model": "ro.product.model",
    "device": "ro.product.device",
    "product": "ro.product.name",
    "android_version": "ro.build.version.release",
    "sdk": "ro.build.version.sdk",
    "build_id": "ro.build.id",
    "build_fingerprint": "ro.build.fingerprint",
    "security_patch": "ro.build.version.security_patch",
}
HARDWARE_PROPERTIES = {
    "soc_manufacturer": "ro.soc.manufacturer",
    "soc_model": "ro.soc.model",
    "hardware": "ro.hardware",
    "abi": "ro.product.cpu.abi",
    "abis": "ro.product.cpu.abilist",
}


def value(text):
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    return text


def properties(run):
    result = {}
    for line in run("getprop").splitlines():
        match = re.fullmatch(r"\[(.*?)\]: \[(.*)\]", line)
        if match:
            result[match.group(1)] = match.group(2)
    if not result:
        raise ValueError("Unexpected getprop response")
    return result


def selected(run, fields):
    props = properties(run)
    result = {key: props.get(prop) for key, prop in fields.items()}
    if isinstance(result.get("sdk"), str) and result["sdk"].isdigit():
        result["sdk"] = int(result["sdk"])
    return result


def device(run):
    return selected(run, DEVICE_PROPERTIES)


def battery(run):
    result = {}
    for line in run("dumpsys battery").splitlines():
        match = re.match(r"\s*([^:]+):\s*(.*?)\s*$", line)
        if match:
            key = re.sub(r"[^a-z0-9]+", "_", match.group(1).lower()).strip("_")
            result[key] = value(match.group(2))
    if not result:
        raise ValueError("Unexpected battery response")
    return result


def storage(run):
    result = []
    for line in run("df -k").splitlines()[1:]:
        parts = line.split()
        if len(parts) < 6 or not parts[4].endswith("%"):
            continue
        try:
            result.append({"filesystem": parts[0], "total_bytes": int(parts[1]) * 1024,
                           "used_bytes": int(parts[2]) * 1024, "available_bytes": int(parts[3]) * 1024,
                           "used_percent": int(parts[4][:-1]), "mount": " ".join(parts[5:])})
        except ValueError:
            continue
    return result


def display(run):
    result = {}
    for key, command in (("size", "wm size"), ("density", "wm density")):
        values = {}
        for line in run(command).splitlines():
            match = re.fullmatch(r"(Physical|Override) (?:size|density):\s*(.+)", line.strip())
            if match:
                values[match.group(1).lower()] = match.group(2)
        result[key] = values
    modes = set()
    for match in re.finditer(r"id=(\d+),\s*width=(\d+),\s*height=(\d+),\s*fps=([\d.]+)",
                             run("dumpsys display")):
        modes.add((int(match[1]), int(match[2]), int(match[3]), float(match[4])))
    result["modes"] = [{"id": i, "width": w, "height": h, "refresh_rate": fps}
                       for i, w, h, fps in sorted(modes)]
    return result


def sensors(run):
    result = []
    for line in run("dumpsys sensorservice").splitlines():
        match = re.match(r"\s*(0x[0-9a-fA-F]+)\)\s*(.+)", line)
        if match:
            fields = [part.strip() for part in match.group(2).split("|")]
            result.append({"handle": match.group(1), "name": fields[0],
                           "details": fields[1:]})
    return result


def hardware(run):
    result = selected(run, HARDWARE_PROPERTIES)
    memory = meminfo(run("cat /proc/meminfo"))
    result["memory"] = memory
    cpu = run("cat /proc/cpuinfo")
    result["logical_processors"] = len(re.findall(r"^processor\s*:", cpu, re.MULTILINE))
    return result


def meminfo(data):
    result = {}
    for line in data.splitlines():
        match = re.fullmatch(r"(\w+):\s*(\d+)(?:\s+(kB))?\s*", line)
        if match:
            result[match.group(1)] = int(match.group(2)) * (1024 if match.group(3) else 1)
    return result


def network(run):
    interfaces = []
    current = None
    for line in run("ip address show").splitlines():
        match = re.match(r"\d+: ([^:]+):", line)
        if match:
            current = {"name": match.group(1), "addresses": []}
            interfaces.append(current)
        elif current:
            match = re.match(r"\s*(inet6?)\s+(\S+)", line)
            if match:
                current["addresses"].append({"family": match.group(1), "address": match.group(2)})
    return {"interfaces": interfaces, "routes": run("ip route show").splitlines()}


def system(run):
    uptime = run("cat /proc/uptime").split()
    return {"uptime_seconds": float(uptime[0]), "idle_seconds": float(uptime[1]),
            "memory": meminfo(run("cat /proc/meminfo"))}


def diagnostics(run):
    result = {}
    for name in ("device", "battery", "storage", "system"):
        try:
            result[name] = OPERATIONS[name](run)
        except (OSError, ValueError, RuntimeError, IndexError, subprocess.SubprocessError) as exc:
            result[name] = {"error": str(exc)}
    return result


OPERATIONS = {
    "device": device, "battery": battery, "storage": storage, "display": display,
    "sensors": sensors, "hardware": hardware, "network": network, "system": system,
    "properties": properties, "diagnostics": diagnostics,
}

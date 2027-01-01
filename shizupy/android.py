"""Fixed Android operations executed through the local Rish bridge."""
import re
import shlex
from uuid import uuid4
from pathlib import PurePosixPath

PHONE_QUERY = ("content query --uri content://com.android.contacts/data/phones "
               "--projection contact_id:data1:display_name")
RAW_QUERY = ("content query --uri content://com.android.contacts/raw_contacts "
             "--projection _id:contact_id:account_type:account_name:deleted:dirty")
DATA_QUERY = ("content query --uri content://com.android.contacts/data "
              "--projection raw_contact_id:mimetype")
PACKAGE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*\Z")


def package_name(value):
    if not isinstance(value, str) or not PACKAGE.fullmatch(value):
        raise ValueError("Invalid Android package name")
    return value


def rows(data, columns):
    if data.strip() == "No result found.":
        return []
    pattern = r"^Row: \d+ " + ", ".join(
        re.escape(col) + r"=(.*?)" for col in columns
    ) + r"$"
    result = []
    for line in data.splitlines():
        match = re.fullmatch(pattern, line)
        if not match:
            raise ValueError("Unexpected content provider response")
        result.append(dict(zip(columns, match.groups())))
    if not result and data.strip():
        raise ValueError("Unexpected content provider response")
    return result


def parse_contacts(data):
    records = set()
    for row in rows(data, ("contact_id", "data1", "display_name")):
        if row["data1"] not in ("", "NULL"):
            records.add((int(row["contact_id"]), row["display_name"], row["data1"]))
    return [
        {"contact_id": cid, "display_name": name, "phone_number": number}
        for cid, name, number in sorted(records)
    ]


def parse_apps(data):
    packages = set()
    for line in data.splitlines():
        match = re.fullmatch(r"package:([a-zA-Z0-9_.]+)", line.strip())
        if match:
            packages.add(match.group(1))
    if not packages:
        raise ValueError("Unexpected package manager response")
    return [{"package_name": package} for package in sorted(packages)]


def sources(run):
    raw = rows(run(RAW_QUERY), ("_id", "contact_id", "account_type", "account_name",
                                "deleted", "dirty"))
    data = rows(run(DATA_QUERY), ("raw_contact_id", "mimetype"))
    types = {}
    for item in data:
        types.setdefault(int(item["raw_contact_id"]), set()).add(item["mimetype"])
    return [
        {
            "raw_contact_id": int(row["_id"]),
            "contact_id": None if row["contact_id"] == "NULL" else int(row["contact_id"]),
            "account_type": None if row["account_type"] == "NULL" else row["account_type"],
            "account_name": None if row["account_name"] == "NULL" else row["account_name"],
            "deleted": row["deleted"] == "1",
            "dirty": row["dirty"] == "1",
            "mimetypes": sorted(types.get(int(row["_id"]), ())),
        }
        for row in raw
    ]


def write_row(run, action, uri, bindings):
    args = ["content", action, "--uri", uri]
    for binding in bindings:
        column, kind, value = binding.split(":", 2)
        value = value.replace("\\", "\\\\").replace(":", "\\:")
        args.extend(("--bind", f"{column}:{kind}:{value}"))
    run(shlex.join(args), allow_empty=True)


def add_contact(run, name, phone_numbers):
    if not isinstance(name, str) or not name.strip() or any(c in name for c in "\x00\r\n"):
        raise ValueError("A single-line contact name is required")
    if isinstance(phone_numbers, str):
        phone_numbers = [phone_numbers]
    if not isinstance(phone_numbers, list) or not phone_numbers or any(
        not isinstance(n, str) or not n.strip() or any(c in n for c in "\x00\r\n")
        for n in phone_numbers
    ):
        raise ValueError("At least one single-line phone number is required")

    # The content command does not return the inserted URI. Identify our new
    # local raw contact using a temporary marker, including during concurrent writes.
    marker = uuid4().hex
    raw_uri = "content://com.android.contacts/raw_contacts"
    data_uri = "content://com.android.contacts/data"
    write_row(run, "insert", raw_uri, ["aggregation_mode:i:0", f"sync1:s:{marker}"])
    query = (f"content query --uri {raw_uri} --projection _id "
             f"--where \"sync1='{marker}'\"")
    try:
        matches = rows(run(query), ("_id",))
        if len(matches) != 1:
            raise RuntimeError("New raw contact could not be identified")
        raw_id = int(matches[0]["_id"])
    except Exception as exc:
        raise RuntimeError(f"Contact partially created; sync1={marker}") from exc
    try:
        base = [f"raw_contact_id:l:{raw_id}"]
        write_row(run, "insert", data_uri,
                  base + ["mimetype:s:vnd.android.cursor.item/name", f"data1:s:{name}"])
        for number in phone_numbers:
            write_row(run, "insert", data_uri,
                      base + ["mimetype:s:vnd.android.cursor.item/phone_v2",
                              f"data1:s:{number}", "data2:i:7"])
        write_row(run, "update", f"{raw_uri}/{raw_id}", ["sync1:n:"])
    except Exception as exc:
        raise RuntimeError(f"Contact partially created; raw_contact_id={raw_id}") from exc
    return {"raw_contact_id": raw_id}


def apk_paths(run, package):
    output = run(f"pm path {package_name(package)}")
    paths = []
    for line in output.splitlines():
        if line.startswith("package:"):
            path = line.removeprefix("package:").strip()
            if not path.startswith("/") or not path.endswith(".apk") or "\x00" in path:
                raise ValueError("Unexpected APK path")
            paths.append(path)
    if not paths:
        raise RuntimeError("No accessible APK paths for package")
    return paths


def apk_entries(run, package):
    return [{"index": i, "name": PurePosixPath(path).name}
            for i, path in enumerate(apk_paths(run, package))]


def apk_file(run, package, index):
    paths = apk_paths(run, package)
    if not 0 <= index < len(paths):
        raise ValueError("Invalid APK index")
    path = paths[index]
    quoted = shlex.quote(path)
    size = int(run(f"stat -c %s {quoted}").strip())
    digest = run(f"sha256sum {quoted}").split()[0]
    if not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
        raise RuntimeError("Could not calculate APK checksum")
    return path, size, digest.lower()

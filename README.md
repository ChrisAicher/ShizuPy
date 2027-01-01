# ShizuPy

**A local Python bridge to Shizuku** for **Pydroid 3** and **Termux**, using Rish on the Android device.

- **Encrypted communication** — HTTPS with TLS 1.3 and mutual certificate authentication (mTLS).
- **Automatic key generation** — Ed25519 keys kept in each application's private storage.
- **Persistent pairing** — verify certificate fingerprints once, then reconnect without passwords.
- **Localhost only** — communication stays on the device.

> [!IMPORTANT]
> **Security scope** — Paired clients can read local contacts, account sources,
> installed apps and device information, export accessible APKs and create
> contacts. Contact imports modify the Android address book. The API accepts
> no arbitrary shell commands. Pair only trusted clients.

### Requirements and compatibility

| Requirement | Details |
| --- | --- |
| **Python** | 3.10+ |
| **Cryptography** | 41+ with compatible Android native build |
| **TLS** | TLS 1.3 and Ed25519 support |
| **Android** | Status check verified on Android 16 with Termux and Pydroid 3 |

**Preview release.** Contact-provider compatibility across Android devices still needs testing. ShizuPy's wheel contains pure Python.

*ShizuPy is an independent project and is not affiliated with or endorsed by the Shizuku developers.*

## Install on both sides

**[Available on PyPI](https://pypi.org/project/shizupy/)**

```bash
pip install shizupy
```

Android may require a prebuilt native `cryptography` dependency.

**Termux**

```bash
pkg install python python-cryptography
python -m pip install --no-deps shizupy
```

**Pydroid 3**

Use a compatible prebuilt `cryptography` package (version 41 or newer) if pip
cannot build it, then run `python -m pip install --no-deps shizupy`.

Rish is needed only in Termux. Allow both apps access to
`/storage/emulated/0/PYTHON` for exchanging public certificates.
Confirm `rish -c id` works in Termux. Keep executable scripts in trusted private
storage, since modified scripts running within either app could access its keys.

## Pair once

1. In Termux run python -m shizupy pair server and retain the displayed fingerprint.
2. In Pydroid's terminal run python -m shizupy pair client. Compare the entire peer fingerprint with the one from Termux before typing yes.
3. Repeat python -m shizupy pair server in Termux. Verify the client fingerprint against Pydroid's own fingerprint before typing yes.
4. Remove the two public shizupy-*.pem files from the shared PYTHON folder if desired.

No password is needed. If a stale certificate appears, do not approve it. Clear both shared public files and restart pairing.
Trust is tied to possession of the paired key. This does not verify Android package signatures.
Keys and trusted certificates are under ~/.shizupy/server in Termux and /data/user/0/ru.iiec.pydroid3/files/.shizupy/client in Pydroid (Android user 0).
Certificates last 365 days. To revoke access stop the server, remove its peer.pem and restart pairing with the intended client. To renew, stop the server, remove both role directories and shared public files, then pair afresh.

## Use

Start the local service in Termux:

```bash
shizupy server
```

Stop the service with Ctrl+C.

In Pydroid:

```python
import json
from shizupy import ShizuPy

phone = ShizuPy()
print(json.dumps(phone.contacts(), indent=2, ensure_ascii=False))
print(json.dumps(phone.apps(), indent=2, ensure_ascii=False))
```

The existing `ShizuPy().contacts()` and `ShizuPy().apps()` methods retain their
v0.1.3 response formats. Python methods return JSON-compatible data.

## Contacts

```python
from shizupy import contacts

records = contacts.get_contacts()
sources = contacts.get_sources()
contacts.export_vcard("Contacts.vcf", records)
```

`get_sources()` returns raw contact IDs, aggregate contact IDs, account types,
account names, deletion and dirty flags, and local data MIME types. Join on
`contact_id` to relate sources to contacts. WhatsApp and Telegram records can
appear here. Local records can be stale and do not verify current messenger
registration.

```python
contacts.add_contact("Example", ["+49 123 456789"])
contacts.import_vcard("Contacts.vcf")
```

Contact creation uses the local account and several provider writes. If a
write fails part-way through, the error includes the raw contact ID when
available. Inspect the contact before retrying. vCard import and export cover
UTF-8 names and telephone numbers in vCard 3.0/4.0 input; export uses vCard
3.0. Other fields, including photos and email addresses, are not preserved.

## Applications

```python
from shizupy import apps

all_apps = apps.get_apps()
info = apps.get_app_info("com.example.app")
all_permissions = apps.get_permissions()
permissions = apps.get_permissions("com.example.app")
apps.export_apk("com.example.app", "application.zip")
```

The inventory includes package names, versions, SDK levels, install/update
times, installer, code paths, system flags and requested, install and per-user
runtime permissions. Fields unavailable in the Android package dump are null
or marked unavailable. Localised display names may be unavailable.
An `.apk` destination works for a single APK. Use `.zip` for split APKs.
Existing destination files are preserved. Export verifies each APK's SHA-256.

## Device information

```python
from shizupy import device, battery, storage, display, sensors
from shizupy import hardware, network, system, diagnostics

print(device.get_info())
print(battery.get_info())
print(storage.get_info())
print(display.get_info())
print(sensors.get_info())
print(hardware.get_info())
print(network.get_info())
print(system.get_info())
print(diagnostics.get_info())
```

`system.get_properties()` returns Android system properties, which may contain
device-specific information. Available fields depend on the Android build
and shell permissions.

## Command line

```bash
shizupy status
shizupy contacts
shizupy sources
shizupy apps
shizupy apps-info
shizupy app-info com.example.app
shizupy permissions
shizupy permissions com.example.app
shizupy export-apk com.example.app application.zip
shizupy export-vcard Contacts.vcf
shizupy import-vcard Contacts.vcf
shizupy diagnostics
```

The server binds to `127.0.0.1:8765` and accepts mutually authenticated TLS
connections. A 502 indicates Rish or provider failure. Check `rish -c id` and
Shizuku permissions in Termux. Android may terminate background processes.
Upgrade Termux and Pydroid together. Existing pairing keys remain usable.

## Development

Run python -m unittest discover -s tests from the unpacked source with dependencies installed.
Tests use real loopback TLS and simulated Android output.
To build and validate releases use python -m pip install build twine then python -m build and python -m twine check dist/*.
See RELEASE.md for the release checklist, CHANGELOG.md for version history and SECURITY.md for security guidance. The release workflow publishes approved versioned GitHub releases through PyPI Trusted Publishing.

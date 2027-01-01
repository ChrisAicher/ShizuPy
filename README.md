# ShizuPy 0.1.2

**A local Python bridge to Shizuku** for **Pydroid 3** and **Termux**, using Rish on the Android device.

- **Encrypted communication** — HTTPS with TLS 1.3 and mutual certificate authentication (mTLS).
- **Automatic key generation** — Ed25519 keys kept in each application's private storage.
- **Persistent pairing** — verify certificate fingerprints once, then reconnect without passwords.
- **Localhost only** — communication stays on the device.

> [!IMPORTANT]
> **Security scope:** The **Android Contacts Provider** is currently the only supported Android data interface. Read-only access is limited to contacts explicitly selected by ID on the Termux server. A basic status check is also available. Arbitrary shell commands are not currently exposed by the API. Additional explicitly authorised operations are planned for future versions.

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

By default, the server exposes the status operation only. To permit access to a
specific local contact, start it with that contact's Android contact ID:

```bash
shizupy server --contact-id 42
```

Repeat `--contact-id` for additional authorised contacts. Contact access is read-only.
Use only records you are authorised to access. Stop the service with Ctrl+C.

In Pydroid:

```python
from shizupy import ShizuPy

phone = ShizuPy()
print(phone.status())
print(phone.contacts())
```

The contacts method returns structured records with `contact_id`,
`display_name` and `phone_number`. It is only available when at least one contact
ID has been authorised locally. Application-specific processing belongs in the
client application. Update both Termux and Pydroid together when upgrading
from versions with a different contact response format.

The server binds to `127.0.0.1:8765` and accepts mutually authenticated TLS
connections. A 502 indicates Rish or provider failure. Check `rish -c id` and
Shizuku permissions in Termux. Android may terminate background processes.

## Development

Run python -m unittest discover -s tests from the unpacked source with dependencies installed.
Tests use real loopback TLS and simulated Android output.
To build and validate releases use python -m pip install build twine then python -m build and python -m twine check dist/*.
See RELEASE.md for the release checklist, CHANGELOG.md for version history and SECURITY.md for security guidance. The release workflow publishes approved versioned GitHub releases through PyPI Trusted Publishing.

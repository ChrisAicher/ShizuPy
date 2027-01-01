# ShizuPy 0.1.1

**A local Python bridge to Shizuku** for **Pydroid 3** and **Termux**, using Rish on the Android device.

- **Encrypted communication** — HTTPS with TLS 1.3 and mutual certificate authentication (mTLS).
- **Automatic key generation** — Ed25519 keys kept in each application's private storage.
- **Persistent pairing** — verify certificate fingerprints once, then reconnect without passwords.
- **Localhost only** — communication stays on the device.

> [!IMPORTANT]
> **Security scope:** The **Android Contacts Provider** is currently the only supported Android data interface. Contact access must be explicitly enabled on the Termux server. A basic status check is also available. Arbitrary shell commands are not currently exposed by the API. Additional explicitly authorised operations are planned for future versions.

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

Download the wheel to Download. In each app's terminal run

    python -m pip install /storage/emulated/0/Download/shizupy-0.1.1-py3-none-any.whl

On Termux, install the native dependency from the package repository first:

    pkg install python python-cryptography
    python -m pip install --no-deps /storage/emulated/0/Download/shizupy-0.1.1-py3-none-any.whl

In Pydroid, use a compatible prebuilt cryptography package (version 41 or newer)
if pip cannot build it, then use the same wheel installation command. Rish is
needed only in Termux.
Allow both apps access to /storage/emulated/0/PYTHON. Confirm rish -c id works in Termux.
Keep executable scripts in trusted private storage. A modified script running inside either app could access its keys.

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

In Termux start the foreground service for the current session

    python -m shizupy server --contacts-prefix Prefix

Omit the option for status only. Keep Shizuku and Termux running. Stop with Ctrl+C.
For background operation after pairing, use this in Termux

    nohup python -m shizupy server --contacts-prefix Prefix > "$HOME/.shizupy/server.log" 2>&1 &

Android may terminate background processes. Restart the server if needed.

In Pydroid

    from shizupy import ShizuPy

    phone = ShizuPy()
    print(phone.status())
    for line in phone.contacts():
        print(line)

The server binds to 127.0.0.1 port 8765 and accepts only mutually authenticated TLS connections.
Only fixed status and opt-in contacts operations are available. The prefix is case-sensitive and set in Termux.
The server reads phone and profile rows, filters locally and returns matching lines such as {TW} Prefix Alice 123.
T and W indicate Telegram and WhatsApp records for the aggregate contact. All its numbers inherit these flags.
These are not individual registration checks. Sync settings, provider output variations and multiline fields can affect results.
A 502 indicates Rish or provider failure. Check rish -c id and Shizuku permissions in Termux.

## Development

Run python -m unittest discover -s tests from the unpacked source with dependencies installed.
Tests use real loopback TLS and simulated Android output.
To build and validate releases use python -m pip install build twine then python -m build and python -m twine check dist/*.
See RELEASE.md for the release checklist, CHANGELOG.md for version history and SECURITY.md for security guidance. The release workflow publishes approved versioned GitHub releases through PyPI Trusted Publishing.

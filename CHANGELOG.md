# Changelog

## 0.2.0

- Split the bridge into client, server and Android information modules.
- Add local contact sources, contact creation and name/phone vCard import and export.
- Add aggregate and per-app metadata, permissions and APK split export.
- Add device, battery, storage, display, sensor, hardware, network, system and diagnostics modules.
- Preserve the existing contacts and apps response formats.

## 0.1.3

- Simplify startup and provide ordinary phone contacts to paired clients.
- Add read-only installed package inventory.
- Standardise CLI output as JSON.

## 0.1.2

- General-purpose structured contacts responses for explicitly authorised contact IDs.
- Keep application-specific processing outside the bridge.
- Contact response format and server option changed. Upgrade both endpoints together.

## 0.1.1

- Correctly capture Rish output whether it arrives on stdout or stderr.
- Preserve non-zero exit and empty-response detection.
- Add regression tests for Rish output and errors.
- User-reported successful status check on Android 16 using Termux and Pydroid 3.

## 0.1.0

- Initial local bridge using TLS 1.3 and certificate-based mutual authentication.
- Private Ed25519 keys, manual fingerprint verification and persistent pairing.
- Fixed status operation and locally enabled contacts operation.

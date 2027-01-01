# Security

ShizuPy is an early preview. A paired client can use the read-only operations offered by
the local Termux server. Keep Shizuku and Termux under your control.

- Bind only to loopback. Do not expose the port through a proxy or tunnel.
- Compare complete certificate fingerprints during initial pairing.
- Never share or commit private keys. Public certificates exchanged via shared
  storage are untrusted until their fingerprints are verified.
- Pairing authorises the client to read ordinary local phone records and installed
  package names. Results may contain private information. Pair only trusted clients
  and use only data you are authorised to access.
- The API has a fixed operation set. It accepts no request-supplied shell
  commands.
- Stop the server when not needed. Revocation and renewal require restarting it.

For a suspected vulnerability, stop the service and report privately to the
maintainer. Avoid including private keys, contact data or credentials in reports.

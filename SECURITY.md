# Security

ShizuPy is an early preview. A paired client can use the operations enabled on
the local Termux server. Keep Shizuku and Termux under your control.

- Bind only to loopback. Do not expose the port through a proxy or tunnel.
- Compare complete certificate fingerprints during initial pairing.
- Never share or commit private keys. Public certificates exchanged via shared
  storage are untrusted until their fingerprints are verified.
- Read-only contacts access is opt-in and limited to contact IDs explicitly
  authorised when starting the local server. Results may contain private phone numbers.
- The API has a fixed operation set. It accepts no request-supplied shell
  commands.
- Stop the server when not needed. Revocation and renewal require restarting it.

For a suspected vulnerability, stop the service and report privately to the
maintainer. Avoid including private keys, contact data or credentials in reports.

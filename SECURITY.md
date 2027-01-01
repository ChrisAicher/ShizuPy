# Security

ShizuPy is an early preview. A paired client can read local contacts and their
account sources, installed app metadata and APKs, and device diagnostics. It
can also create local contacts. These operations can expose or modify private
information.

- Bind only to loopback. Do not expose the port through a proxy or tunnel.
- Compare complete certificate fingerprints during initial pairing.
- Never share or commit private keys. Public certificates exchanged via shared
  storage are untrusted until their fingerprints are verified.
- Pair only trusted clients. Keep the Termux and Pydroid installations under
  your control.
- The API accepts fixed operations and no request-supplied shell commands.
- Contact writes use multiple provider operations. A failed write can leave a
  partially created raw contact; inspect it before retrying.
- Stop the server when not needed. Revocation and renewal require restarting it.

For a suspected vulnerability, stop the service and report privately to the
maintainer. Avoid including private keys, contact data or credentials in reports.

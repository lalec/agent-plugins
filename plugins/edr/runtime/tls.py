"""One TLS context for every outbound call (Discord, threat feeds).

`edr` runs whichever `python3` is first on PATH. Some builds ship with no CA
bundle (a python.org install until its "Install Certificates" step runs), and
every HTTPS call from them fails certificate checks. When the default context
holds no CA, load the system bundle that macOS always ships.
"""
from __future__ import annotations

import functools
import ssl
from pathlib import Path

SYSTEM_CA = Path("/etc/ssl/cert.pem")


@functools.cache
def context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if not ctx.cert_store_stats()["x509_ca"] and SYSTEM_CA.is_file():
        ctx.load_verify_locations(cafile=str(SYSTEM_CA))
    return ctx

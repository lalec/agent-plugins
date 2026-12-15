"""HTTPS works from a Python build that ships no CA bundle."""
from __future__ import annotations

import ssl

import tls


def test_loads_system_ca_when_default_has_none(monkeypatch):
    monkeypatch.setattr(tls.ssl, "create_default_context", lambda: ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
    tls.context.cache_clear()
    try:
        assert tls.context().cert_store_stats()["x509_ca"] > 0
    finally:
        tls.context.cache_clear()

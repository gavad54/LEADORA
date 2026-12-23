import socket
import ssl

import pytest
from fastapi import HTTPException

from app import lead_discovery as discovery


def test_resolve_public_url_returns_the_exact_addresses_used_for_connection(monkeypatch):
    def fake_getaddrinfo(host, port, type):
        assert host == "example.com"
        assert port == 443
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.35", 443)),
        ]

    monkeypatch.setattr(discovery.socket, "getaddrinfo", fake_getaddrinfo)
    parsed, addresses = discovery._resolve_public_url("https://example.com/catalog")

    assert parsed.hostname == "example.com"
    assert addresses == ("93.184.216.34", "93.184.216.35")


def test_resolve_public_url_rejects_mixed_public_and_private_dns_answers(monkeypatch):
    def fake_getaddrinfo(host, port, type):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
        ]

    monkeypatch.setattr(discovery.socket, "getaddrinfo", fake_getaddrinfo)
    with pytest.raises(HTTPException) as error:
        discovery._resolve_public_url("https://example.com/")
    assert error.value.status_code == 422


def test_pinned_https_connection_uses_validated_ip_and_original_tls_hostname(monkeypatch):
    calls = []

    class FakeSocket:
        def close(self):
            pass

    class FakeContext:
        def wrap_socket(self, sock, server_hostname):
            calls.append(("sni", server_hostname))
            return sock

    def fake_create_connection(address, timeout=None, source_address=None):
        calls.append(("connect", address[0], address[1]))
        return FakeSocket()

    monkeypatch.setattr(discovery.socket, "create_connection", fake_create_connection)
    monkeypatch.setattr(discovery.ssl, "create_default_context", lambda: FakeContext())

    connection = discovery._PinnedHTTPSConnection(
        "example.com", 443, ("93.184.216.34",), timeout=7
    )
    connection.connect()

    assert calls == [
        ("connect", "93.184.216.34", 443),
        ("sni", "example.com"),
    ]
    connection.close()

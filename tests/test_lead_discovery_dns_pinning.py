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



@pytest.mark.parametrize(
    ("scheme", "port", "expected"),
    [
        ("http", 80, "example.com"),
        ("https", 443, "example.com"),
        ("http", 443, "example.com:443"),
        ("https", 80, "example.com:80"),
        ("http", 8080, "example.com:8080"),
        ("https", 8443, "example.com:8443"),
        ("http", 80, "[2001:4860:4860::8888]"),
        ("https", 443, "[2001:4860:4860::8888]"),
        ("https", 8443, "[2001:4860:4860::8888]:8443"),
    ],
)
def test_host_header_formats_domain_and_ipv6_authorities(scheme, port, expected):
    host = "2001:4860:4860::8888" if expected.startswith("[") else "example.com"
    assert discovery._http_host_header(host, scheme, port) == expected


def test_redirect_to_private_address_is_rejected_before_a_second_connection(monkeypatch):
    first_url = discovery.urllib.parse.urlsplit("https://example.com/start")
    resolutions = []
    connections = []

    def fake_resolve(raw):
        resolutions.append(raw)
        if len(resolutions) == 1:
            return first_url, ("93.184.216.34",)
        raise HTTPException(422, "نشانی‌های خصوصی، محلی یا رزروشده قابل دریافت نیستند.")

    class FakeResponse:
        status = 302

        def getheader(self, name):
            return "http://127.0.0.1/admin" if name == "Location" else None

        def read(self, amount=None):
            return b""

    class FakeConnection:
        def __init__(self, host, port, addresses, timeout=7):
            connections.append((host, port, addresses))

        def request(self, method, target, headers):
            pass

        def getresponse(self):
            return FakeResponse()

        def close(self):
            pass

    monkeypatch.setattr(discovery, "_resolve_public_url", fake_resolve)
    monkeypatch.setattr(discovery, "_PinnedHTTPSConnection", FakeConnection)

    with pytest.raises(HTTPException) as error:
        discovery._fetch_public_page("https://example.com/start")

    assert error.value.status_code == 422
    assert resolutions == [
        "https://example.com/start",
        "http://127.0.0.1/admin",
    ]
    assert connections == [("example.com", 443, ("93.184.216.34",))]

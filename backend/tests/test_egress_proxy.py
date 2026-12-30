"""The proxy on its own, with plain sockets."""

import socket
import threading

import pytest

from app.core.config import settings
from app.services.browser import egress_proxy
from app.services.browser.egress_proxy import EgressProxy, split_host_port
from app.services.browser.net_guard import NavigationGuard


@pytest.fixture
def proxy():
    guard = NavigationGuard(check=lambda url: url)
    server = EgressProxy(guard)
    server.start()
    yield server
    server.stop()


def ask(proxy, raw: bytes) -> bytes:
    port = proxy._server.server_address[1]

    with socket.create_connection(("127.0.0.1", port), timeout=10) as client:
        client.sendall(raw)
        client.shutdown(socket.SHUT_WR)
        data = b""

        while chunk := client.recv(65536):
            data += chunk

    return data


def test_private_destination_is_refused_over_http(proxy, monkeypatch, make_site):
    monkeypatch.setattr(settings, "allow_local_application_urls", False)
    site = make_site()
    site.routes["/"] = "internal"

    reply = ask(proxy, f"GET {site.url('/')} HTTP/1.1\r\nHost: x\r\n\r\n".encode())

    assert reply.startswith(b"HTTP/1.1 403")
    assert b"X-Vently-Blocked: 1" in reply
    assert site.hits == []
    assert proxy.guard.blocked[0]["url"].startswith("http://127.0.0.1")


def test_private_destination_is_refused_for_https_tunnels(proxy, monkeypatch, make_site):
    monkeypatch.setattr(settings, "allow_local_application_urls", False)
    site = make_site()
    port = site.base_url.rsplit(":", 1)[1]

    reply = ask(proxy, f"CONNECT 127.0.0.1:{port} HTTP/1.1\r\nHost: x\r\n\r\n".encode())

    assert reply.startswith(b"HTTP/1.1 403")
    assert site.hits == []


def test_allowed_http_request_is_forwarded(proxy, monkeypatch, make_site):
    monkeypatch.setattr(settings, "allow_local_application_urls", True)
    site = make_site()
    site.routes["/hello?a=1"] = "<p>hello from the site</p>"

    reply = ask(
        proxy,
        f"GET {site.url('/hello?a=1')} HTTP/1.1\r\nHost: x\r\nProxy-Connection: keep-alive\r\n\r\n".encode(),
    )

    assert reply.startswith(b"HTTP/1.0 200") or reply.startswith(b"HTTP/1.1 200")
    assert b"hello from the site" in reply
    assert site.hits == ["/hello?a=1"]


def test_tunnel_relays_bytes_both_ways(proxy, monkeypatch):
    monkeypatch.setattr(settings, "allow_local_application_urls", True)
    echo = socket.socket()
    echo.bind(("127.0.0.1", 0))
    echo.listen()

    def serve():
        connection, _ = echo.accept()
        connection.sendall(b"echo:" + connection.recv(100))
        connection.close()

    threading.Thread(target=serve, daemon=True).start()
    port = echo.getsockname()[1]
    proxy_port = proxy._server.server_address[1]

    with socket.create_connection(("127.0.0.1", proxy_port), timeout=10) as client:
        client.sendall(f"CONNECT 127.0.0.1:{port} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
        assert client.recv(100).startswith(b"HTTP/1.1 200")
        client.sendall(b"ping")
        assert client.recv(100) == b"echo:ping"

    echo.close()


def test_injected_rule_refuses_a_host_even_if_local_is_allowed(monkeypatch, make_site):
    monkeypatch.setattr(settings, "allow_local_application_urls", True)

    def check(url):
        raise ValueError("not allowed here")

    server = EgressProxy(NavigationGuard(check=check))
    server.start()
    site = make_site()

    try:
        reply = ask(server, f"GET {site.url('/')} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
    finally:
        server.stop()

    assert reply.startswith(b"HTTP/1.1 403")
    assert site.hits == []


def test_proxy_connects_to_the_address_it_checked(proxy, monkeypatch):
    """A name that resolves differently the second time cannot be used."""

    monkeypatch.setattr(settings, "allow_local_application_urls", False)
    lookups, connections = [], []

    def resolve(host):
        lookups.append(host)
        return ["93.184.216.34"]

    monkeypatch.setattr(egress_proxy, "resolve_host", resolve)
    real_connect = socket.create_connection

    def connect(address, timeout=None):
        if address[0] == "127.0.0.1":  # the test talking to the proxy
            return real_connect(address, timeout=timeout)

        connections.append(address)
        raise OSError("offline")

    monkeypatch.setattr(egress_proxy.socket, "create_connection", connect)

    reply = ask(proxy, b"CONNECT jobs.example.com:443 HTTP/1.1\r\nHost: x\r\n\r\n")

    assert lookups == ["jobs.example.com"]
    assert connections == [("93.184.216.34", 443)]  # the IP, never the name
    assert reply.startswith(b"HTTP/1.1 403")


def test_name_with_a_private_answer_is_refused(proxy, monkeypatch):
    monkeypatch.setattr(settings, "allow_local_application_urls", False)
    monkeypatch.setattr(egress_proxy, "resolve_host", lambda host: ["93.184.216.34", "10.0.0.7"])

    reply = ask(proxy, b"CONNECT sneaky.example.com:443 HTTP/1.1\r\nHost: x\r\n\r\n")

    assert reply.startswith(b"HTTP/1.1 403")
    assert b"private" in reply


def test_non_http_targets_are_refused(proxy):
    reply = ask(proxy, b"GET ftp://example.com/file HTTP/1.1\r\nHost: x\r\n\r\n")

    assert reply.startswith(b"HTTP/1.1 403")


@pytest.mark.parametrize(
    "target, expected",
    [("example.com:8443", ("example.com", 8443)), ("example.com", ("example.com", 443)), ("[::1]:9", ("::1", 9)), ("[::1]", ("::1", 443))],
)
def test_host_and_port_are_split(target, expected):
    assert split_host_port(target, 443) == expected

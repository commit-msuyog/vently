"""A small proxy the browser sends all its traffic through.

Chromium follows redirects by itself, so the browser cannot be asked to
check each hop. The proxy sees every connection the browser opens (the
first page, each redirect, scripts, images), refuses addresses on private
networks, and connects to the exact IP address it checked, so a changing DNS
answer cannot slip a private address in afterwards.
"""

import logging
import select
import socket
import socketserver
import threading
from urllib.parse import urlsplit

from app.core.config import settings
from app.services.browser.net_guard import NavigationGuard
from app.services.url_validation import is_public_ip, resolve_host

logger = logging.getLogger(__name__)

CHUNK = 65536
IDLE_SECONDS = 120
HOP_HEADERS = {"proxy-connection", "connection", "keep-alive", "proxy-authorization"}


class Refused(Exception):
    pass


def split_host_port(target: str, default_port: int) -> tuple[str, int]:
    if target.startswith("["):  # [ipv6]:port
        host, _, rest = target[1:].partition("]")
        port = rest.lstrip(":")
        return host, int(port) if port else default_port

    host, _, port = target.rpartition(":")

    if not host:
        return target, default_port

    return host, int(port)


class _Handler(socketserver.StreamRequestHandler):
    server: "ProxyServer"

    def handle(self):
        try:
            self.connection.settimeout(IDLE_SECONDS)
            request_line = self.rfile.readline(65537).decode("latin-1").strip()

            if not request_line:
                return

            method, target, _ = request_line.split(" ", 2)
            headers = self._read_headers()

            if method.upper() == "CONNECT":
                self._tunnel(target)
            else:
                self._forward(method, target, headers)
        except Refused as exc:
            self._refuse(str(exc))
        except (OSError, ValueError):
            pass  # the browser or the site closed the connection

    def _read_headers(self) -> list[tuple[str, str]]:
        headers = []

        for _ in range(200):
            line = self.rfile.readline(65537).decode("latin-1")

            if line in ("\r\n", "\n", ""):
                break

            name, _, value = line.partition(":")
            headers.append((name.strip(), value.strip()))

        return headers

    def _refuse(self, reason: str):
        body = f"Blocked by Vently: {reason}".encode()

        try:
            self.wfile.write(
                b"HTTP/1.1 403 Forbidden\r\nX-Vently-Blocked: 1\r\n"
                b"Content-Type: text/plain\r\nConnection: close\r\n"
                + f"Content-Length: {len(body)}\r\n\r\n".encode()
                + body
            )
        except OSError:
            pass

    def _open(self, host: str, port: int, scheme: str) -> socket.socket:
        guard = self.server.guard
        url = f"{scheme}://{host}:{port}/"
        reason = guard.verdict(url)

        if reason:
            guard.blocked.append({"url": url, "reason": reason, "navigation": False})
            raise Refused(reason)

        try:
            addresses = resolve_host(host) if not _is_ip(host) else [host]
        except ValueError as exc:
            raise Refused(str(exc)) from exc

        if not settings.allow_local_application_urls:
            if not addresses or not all(is_public_ip(a) for a in addresses):
                reason = f"{host} points to a private network address."
                guard.blocked.append({"url": url, "reason": reason, "navigation": False})
                raise Refused(reason)

        # connect to the address that was just checked, not to the name
        try:
            return socket.create_connection((addresses[0], port), timeout=30)
        except OSError as exc:
            raise Refused(f"Could not connect to {host}.") from exc

    def _tunnel(self, target: str):
        host, port = split_host_port(target, 443)
        upstream = self._open(host, port, "https")

        try:
            self.wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            self.wfile.flush()
            _relay(self.connection, upstream)
        finally:
            upstream.close()

    def _forward(self, method: str, target: str, headers: list[tuple[str, str]]):
        parts = urlsplit(target)

        if parts.scheme != "http" or not parts.hostname:
            raise Refused("Only http and https are supported.")

        port = parts.port or 80
        upstream = self._open(parts.hostname, port, "http")

        try:
            path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
            lines = [f"{method} {path} HTTP/1.1"]
            length = 0

            for name, value in headers:
                lowered = name.lower()

                if lowered in HOP_HEADERS:
                    continue

                if lowered == "content-length":
                    length = int(value or 0)

                lines.append(f"{name}: {value}")

            lines.append("Connection: close")
            upstream.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("latin-1"))

            if length:
                upstream.sendall(self.rfile.read(length))

            while True:
                chunk = upstream.recv(CHUNK)

                if not chunk:
                    break

                self.wfile.write(chunk)
        finally:
            upstream.close()


def _is_ip(host: str) -> bool:
    try:
        socket.inet_pton(socket.AF_INET6 if ":" in host else socket.AF_INET, host)
        return True
    except OSError:
        return False


def _relay(client: socket.socket, upstream: socket.socket):
    sockets = [client, upstream]

    while True:
        readable, _, errored = select.select(sockets, [], sockets, IDLE_SECONDS)

        if errored or not readable:
            return

        for source in readable:
            data = source.recv(CHUNK)

            if not data:
                return

            (upstream if source is client else client).sendall(data)


class ProxyServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, guard: NavigationGuard):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.guard = guard


class EgressProxy:
    def __init__(self, guard: NavigationGuard):
        self.guard = guard
        self._server: ProxyServer | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def start(self) -> str:
        self._server = ProxyServer(self.guard)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self.url

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

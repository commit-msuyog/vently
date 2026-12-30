"""A small web server for browser tests: pages, redirects, slow pages."""

import http.server
import threading
import time
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def fixture(name: str, **values) -> str:
    """Read tests/fixtures/<name>, replacing {{key}} with the given values."""

    text = (FIXTURES / name).read_text()

    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))

    return text


class Site:
    """routes: path -> html string | (status, headers, body) | callable -> either."""

    def __init__(self):
        self.routes: dict = {}
        self.hits: list[str] = []
        self._server = None

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def url(self, path: str = "/") -> str:
        return self.base_url + path

    def start(self):
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args, **kwargs):
                pass

            def do_GET(self):
                path = self.path
                site.hits.append(path)
                route = site.routes.get(path) or site.routes.get(path.split("?")[0])

                if callable(route):
                    route = route()

                if route is None:
                    self.send_response(404)
                    self.end_headers()
                    self.wfile.write(b"not found")
                    return

                if isinstance(route, str):
                    route = (200, {"Content-Type": "text/html; charset=utf-8"}, route)

                status, headers, body = route

                if "delay" in headers:
                    time.sleep(float(headers.pop("delay")))

                data = body.encode() if isinstance(body, str) else body
                self.send_response(status)

                for key, value in headers.items():
                    self.send_header(key, value)

                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()


def redirect(location: str, status: int = 302):
    return (status, {"Location": location}, "")

"""The guard and the readiness wait, with a real browser."""

import time
from urllib.parse import urlparse

import pytest

from app.core.config import settings
from app.services.browser.browser_manager import BrowserManager
from app.services.browser.net_guard import BlockedDestination, NavigationGuard
from app.services.browser.page_ready import wait_until_ready
from tests.support.site import redirect

pytestmark = pytest.mark.browser


def browser(monkeypatch, guard=None):
    monkeypatch.setattr(settings, "playwright_headless", True)
    # the test sites are on localhost, the injected check decides what is private
    monkeypatch.setattr(settings, "allow_local_application_urls", True)
    manager = BrowserManager(guard=guard)

    try:
        manager.start()
    except Exception as exc:
        manager.close()
        pytest.skip(f"Chromium is not available: {exc}")

    return manager


def port_of(site):
    return int(site.base_url.rsplit(":", 1)[1])


def guard_blocking(port):
    def check(url):
        if urlparse(url).port == port:
            raise ValueError("points to a private network address")

        return url

    return NavigationGuard(check=check)


def test_redirect_into_a_private_address_is_stopped(monkeypatch, make_site):
    public, private = make_site(), make_site()
    public.routes["/go"] = redirect(private.url("/secret"))
    private.routes["/secret"] = "internal admin page"
    manager = browser(monkeypatch, guard_blocking(port_of(private)))

    try:
        with pytest.raises(BlockedDestination, match="private network"):
            manager.open_page(public.url("/go"))
    finally:
        manager.close()

    assert public.hits == ["/go"]
    assert private.hits == []  # the request never reached the private server


def test_a_page_cannot_load_resources_from_a_private_address(monkeypatch, make_site):
    public, private = make_site(), make_site()
    private.routes["/pixel.png"] = (200, {"Content-Type": "image/png"}, b"x")
    private.routes["/data.json"] = (200, {"Content-Type": "application/json"}, "{}")
    public.routes["/"] = f"""<html><body>hello
      <img src="{private.url('/pixel.png')}">
      <script>fetch("{private.url('/data.json')}").catch(() => {{ document.title = 'blocked'; }});</script>
    </body></html>"""
    manager = browser(monkeypatch, guard_blocking(port_of(private)))

    try:
        page = manager.open_page(public.url("/"))
        page.wait_for_timeout(500)
        title = page.title()
    finally:
        manager.close()

    assert private.hits == []
    assert title == "blocked"
    # the proxy sees the destination, not the path
    assert private.url("/") in {item["url"] for item in manager.guard.blocked}


def test_starting_on_a_private_address_is_refused(monkeypatch, make_site):
    private = make_site()
    private.routes["/"] = "internal"
    manager = browser(monkeypatch, guard_blocking(port_of(private)))

    try:
        with pytest.raises(BlockedDestination):
            manager.open_page(private.url("/"))
    finally:
        manager.close()

    assert private.hits == []


def test_public_redirects_are_followed(monkeypatch, make_site):
    site = make_site()
    site.routes["/a"] = redirect(site.url("/b"))
    site.routes["/b"] = redirect(site.url("/c"), status=301)
    site.routes["/c"] = "<html><title>final page</title><body>done</body></html>"
    manager = browser(monkeypatch, NavigationGuard(check=lambda url: url))

    try:
        page = manager.open_page(site.url("/a"))
        title, url = page.title(), page.url
    finally:
        manager.close()

    assert (title, url) == ("final page", site.url("/c"))


def test_late_rendering_is_waited_for_without_a_fixed_sleep(monkeypatch, make_site):
    site = make_site()
    site.routes["/"] = """<html><body><div id="root"></div><script>
      setTimeout(() => { document.getElementById('root').innerHTML = '<input id="late">'; }, 900);
    </script></body></html>"""
    manager = browser(monkeypatch, NavigationGuard(check=lambda url: url))

    try:
        started = time.monotonic()
        page = manager.open_page(site.url("/"))
        took = time.monotonic() - started
        found = page.locator("#late").count()
    finally:
        manager.close()

    assert found == 1
    assert took < 6  # the old code always slept 10 seconds


def test_a_page_that_never_settles_does_not_hang(monkeypatch, make_site):
    site = make_site()
    site.routes["/"] = """<html><body><div id="x"></div><script>
      setInterval(() => document.getElementById('x').appendChild(document.createElement('input')), 50);
    </script></body></html>"""
    manager = browser(monkeypatch, NavigationGuard(check=lambda url: url))

    try:
        page = manager.open_page(site.url("/"), wait=False)
        started = time.monotonic()
        settled = wait_until_ready(page, timeout_ms=2000)
        took = time.monotonic() - started
    finally:
        manager.close()

    assert settled is False
    assert took < 5

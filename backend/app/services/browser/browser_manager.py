from playwright.sync_api import Browser, BrowserContext
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Playwright, sync_playwright

from app.core.config import settings
from app.services.browser.egress_proxy import EgressProxy
from app.services.browser.net_guard import BlockedDestination, NavigationGuard
from app.services.browser.page_ready import wait_until_ready


class BrowserManager:
    def __init__(self, guard: NavigationGuard | None = None):
        self.playwright: Playwright | None = None
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.guard = guard or NavigationGuard()
        self.proxy = EgressProxy(self.guard)
        self.last_status: int | None = None

    def start(self):
        """Launch Chromium. All its traffic goes through the egress proxy."""
        proxy_url = self.proxy.start()
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=settings.playwright_headless,
            # "<-loopback>" makes Chromium send localhost traffic through the
            # proxy too, so the proxy can refuse it
            proxy={"server": proxy_url, "bypass": "<-loopback>"},
        )

        # service workers could answer requests without the proxy seeing them
        self.context = self.browser.new_context(service_workers="block")

        return self.browser

    def navigate(self, page: Page, url: str) -> int | None:
        """Load a public URL in this page. Returns the HTTP status."""

        self.guard.require(url)
        blocked_before = len(self.guard.blocked)

        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except PlaywrightError as exc:
            # a redirect into a private address makes the proxy refuse it
            if len(self.guard.blocked) > blocked_before:
                reason = self.guard.blocked[-1]["reason"]
                raise BlockedDestination(f"Blocked: {reason}") from exc

            raise

        if response is not None and response.headers.get("x-vently-blocked"):
            reason = self.guard.blocked[-1]["reason"] if len(self.guard.blocked) > blocked_before else "Destination unreachable."
            raise BlockedDestination(f"Blocked: {reason}")

        return response.status if response is not None else None

    def open_page(self, url: str, wait: bool = True) -> Page:
        """Open a public URL and wait for the page to finish rendering."""
        if self.context is None:
            raise RuntimeError("Browser has not been started.")

        page = self.context.new_page()
        self.last_status = self.navigate(page, url)

        if wait:
            wait_until_ready(page)

        return page

    def take_screenshot(self, page: Page, path: str):
        """Capture a screenshot of the current page."""
        page.screenshot(path=path, full_page=True)

    def close(self):
        """Close browser and Playwright."""
        if self.context:
            try:
                self.context.close()
            except Exception:
                pass
            self.context = None

        try:
            if self.browser:
                self.browser.close()
        finally:
            self.browser = None
            try:
                if self.playwright:
                    self.playwright.stop()
            finally:
                self.playwright = None
                self.proxy.stop()

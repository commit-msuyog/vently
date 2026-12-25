
from app.core.config import settings
from playwright.sync_api import (
    Browser,
    Page,
    Playwright,
    sync_playwright,
)


class BrowserManager:
    def __init__(self):
        self.playwright: Playwright | None = None
        self.browser: Browser | None = None

    def start(self):
        """Launch Chromium."""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=settings.playwright_headless
        )
        return self.browser

    def open_page(self, url: str) -> Page:
        """Open a URL and wait for the page to finish rendering."""
        if self.browser is None:
            raise RuntimeError("Browser has not been started.")

        page = self.browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60000)

        # Allow client-side application content to render.
        page.wait_for_timeout(10000)

        return page

    def take_screenshot(self, page: Page, path: str):
        """Capture a screenshot of the current page."""
        page.screenshot(path=path, full_page=True)

    def close(self):
        """Close browser and Playwright."""
        if self.browser:
            self.browser.close()
            self.browser = None

        if self.playwright:
            self.playwright.stop()
            self.playwright = None

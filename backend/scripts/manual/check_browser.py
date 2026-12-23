# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_browser
from pathlib import Path

from app.services.browser.browser_manager import BrowserManager


manager = BrowserManager()

try:
    manager.start()

    page = manager.open_page("https://example.com")

    print("Page title:", page.title())
    print("Page URL:", page.url)

    Path("screenshots").mkdir(exist_ok=True)
    manager.take_screenshot(page, "screenshots/browser_test.png")

    print("Screenshot saved successfully!")

finally:
    manager.close()

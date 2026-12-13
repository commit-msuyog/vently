
from app.services.browser.browser_manager import BrowserManager


manager = BrowserManager()

try:
    manager.start()

    page = manager.open_page("https://example.com")

    print("Page title:", page.title())
    print("Page URL:", page.url)

    manager.take_screenshot(page, "browser_test.png")

    print("Screenshot saved successfully!")

finally:
    manager.close()

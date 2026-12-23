# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_page_inspector

from app.services.browser.browser_manager import BrowserManager
from app.services.browser.page_inspector import inspect_page


manager = BrowserManager()

try:
    manager.start()

    page = manager.open_page("https://example.com")

    result = inspect_page(page)

    print("\nPAGE INSPECTION RESULT")
    print("=" * 50)

    print("Title:", result["title"])
    print("URL:", result["url"])
    print("Forms:", result["form_count"])
    print("Buttons:", result["buttons"])
    print("Page text:", result["page_text"])

finally:
    manager.close()

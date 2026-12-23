# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_form_filler

from pathlib import Path

from app.services.browser.browser_manager import BrowserManager
from app.services.browser.page_inspector import inspect_page
from app.services.browser.candidate_data_mapper import get_candidate_data
from app.services.browser.field_matcher import match_candidate_data
from app.services.browser.form_filler import fill_application_form
from app.db.session import SessionLocal


db = SessionLocal()
manager = BrowserManager()

try:
    user_id = 4  # Replace with your actual user ID.

    candidate = get_candidate_data(db, user_id)

    manager.start()

    page = manager.browser.new_page()

    html_path = Path("tests/fixtures/test_application.html").resolve()
    page.goto(html_path.as_uri())

    inspection = inspect_page(page)

    mappings = []

    for form in inspection["forms"]:
        for field in form["fields"]:
            mappings.append(
                match_candidate_data(field, candidate)
            )

    result = fill_application_form(page, mappings)

    print("\nFORM FILLING RESULT")
    print("=" * 40)
    print(result)

    Path("screenshots").mkdir(exist_ok=True)
    manager.take_screenshot(page, "screenshots/filled_application.png")

    print("\nFilled form values:")

    for field_id in ["first_name", "last_name", "email", "phone"]:
        print(field_id, ":", page.locator(f"#{field_id}").input_value())

finally:
    manager.close()
    db.close()

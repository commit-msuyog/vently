"""Fills tests/fixtures/test_application.html in a real headless Chromium.

Skipped when Chromium is not installed (playwright install chromium).
"""

from pathlib import Path

import pytest

from app.core.config import settings
from app.services.browser import form_filler
from app.services.browser.browser_manager import BrowserManager
from app.services.browser.field_matcher import match_candidate_data
from app.services.browser.form_filler import fill_application_form
from app.services.browser.page_inspector import inspect_page

pytestmark = pytest.mark.browser

FIXTURE = Path(__file__).parent / "fixtures" / "test_application.html"


@pytest.fixture
def page(monkeypatch):
    monkeypatch.setattr(settings, "playwright_headless", True)
    manager = BrowserManager()

    try:
        manager.start()
    except Exception as exc:
        manager.close()
        pytest.skip(f"Chromium is not available: {exc}")

    page = manager.browser.new_page()
    page.goto(FIXTURE.resolve().as_uri())

    try:
        yield page
    finally:
        manager.close()


@pytest.fixture
def resume(tmp_path, monkeypatch):
    folder = tmp_path / "resumes"
    folder.mkdir()
    monkeypatch.setattr(form_filler, "RESUME_DIRECTORY", folder.resolve())

    path = folder / "cv.pdf"
    path.write_bytes(b"%PDF-1.4 test")

    return str(path)


def candidate(resume_path):
    return {
        "full_name": "Suyog Verma",
        "email": "suyog@example.com",
        "phone": "9876543210",
        "location": "Delhi",
        "total_experience": 0,
        "resume": {"storage_path": resume_path},
    }


def fill(page, resume_path, approved_cover_letter=None):
    mappings = [
        match_candidate_data(field, candidate(resume_path))
        for form in inspect_page(page)["forms"]
        for field in form["fields"]
    ]

    return fill_application_form(page, mappings, approved_cover_letter)


def test_basic_fields_dropdown_and_resume_are_filled(page, resume):
    fill(page, resume)

    assert page.locator("#first_name").input_value() == "Suyog"
    assert page.locator("#last_name").input_value() == "Verma"
    assert page.locator("#email").input_value() == "suyog@example.com"
    assert page.locator("#phone").input_value() == "9876543210"
    assert page.locator("#experience").input_value() == "fresher"
    assert page.eval_on_selector("#resume", "e => e.files.length") == 1


def test_cover_letter_is_only_filled_after_approval(page, resume):
    fill(page, resume)
    assert page.locator("#cover_letter").input_value() == ""

    fill(page, resume, approved_cover_letter="Dear team, hello.")
    assert page.locator("#cover_letter").input_value() == "Dear team, hello."


def test_checkbox_and_radio_are_left_for_the_user(page, resume):
    fill(page, resume)

    assert page.locator('input[name="privacy_consent"]').is_checked() is False
    assert page.locator('input[name="work_authorization"]:checked').count() == 0


def test_nothing_is_submitted(page, resume):
    fill(page, resume)

    assert page.url.startswith("file://")
    assert "?" not in page.url

"""Exercise the extension's DOM function in Chromium without a real employer."""
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright


@pytest.mark.browser
def test_extension_only_fills_matching_empty_fields():
    script = (Path(__file__).resolve().parents[2] / "extension" / "worker.js").read_text(encoding="utf-8")
    function = script.split("async function openForm")[0]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content('<form><input id="email" type="email"><input id="cv" type="file"><button>Submit</button></form>')
        items = [
            {"field": {"id": "email", "tag": "input", "type": "email"}, "value": "candidate@example.com"},
            {"field": {"id": "cv", "tag": "input", "type": "file", "field_category": "resume_upload"}, "value": True},
        ]
        call = "async p => {" + function + "; return await populate(p);}"
        result = page.evaluate(call, {"url": page.url, "items": items, "pdf": "JVBERg=="})
        assert result.startswith("2 fields")
        assert page.locator("#email").input_value() == "candidate@example.com"
        assert page.locator("#cv").evaluate("e => e.files[0].name") == "resume.pdf"
        assert page.url == "about:blank"
        assert "changed" in page.evaluate(call, {"url": "https://example.org", "items": items})
        browser.close()

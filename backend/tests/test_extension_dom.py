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


@pytest.mark.browser
def test_signed_in_capture():
    script = (Path(__file__).resolve().parents[2] / "extension" / "worker.js").read_text(encoding="utf-8")
    scan = "id => {function scanForm" + script.split("function scanForm")[1].split("chrome.action.onClicked")[0] + ";return scanForm(id,Date.now()+60000)}"
    fill = "async p => {" + script.split("async function openForm")[0] + ";return await populate(p)}"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.route("**/*", lambda r: r.fulfill(content_type="text/html", body="""
          <form><input type=email><input type=hidden value=secret>
          <label>First Name<input value=private></label></form><form><input autocomplete=one-time-code></form>"""))
        page.goto("https://jobs.example.org/apply?token=secret")
        data = page.evaluate(scan, "scan")
        assert len(data["fields"]) == 2
        assert "secret" not in str(data) and "private" not in str(data)
        payload = dict(url=data["origin"] + "/", capture_id="scan", items=[
            {"field": dict(f, slot=i), "value": "user@example.org"}
            for i, f in enumerate(data["fields"])
        ])
        assert page.evaluate(fill, payload).startswith("1 of 2")
        assert page.locator("label input").input_value() == "private"
        page.evaluate("document.querySelector('input').outerHTML='<input type=email>'")
        assert page.evaluate(fill, payload).startswith("0 of 2")
        page.evaluate("history.pushState({}, '', '/other')")
        assert "changed" in page.evaluate(fill, payload)
        page.set_content("<form><input type=email><input type=password></form>")
        assert page.evaluate(scan, "another") is None
        browser.close()

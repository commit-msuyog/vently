import pytest

from app.core.config import settings
from app.services.browser.browser_manager import BrowserManager
from app.services.browser.destination import resolve
from app.services.job_sources.apply_urls import default_application_url

FORM = '<form><input autocomplete="given-name"><input type="email"><input type="hidden"></form>'


def test_query_preserved():
    assert default_application_url("Lever", "https://jobs.lever.co/a/b?q=x") == "https://jobs.lever.co/a/b/apply?q=x"


@pytest.mark.browser
@pytest.mark.parametrize("mode", ["late", "link", "frame", "login"])
def test_resolver(mode, monkeypatch, make_site):
    site = make_site()
    site.routes["/"] = {
        "late": f"""<button>Apply for this job</button><script>
            setTimeout(() => document.body.innerHTML = '{FORM}', 2800)</script>""",
        "link": '<a href="/form">Apply now</a>',
        "frame": '<iframe src="/form"></iframe>',
        "login": '<form><input type="email"><input type="password"></form>',
    }[mode]
    site.routes["/form"] = FORM
    monkeypatch.setattr(settings, "allow_local_application_urls", True)
    monkeypatch.setattr(settings, "playwright_headless", True)
    manager = BrowserManager()
    try:
        manager.start()
        if mode == "login":
            with pytest.raises(ValueError, match="Sign-in"):
                resolve(manager, site.url(), timeout=6)
        else:
            frame, info = resolve(manager, site.url(), timeout=6)
            assert len(info["forms"][0]["fields"]) == 2
            assert frame.locator("input").first.input_value() == ""
    finally:
        manager.close()


def test_answers_skip_sensitive_and_ambiguous_fields():
    from app.services.browser.answers import apply_answers
    items = [dict(field={"label": label, "type": kind}, requires_review=True, candidate_key="manual_review")
             for label, kind in [("Salary", "number"), ("Consent", "checkbox"), ("ID", "text"), ("ID", "text")]]
    apply_answers(items, {"Salary": "200", "Consent": "yes", "ID": "invalid"})
    assert items[0]["value"] == "200"
    assert all(m["requires_review"] for m in items[1:])

import pytest

from app.core.config import settings
from app.services.url_validation import validate_application_url


@pytest.mark.parametrize(
    "url",
    [
        "https://boards.greenhouse.io/acme/jobs/123",
        "http://example.com/apply",
        "https://jobs.example.co.in/apply?id=1",
        "http://8.8.8.8/apply",
    ],
)
def test_public_urls_are_allowed(url):
    assert validate_application_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "http://",
        "http://localhost:8000/admin",
        "http://app.localhost/x",
        "http://printer.local/x",
        "http://db.internal/x",
        "http://127.0.0.1/x",
        "http://10.0.0.5/x",
        "http://192.168.1.1/x",
        "http://169.254.169.254/latest/meta-data",
        "http://0.0.0.0/x",
        "http://[::1]/x",
        "http://[::ffff:127.0.0.1]/x",
        "http://2130706433/x",
        "http://0x7f.0.0.1/x",
    ],
)
def test_unsafe_urls_are_blocked(url):
    with pytest.raises(ValueError):
        validate_application_url(url)


def test_local_urls_allowed_when_enabled(monkeypatch):
    monkeypatch.setattr(settings, "allow_local_application_urls", True)

    assert validate_application_url("http://localhost:8000/form") == (
        "http://localhost:8000/form"
    )

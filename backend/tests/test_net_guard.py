import pytest

from app.core.config import settings
from app.services import url_validation
from app.services.browser.net_guard import BlockedDestination, NavigationGuard
from app.services.url_validation import assert_public_url, is_public_ip


def dns(monkeypatch, answers):
    def resolve(host):
        answer = answers[host]

        if isinstance(answer, Exception):
            raise answer

        return answer

    monkeypatch.setattr(url_validation, "resolve_host", resolve)


def test_public_name_is_allowed(monkeypatch):
    dns(monkeypatch, {"jobs.example.com": ["93.184.216.34"]})

    assert assert_public_url("https://jobs.example.com/apply") == "https://jobs.example.com/apply"


@pytest.mark.parametrize(
    "addresses",
    [["127.0.0.1"], ["10.0.0.5"], ["192.168.1.20"], ["169.254.169.254"], ["::1"], ["fd00::1"],
     ["::ffff:127.0.0.1"], ["93.184.216.34", "10.0.0.5"]],
)
def test_name_pointing_to_a_private_address_is_blocked(monkeypatch, addresses):
    dns(monkeypatch, {"evil.example.com": addresses})

    with pytest.raises(ValueError, match="private"):
        assert_public_url("https://evil.example.com/apply")


def test_unresolvable_name_is_blocked(monkeypatch):
    dns(monkeypatch, {"nope.example.com": ValueError("Could not resolve nope.example.com.")})

    with pytest.raises(ValueError, match="resolve"):
        assert_public_url("https://nope.example.com/")


def test_literal_private_ip_is_blocked_without_dns(monkeypatch):
    monkeypatch.setattr(url_validation, "resolve_host", lambda host: pytest.fail("no lookup needed"))

    with pytest.raises(ValueError):
        assert_public_url("http://10.1.2.3/x")


def test_dns_check_is_skipped_when_local_urls_are_allowed(monkeypatch):
    monkeypatch.setattr(settings, "allow_local_application_urls", True)
    dns(monkeypatch, {"intranet.test": ["10.0.0.9"]})

    assert assert_public_url("http://intranet.test/apply")


def test_scheme_is_still_checked_when_local_urls_are_allowed(monkeypatch):
    monkeypatch.setattr(settings, "allow_local_application_urls", True)

    with pytest.raises(ValueError):
        assert_public_url("file:///etc/passwd")


@pytest.mark.parametrize(
    "address, public",
    [("8.8.8.8", True), ("2606:4700::1111", True), ("10.0.0.1", False), ("fe80::1%eth0", False), ("::ffff:10.0.0.1", False)],
)
def test_is_public_ip(address, public):
    assert is_public_ip(address) is public


def test_guard_asks_once_per_host():
    calls = []

    def check(url):
        calls.append(url)
        return url

    guard = NavigationGuard(check=check)

    assert guard.verdict("https://a.example.com/1") is None
    assert guard.verdict("https://a.example.com/2") is None
    assert guard.verdict("https://b.example.com/1") is None
    assert len(calls) == 2


def test_guard_remembers_a_refusal():
    def check(url):
        raise ValueError("private network")

    guard = NavigationGuard(check=check)

    assert guard.verdict("https://x.example.com/") == "private network"
    assert guard.verdict("https://x.example.com/other") == "private network"


def test_inline_content_is_never_checked():
    guard = NavigationGuard(check=lambda url: pytest.fail("not for inline content"))

    for url in ("data:text/html,hi", "blob:https://a.example/1", "about:blank"):
        assert guard.verdict(url) is None


def test_require_raises_and_records():
    def check(url):
        raise ValueError("private network")

    guard = NavigationGuard(check=check)

    with pytest.raises(BlockedDestination, match="private network"):
        guard.require("http://10.0.0.1/")

    assert guard.navigation_blocks()[0]["url"] == "http://10.0.0.1/"

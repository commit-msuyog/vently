import logging
from typing import Callable
from urllib.parse import urlparse

from app.services.url_validation import assert_public_url

logger = logging.getLogger(__name__)

# pages use these for inline content, they never leave the browser
LOCAL_SCHEMES = {"data", "blob", "about"}


class BlockedDestination(ValueError):
    """A page or redirect tried to reach an address Vently will not visit."""


class NavigationGuard:
    """Decides which addresses the browser may reach, and keeps a log of
    what was refused. The EgressProxy enforces it on every connection."""

    def __init__(self, check: Callable[[str], str] = assert_public_url):
        self.check = check
        self.blocked: list[dict] = []
        self._verdicts: dict[str, str | None] = {}

    def verdict(self, url: str) -> str | None:
        """None when the url may be visited, else the reason it may not."""

        scheme = urlparse(url).scheme.lower()

        if scheme in LOCAL_SCHEMES:
            return None

        key = f"{scheme}://{urlparse(url).netloc.lower()}"

        if key not in self._verdicts:
            try:
                self.check(url)
                self._verdicts[key] = None
            except ValueError as exc:
                self._verdicts[key] = str(exc)

        return self._verdicts[key]

    def require(self, url: str) -> None:
        reason = self.verdict(url)

        if reason:
            self.blocked.append({"url": url, "reason": reason, "navigation": True})
            raise BlockedDestination(f"Blocked: {reason}")

    def navigation_blocks(self) -> list[dict]:
        return [item for item in self.blocked if item["navigation"]]

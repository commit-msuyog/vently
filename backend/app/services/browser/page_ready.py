import time

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

# counts what a form is made of; when it stops changing the page has rendered
SIGNATURE_SCRIPT = """() => {
  const count = (selector) => document.querySelectorAll(selector).length;
  return [
    document.readyState,
    count("input"), count("textarea"), count("select"), count("button"),
    count("a[href]"), count("[role=combobox]"), count("[role=radio]"),
    document.body ? document.body.innerText.length : 0,
  ].join("|");
}"""


def has_content(signature: str) -> bool:
    """A page with nothing to click or fill has probably not rendered yet."""

    counts = signature.split("|")[1:6]  # inputs, textareas, selects, buttons, links

    return any(int(count) > 0 for count in counts)


def wait_until_ready(
    page: Page,
    timeout_ms: int = 12000,
    stable_ms: int = 800,
    interval_ms: int = 150,
) -> bool:
    """Wait until the page stops changing (client-side apps render late).

    Returns False when it kept changing until the timeout. That is not an
    error, the caller just works with what is there.
    """

    for state, limit in (("load", 8000), ("networkidle", 4000)):
        try:
            page.wait_for_load_state(state, timeout=min(timeout_ms, limit))
        except PlaywrightError:
            pass

    deadline = time.monotonic() + timeout_ms / 1000
    last = None
    stable_since = time.monotonic()

    while time.monotonic() < deadline:
        try:
            current = page.evaluate(SIGNATURE_SCRIPT)
        except PlaywrightError:
            # the page navigated while we looked, check again
            current = None

        if current is not None and current == last:
            stable_for = (time.monotonic() - stable_since) * 1000

            if stable_for >= stable_ms and (has_content(current) or stable_for >= 3000):
                return True
        else:
            last = current
            stable_since = time.monotonic()

        page.wait_for_timeout(interval_ms)

    return False

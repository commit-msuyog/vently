"""Find a single candidate form without treating a login or search as one."""
import re
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error

from app.services.browser.page_inspector import inspect_page

APPLY = re.compile(r"^(apply|apply now|apply (for|to) this (job|position|role)|start application|apply online)$", re.I)
HOSTS = {"jobs.lever.co", "jobs.eu.lever.co", "apply.workable.com",
         "jobs.dover.com", "boards.greenhouse.io", "job-boards.greenhouse.io",
         "job-boards.eu.greenhouse.io", "jobs.ashbyhq.com"}


def trusted(source, target):
    a, b = urlsplit(source), urlsplit(target)
    return (a.scheme, a.netloc) == (b.scheme, b.netloc) or (
        b.scheme == "https" and b.hostname in HOSTS and b.port in (None, 443)
        and b.username is None
    )


def application_form(form):
    fields = form["fields"]
    if any(f["type"] == "password" for f in fields):
        return False
    kinds = {f["field_category"] for f in fields}
    return bool(kinds & {"resume_upload", "cover_letter"}) or (
        "email" in kinds and bool(kinds & {"full_name", "first_name", "last_name", "phone"})
    )


def resolve(manager, url, timeout=18):
    page = manager.open_page(url, wait=False)
    deadline = time.monotonic() + timeout
    visited = set()
    since = time.monotonic()
    previous = None
    while time.monotonic() < deadline:
        try:
            if not trusted(url, page.url):
                raise ValueError("External destination needs confirmation. Enter the employer's direct form URL.")
            candidates = []
            for frame in page.frames:
                if not trusted(page.url, frame.url):
                    continue
                if not frame.locator("input,textarea,select").count():
                    continue
                info = inspect_page(frame)
                for form in info["forms"]:
                    if application_form(form):
                        candidates.append((frame, info, form))
            if len(candidates) > 1:
                raise ValueError("Multiple application forms found. Open the specific job form.")
            if candidates:
                frame, info, form = candidates[0]
                signature = (frame, frame.url, [{k: v for k, v in f.items() if k != "token"} for f in form["fields"]])
                if previous == signature:
                    manager.guard.require(frame.url)
                    return frame, dict(info, forms=[form], form_count=1)
                previous = signature
                page.wait_for_timeout(450)
                continue
            previous = None
            text = page.locator("body").inner_text(timeout=1500).lower()
            if any(x in text for x in ("performing security verification", "verify you are human", "checking your browser")):
                raise ValueError("Verification required. Complete it in your browser and use the direct application URL.")
            if page.locator('input[type=password]:visible').count() or "sign in to apply" in text:
                raise ValueError("Sign-in required. Open the listing and copy the employer's public application link.")
            if manager.last_status in (404, 410) or "no longer accepting applications" in text:
                raise ValueError("This listing is unavailable or closed.")
            if time.monotonic() - since > 2 and len(visited) < 3:
                links = page.locator("a[href]:visible, button:visible").filter(has_text=APPLY)
                if links.count() == 1:
                    link = links.first
                    href = link.evaluate("e => e.href || ''")
                    key = (page.url, href)
                    if key not in visited:
                        visited.add(key)
                        if href and href.split("#")[0] != page.url.split("#")[0]:
                            if not trusted(page.url, href):
                                raise ValueError("Confirm the external employer link by entering its direct application URL.")
                            manager.last_status = manager.navigate(page, href)
                        elif link.evaluate("e => !e.form && !e.closest('form')"):
                            link.click(timeout=1800)
                        since = time.monotonic()
        except Error:
            if page.is_closed():
                raise ValueError("Application window closed.")
        page.wait_for_timeout(250)
    raise ValueError("No supported application form appeared. Check the listing or enter a direct form URL.")

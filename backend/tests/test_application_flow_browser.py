"""prepare -> approve -> fill through the API with a real browser.

Only Gemini is replaced. The form is served from tests/fixtures on a local
web server. Skipped when Chromium is not installed.
"""

import functools
import http.server
import threading
import time
from pathlib import Path

import pytest

from app.models.job import Job
from app.services import application_tasks as tasks
from tests.conftest import TestSession

pytestmark = pytest.mark.browser

FIXTURES = Path(__file__).parent / "fixtures"
COVER_LETTER = "Dear Acme team, I would love to join."


@pytest.fixture
def form_server():
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(FIXTURES)
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/test_application.html"
    finally:
        server.shutdown()


@pytest.fixture
def real_browser_flow(monkeypatch):
    from app.core.config import settings
    from app.services.browser.browser_manager import BrowserManager

    manager = BrowserManager()

    monkeypatch.setattr(settings, "playwright_headless", True)

    try:
        manager.start()
    except Exception as exc:
        manager.close()
        pytest.skip(f"Chromium is not available: {exc}")

    manager.close()

    monkeypatch.setattr(settings, "allow_local_application_urls", True)
    monkeypatch.setattr(tasks, "SessionLocal", TestSession)
    monkeypatch.setattr(
        "app.services.application_orchestrator.generate_cover_letter",
        lambda **kwargs: COVER_LETTER,
    )


def wait_for(client, headers, application_id, field, done_values, timeout=60):
    deadline = time.time() + timeout

    while time.time() < deadline:
        body = client.get(
            f"/api/v1/applications/{application_id}", headers=headers
        ).json()

        if body[field] in done_values:
            return body

        time.sleep(0.25)

    pytest.fail(f"{field} stayed {body[field]!r}: {body}")


def test_prepare_approve_fill_with_a_real_browser(
    client, auth_headers, db_session, form_server, real_browser_flow
):
    client.post(
        "/api/v1/profile/",
        json={"phone": "9876543210", "location": "Delhi"},
        headers=auth_headers,
    )
    job = Job(
        title="AI Intern",
        company="Acme",
        job_url=form_server,
        source_platform="test",
        description="Work on machine learning models.",
    )
    db_session.add(job)
    db_session.commit()

    prepared = client.post(
        f"/api/v1/applications/{job.id}/prepare", json={}, headers=auth_headers
    )

    assert prepared.status_code == 202
    assert prepared.json()["preparation_status"] == "running"

    application_id = prepared.json()["id"]
    body = wait_for(
        client, auth_headers, application_id, "preparation_status", {"prepared", "failed"}
    )

    assert body["preparation_status"] == "prepared", body["preparation_error"]
    assert body["review_status"] == "pending_review"
    assert body["generated_cover_letter"] == COVER_LETTER
    assert body["application_url"] == form_server

    # the dry run must not fill the cover letter before approval
    assert "approved_fill_result" not in (body["preparation_data"] or {})

    # fill is refused until the letter is approved
    early = client.post(
        f"/api/v1/applications/{application_id}/fill", headers=auth_headers
    )
    assert early.status_code == 409

    approved = client.patch(
        f"/api/v1/applications/{application_id}/review",
        json={"review_status": "approved", "approved_cover_letter": "My edited letter."},
        headers=auth_headers,
    )
    assert approved.json()["approved_cover_letter"] == "My edited letter."

    filled = client.post(
        f"/api/v1/applications/{application_id}/fill", headers=auth_headers
    )
    assert filled.status_code == 202

    body = wait_for(
        client, auth_headers, application_id, "fill_status", {"filled", "failed"}
    )

    assert body["fill_status"] == "filled", body["fill_error"]

    results = body["preparation_data"]["approved_fill_result"]["results"]
    by_field = {r["field"].get("id") or r["field"].get("name"): r for r in results}

    assert by_field["first_name"]["status"] == "filled"
    assert by_field["email"]["status"] == "filled"
    assert by_field["cover_letter"]["status"] == "filled"
    assert by_field["privacy_consent"]["status"] == "skipped"

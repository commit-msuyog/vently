from concurrent.futures import Future

import pytest

from app.models.application import Application
from app.models.job import Job
from app.models.resume import Resume
from app.services import application_tasks as tasks
from tests.conftest import TestSession, register_and_login


PREPARE = "/api/v1/applications/{job_id}/prepare"
FILL = "/api/v1/applications/{application_id}/fill"
DETAIL = "/api/v1/applications/{application_id}"


class Runner:
    """Stands in for the browser thread: stores jobs, runs them on demand."""

    def __init__(self):
        self.calls = []

    def __call__(self, fn, *args, **kwargs):
        self.calls.append((fn, args, kwargs))
        return Future()

    def run_all(self):
        calls, self.calls = self.calls, []

        for fn, args, kwargs in calls:
            fn(*args, **kwargs)


@pytest.fixture
def runner(monkeypatch):
    fake = Runner()
    monkeypatch.setattr(
        "app.api.v1.applications.run_in_browser_thread", fake
    )
    monkeypatch.setattr(tasks, "SessionLocal", TestSession)
    return fake


@pytest.fixture
def job(db_session):
    job = Job(
        title="AI Intern",
        company="Acme",
        job_url="https://jobs.example.com/ai-intern",
        source_platform="test",
        description="Work on ML models.",
    )
    db_session.add(job)
    db_session.commit()
    return job


def fake_orchestrator(monkeypatch, result=None, error=None):
    class FakeOrchestrator:
        instances = []

        def __init__(self, db):
            self.db = db
            self.closed = False
            FakeOrchestrator.instances.append(self)

        def prepare_application(self, url, user_id, job_id, resume_id=None):
            if error:
                raise error

            if result is not None:
                return result

            application = (
                self.db.query(Application)
                .filter(
                    Application.user_id == user_id,
                    Application.job_id == job_id,
                )
                .first()
            )
            application.application_url = url
            application.generated_cover_letter = "Dear Acme team"
            application.review_status = "pending_review"
            self.db.commit()

            return {"status": "prepared"}

        def close(self):
            self.closed = True

    monkeypatch.setattr(tasks, "ApplicationOrchestrator", FakeOrchestrator)
    return FakeOrchestrator


def fake_filler(monkeypatch, error=None):
    class FakeFiller:
        instances = []

        def __init__(self, db):
            self.closed = False
            FakeFiller.instances.append(self)

        def fill_approved_application(self, application_id, user_id):
            if error:
                raise error

            return {"fill_result": {"filled": 3, "skipped": 1}}

        def close(self):
            self.closed = True

    monkeypatch.setattr(tasks, "ApprovedApplicationFiller", FakeFiller)

    kept = []
    monkeypatch.setattr(tasks, "keep_session_open", kept.append)

    return FakeFiller, kept


def approve(db_session, application_id):
    application = db_session.get(Application, application_id)
    application.review_status = "approved"
    application.approved_cover_letter = "Approved letter"
    db_session.commit()


def get_application(client, headers, application_id):
    response = client.get(
        DETAIL.format(application_id=application_id), headers=headers
    )
    return response.json()


def test_prepare_requires_login(client, job):
    response = client.post(PREPARE.format(job_id=job.id), json={})

    assert response.status_code in (401, 403)


def test_prepare_unknown_job(client, auth_headers, runner):
    response = client.post(
        PREPARE.format(job_id=9999), json={}, headers=auth_headers
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "url",
    ["http://localhost:8000/form", "http://169.254.169.254/x", "http://10.0.0.1/x"],
)
def test_prepare_blocks_private_urls(client, auth_headers, runner, job, url):
    response = client.post(
        PREPARE.format(job_id=job.id),
        json={"application_url": url},
        headers=auth_headers,
    )

    assert response.status_code == 422
    assert runner.calls == []


def test_prepare_rejects_non_http_url(client, auth_headers, runner, job):
    response = client.post(
        PREPARE.format(job_id=job.id),
        json={"application_url": "file:///etc/passwd"},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_prepare_rejects_someone_elses_resume(
    client, auth_headers, runner, job, db_session
):
    other = register_and_login(client, "other@example.com")
    other_id = client.get("/api/v1/users/me", headers=other).json()["id"]

    resume = Resume(
        user_id=other_id,
        original_filename="cv.pdf",
        stored_filename="abc.pdf",
        storage_path="uploads/resumes/abc.pdf",
        file_size=10,
        content_type="application/pdf",
    )
    db_session.add(resume)
    db_session.commit()

    response = client.post(
        PREPARE.format(job_id=job.id),
        json={"resume_id": resume.id},
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert runner.calls == []


def test_prepare_runs_in_background(
    client, auth_headers, runner, job, monkeypatch
):
    orchestrator = fake_orchestrator(monkeypatch)

    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )

    assert response.status_code == 202
    body = response.json()
    assert body["preparation_status"] == "running"
    assert len(runner.calls) == 1

    # second request while running is refused
    again = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )
    assert again.status_code == 409

    runner.run_all()

    done = get_application(client, auth_headers, body["id"])
    assert done["preparation_status"] == "prepared"
    assert done["preparation_error"] is None
    assert done["review_status"] == "pending_review"
    assert done["generated_cover_letter"] == "Dear Acme team"
    assert orchestrator.instances[0].closed is True


def test_prepare_uses_given_url_or_the_job_url(
    client, auth_headers, runner, job, monkeypatch
):
    fake_orchestrator(monkeypatch)

    client.post(
        PREPARE.format(job_id=job.id),
        json={"application_url": "https://boards.example.com/apply/1"},
        headers=auth_headers,
    )

    # run_prepare(application_id, user_id, job_id, url, resume_id)
    assert runner.calls[0][1][3] == "https://boards.example.com/apply/1"
    runner.run_all()

    client.post(PREPARE.format(job_id=job.id), json={}, headers=auth_headers)

    assert runner.calls[0][1][3] == job.job_url


def test_prepare_without_form_is_marked_failed(
    client, auth_headers, runner, job, monkeypatch
):
    fake_orchestrator(
        monkeypatch,
        result={"status": "review_required", "message": "No application forms detected."},
    )

    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )
    runner.run_all()

    done = get_application(client, auth_headers, response.json()["id"])
    assert done["preparation_status"] == "failed"
    assert done["preparation_error"] == "No application forms detected."


def test_prepare_shows_our_own_error_messages(
    client, auth_headers, runner, job, monkeypatch
):
    orchestrator = fake_orchestrator(
        monkeypatch, error=ValueError("Job description is unavailable.")
    )

    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )
    runner.run_all()

    done = get_application(client, auth_headers, response.json()["id"])
    assert done["preparation_status"] == "failed"
    assert done["preparation_error"] == "Job description is unavailable."
    assert orchestrator.instances[0].closed is True


def test_prepare_hides_unexpected_error_details(
    client, auth_headers, runner, job, monkeypatch
):
    fake_orchestrator(
        monkeypatch, error=RuntimeError("secret key abc123 leaked")
    )

    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )
    runner.run_all()

    done = get_application(client, auth_headers, response.json()["id"])
    assert done["preparation_status"] == "failed"
    assert "abc123" not in done["preparation_error"]
    assert done["preparation_error"] == tasks.GENERIC_ERROR


def test_failed_prepare_can_be_retried(
    client, auth_headers, runner, job, monkeypatch
):
    fake_orchestrator(monkeypatch, error=RuntimeError("boom"))

    first = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )
    runner.run_all()

    fake_orchestrator(monkeypatch)

    second = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )
    runner.run_all()

    assert second.status_code == 202
    assert second.json()["id"] == first.json()["id"]
    assert (
        get_application(client, auth_headers, first.json()["id"])[
            "preparation_status"
        ]
        == "prepared"
    )


def prepared_application(client, auth_headers, runner, job, monkeypatch):
    fake_orchestrator(monkeypatch)
    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )
    runner.run_all()
    return response.json()["id"]


def test_fill_needs_approval_first(
    client, auth_headers, runner, job, monkeypatch
):
    application_id = prepared_application(
        client, auth_headers, runner, job, monkeypatch
    )

    response = client.post(
        FILL.format(application_id=application_id), headers=auth_headers
    )

    assert response.status_code == 409
    assert runner.calls == []


def test_fill_unknown_or_foreign_application(
    client, auth_headers, runner, job, monkeypatch
):
    application_id = prepared_application(
        client, auth_headers, runner, job, monkeypatch
    )
    other = register_and_login(client, "other@example.com")

    assert (
        client.post(FILL.format(application_id=9999), headers=auth_headers).status_code
        == 404
    )
    assert (
        client.post(
            FILL.format(application_id=application_id), headers=other
        ).status_code
        == 404
    )


def test_fill_keeps_browser_open_when_not_headless(
    client, auth_headers, runner, job, db_session, monkeypatch
):
    monkeypatch.setattr(tasks.settings, "playwright_headless", False)
    application_id = prepared_application(
        client, auth_headers, runner, job, monkeypatch
    )
    approve(db_session, application_id)
    filler, kept = fake_filler(monkeypatch)

    response = client.post(
        FILL.format(application_id=application_id), headers=auth_headers
    )

    assert response.status_code == 202
    assert response.json()["fill_status"] == "running"

    runner.run_all()

    done = get_application(client, auth_headers, application_id)
    assert done["fill_status"] == "filled"
    assert done["preparation_data"]["approved_fill_result"] == {
        "filled": 3,
        "skipped": 1,
    }
    assert kept == [filler.instances[0]]
    assert filler.instances[0].closed is False


def test_fill_closes_browser_when_headless(
    client, auth_headers, runner, job, db_session, monkeypatch
):
    monkeypatch.setattr(tasks.settings, "playwright_headless", True)
    application_id = prepared_application(
        client, auth_headers, runner, job, monkeypatch
    )
    approve(db_session, application_id)
    filler, kept = fake_filler(monkeypatch)

    client.post(FILL.format(application_id=application_id), headers=auth_headers)
    runner.run_all()

    assert kept == []
    assert filler.instances[0].closed is True
    assert (
        get_application(client, auth_headers, application_id)["fill_status"]
        == "filled"
    )


def test_fill_failure_is_recorded(
    client, auth_headers, runner, job, db_session, monkeypatch
):
    application_id = prepared_application(
        client, auth_headers, runner, job, monkeypatch
    )
    approve(db_session, application_id)
    filler, kept = fake_filler(monkeypatch, error=RuntimeError("browser crashed"))

    client.post(FILL.format(application_id=application_id), headers=auth_headers)
    runner.run_all()

    done = get_application(client, auth_headers, application_id)
    assert done["fill_status"] == "failed"
    assert done["fill_error"] == tasks.GENERIC_ERROR
    assert kept == []
    assert filler.instances[0].closed is True


def test_fill_refused_while_another_task_runs(
    client, auth_headers, runner, job, db_session, monkeypatch
):
    application_id = prepared_application(
        client, auth_headers, runner, job, monkeypatch
    )
    approve(db_session, application_id)
    fake_filler(monkeypatch)

    first = client.post(
        FILL.format(application_id=application_id), headers=auth_headers
    )
    second = client.post(
        FILL.format(application_id=application_id), headers=auth_headers
    )

    assert first.status_code == 202
    assert second.status_code == 409


def test_restart_marks_running_tasks_as_failed(
    client, auth_headers, runner, job, db_session, monkeypatch
):
    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )
    application_id = response.json()["id"]

    tasks.reset_interrupted_tasks()

    done = get_application(client, auth_headers, application_id)
    assert done["preparation_status"] == "failed"
    assert "restart" in done["preparation_error"]


@pytest.mark.parametrize("eligible", [False, True])
def test_automatic_fill_respects_match(client, auth_headers, runner, job, monkeypatch, eligible):
    fake_orchestrator(monkeypatch)
    filler, _ = fake_filler(monkeypatch)
    monkeypatch.setattr("app.api.v1.applications.get_job_match", lambda *args: {
        "analysis_available": True, "eligible": eligible,
        "matches_preferences": True, "match_score": 99,
    })
    response = client.post(PREPARE.format(job_id=job.id), headers=auth_headers,
                           json={"auto_fill": True})
    if not eligible:
        assert response.status_code == 422
        assert not runner.calls
        return
    assert response.status_code == 202
    runner.run_all()
    result = get_application(client, auth_headers, response.json()["id"])
    assert result["fill_status"] == "filled"
    assert result["status"] == "saved"
    assert len(filler.instances) == 1


def test_browser_fields_only_for_approved_owner(client, auth_headers, runner, job, monkeypatch, db_session):
    fake_orchestrator(monkeypatch)
    response = client.post(PREPARE.format(job_id=job.id), headers=auth_headers, json={})
    runner.run_all()
    aid = response.json()["id"]
    endpoint = f"/api/v1/applications/{aid}/browser-fields"
    assert client.get(endpoint, headers=auth_headers).status_code == 409
    record = db_session.get(Application, aid)
    record.preparation_data = {"page": {"url": job.job_url}, "browser_fields": [
        {"type": "email", "name": "email", "field_category": "email"}]}
    approve(db_session, aid)
    result = client.get(endpoint, headers=auth_headers)
    assert result.status_code == 200
    assert result.json()["items"][0]["value"] == "user@example.com"
    assert result.headers["cache-control"] == "no-store"
    other = register_and_login(client, "second@example.com")
    assert client.get(endpoint, headers=other).status_code == 404


def test_signed_in_tab(client, auth_headers, job, runner, monkeypatch, db_session):
    def unexpected(*args):
        raise AssertionError("Server browser should not start")

    monkeypatch.setattr("app.services.application_orchestrator.resolve", unexpected)
    monkeypatch.setattr("app.services.application_orchestrator.generate_cover_letter",
                        lambda **kw: "Draft")
    capture = {
        "capture_id": "adefcdf0-ab11-4000-a015-cd4123123445",
        "origin": "https://jobs.example.com",
        "fields": [{"tag": "input", "type": "email"},
                   {"tag": "input", "type": "text", "label": "First name"}],
    }
    path = PREPARE.format(job_id=job.id)
    for bad in ({"auto_fill": True}, {"application_url": job.job_url},
                {"browser_capture": dict(capture, origin=job.job_url)},
                {"browser_capture": dict(capture, fields=[{"tag": "input", "value": "secret"}])}):
        assert client.post(path, headers=auth_headers,
                           json={"browser_capture": capture, **bad}).status_code == 422
    response = client.post(path, headers=auth_headers, json={"browser_capture": capture})
    assert response.status_code == 202, response.text
    aid = response.json()["id"]
    runner.run_all()
    assert get_application(client, auth_headers, aid)["preparation_status"] == "prepared"
    fields = DETAIL.format(application_id=aid) + "/browser-fields"
    assert client.get(fields, headers=auth_headers).status_code == 409
    approve(db_session, aid)
    payload = client.get(fields, headers=auth_headers).json()
    assert payload["capture_id"] == capture["capture_id"]
    assert payload["items"][0]["field"]["slot"] == 0
    assert client.post(FILL.format(application_id=aid), headers=auth_headers).status_code == 409

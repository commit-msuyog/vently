import pytest

from app.models.job import Job
from app.services import job_discovery
from tests.test_application_flow import fake_orchestrator, runner  # noqa: F401


def make_job(title, url, platform="Test"):
    return {
        "title": title,
        "company": "Acme",
        "location": "Remote",
        "description": f"{title} description",
        "job_url": url,
        "source_platform": platform,
        "employment_type": None,
        "posted_at": None,
    }


@pytest.fixture
def sources(monkeypatch):
    """Replace every job source with a fake and record how it was called."""

    calls = {"greenhouse": [], "lever": []}
    data = {"greenhouse": {}, "lever": {}}

    def fake_greenhouse(board, query=""):
        calls["greenhouse"].append((board, query))
        result = data["greenhouse"].get(board, [])

        if isinstance(result, Exception):
            raise result

        return result

    def fake_lever(site, query=""):
        calls["lever"].append((site, query))
        result = data["lever"].get(site, [])

        if isinstance(result, Exception):
            raise result

        return result

    monkeypatch.setattr(job_discovery, "search_himalayas_jobs", lambda **kw: [])
    monkeypatch.setattr(job_discovery, "search_remoteok_jobs", lambda **kw: [])
    monkeypatch.setattr(job_discovery, "fetch_greenhouse_jobs", fake_greenhouse)
    monkeypatch.setattr(job_discovery, "fetch_lever_jobs", fake_lever)
    monkeypatch.setattr(job_discovery, "analyze_and_save_job", lambda db, job: None)
    monkeypatch.setattr(job_discovery.settings, "greenhouse_boards", "")
    monkeypatch.setattr(job_discovery.settings, "lever_sites", "")

    return type("Sources", (), {"calls": calls, "data": data})


def test_boards_from_settings_are_searched(db_session, sources, monkeypatch):
    monkeypatch.setattr(job_discovery.settings, "greenhouse_boards", "acme, beta")
    monkeypatch.setattr(job_discovery.settings, "lever_sites", "gamma")
    sources.data["greenhouse"]["acme"] = [make_job("ML Intern", "https://g/1", "Greenhouse")]
    sources.data["lever"]["gamma"] = [make_job("AI Intern", "https://l/1", "Lever")]

    result = job_discovery.discover_jobs(db_session, query="intern")

    assert sources.calls["greenhouse"] == [("acme", "intern"), ("beta", "intern")]
    assert sources.calls["lever"] == [("gamma", "intern")]
    assert result["sources"]["Greenhouse: acme"] == 1
    assert result["sources"]["Greenhouse: beta"] == 0
    assert result["sources"]["Lever: gamma"] == 1
    assert result["saved_count"] == 2
    assert {j.source_platform for j in db_session.query(Job).all()} == {
        "Greenhouse",
        "Lever",
    }


def test_request_boards_replace_the_settings(db_session, sources, monkeypatch):
    monkeypatch.setattr(job_discovery.settings, "greenhouse_boards", "from-settings")

    job_discovery.discover_jobs(
        db_session,
        query="x",
        greenhouse_boards=["from-request"],
        lever_sites=["lever-co"],
    )

    assert sources.calls["greenhouse"] == [("from-request", "x")]
    assert sources.calls["lever"] == [("lever-co", "x")]


def test_empty_list_turns_company_boards_off(db_session, sources, monkeypatch):
    monkeypatch.setattr(job_discovery.settings, "greenhouse_boards", "acme")

    job_discovery.discover_jobs(
        db_session, query="x", greenhouse_boards=[], lever_sites=[]
    )

    assert sources.calls == {"greenhouse": [], "lever": []}


def test_no_company_boards_by_default(db_session, sources):
    job_discovery.discover_jobs(db_session, query="x")

    assert sources.calls == {"greenhouse": [], "lever": []}


def test_one_broken_board_does_not_stop_the_others(db_session, sources):
    sources.data["greenhouse"]["broken"] = RuntimeError("404 not found")
    sources.data["greenhouse"]["good"] = [make_job("ML Intern", "https://g/1", "Greenhouse")]
    sources.data["lever"]["gone"] = ValueError("Lever site 'gone' was not found.")

    result = job_discovery.discover_jobs(
        db_session,
        query="x",
        greenhouse_boards=["broken", "good"],
        lever_sites=["gone"],
    )

    assert result["saved_count"] == 1
    assert result["sources"]["Greenhouse: broken"] == 0
    assert result["source_errors"]["Greenhouse: broken"] == "404 not found"
    assert "not found" in result["source_errors"]["Lever: gone"]


def test_location_filter_applies_to_company_boards(db_session, sources):
    delhi = make_job("Delhi Job", "https://g/1", "Greenhouse")
    delhi["location"] = "Delhi, India"
    berlin = make_job("Berlin Job", "https://g/2", "Greenhouse")
    berlin["location"] = "Berlin"
    sources.data["greenhouse"]["acme"] = [delhi, berlin]

    result = job_discovery.discover_jobs(
        db_session, query="x", location="delhi", greenhouse_boards=["acme"]
    )

    assert result["saved_count"] == 1
    assert db_session.query(Job).one().title == "Delhi Job"


def test_known_jobs_are_not_saved_twice(db_session, sources):
    sources.data["greenhouse"]["acme"] = [
        make_job("ML Intern", "https://g/1", "Greenhouse"),
        make_job("ML Intern again", "https://g/1", "Greenhouse"),
    ]

    first = job_discovery.discover_jobs(
        db_session, query="x", greenhouse_boards=["acme"]
    )
    second = job_discovery.discover_jobs(
        db_session, query="x", greenhouse_boards=["acme"]
    )

    assert first["saved_count"] == 1
    assert second["saved_count"] == 0
    assert db_session.query(Job).count() == 1


def test_a_failed_analysis_does_not_lose_other_jobs(
    db_session, sources, monkeypatch
):
    sources.data["greenhouse"]["acme"] = [
        make_job("First", "https://g/1", "Greenhouse"),
        make_job("Second", "https://g/2", "Greenhouse"),
        make_job("Third", "https://g/3", "Greenhouse"),
    ]

    def analyze(db, job):
        if job.title == "Second":
            raise RuntimeError("Gemini is down")

    monkeypatch.setattr(job_discovery, "analyze_and_save_job", analyze)

    result = job_discovery.discover_jobs(
        db_session, query="x", greenhouse_boards=["acme"]
    )

    saved = sorted(j.title for j in db_session.query(Job).all())

    assert saved == ["First", "Second", "Third"]
    assert result["analysis_errors"] == {"https://g/2": "Gemini is down"}
    assert result["analyzed_count"] == 2


# ---- API

def test_discover_endpoint_passes_boards_through(
    client, auth_headers, monkeypatch
):
    seen = {}

    def fake_discover(**kwargs):
        seen.update(kwargs)
        return {"saved_count": 0}

    monkeypatch.setattr("app.api.v1.jobs.discover_jobs", fake_discover)

    response = client.post(
        "/api/v1/jobs/discover",
        json={
            "query": "intern",
            "greenhouse_boards": [" acme ", "beta-co"],
            "lever_sites": ["gamma"],
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert seen["greenhouse_boards"] == ["acme", "beta-co"]
    assert seen["lever_sites"] == ["gamma"]


def test_discover_endpoint_without_boards_uses_the_settings(
    client, auth_headers, monkeypatch
):
    seen = {}
    monkeypatch.setattr(
        "app.api.v1.jobs.discover_jobs",
        lambda **kwargs: seen.update(kwargs) or {"saved_count": 0},
    )

    client.post(
        "/api/v1/jobs/discover", json={"query": "intern"}, headers=auth_headers
    )

    assert seen["greenhouse_boards"] is None
    assert seen["lever_sites"] is None


@pytest.mark.parametrize(
    "field, value",
    [
        ("greenhouse_boards", ["../admin"]),
        ("greenhouse_boards", ["ok", "bad token"]),
        ("lever_sites", ["a/b"]),
        ("lever_sites", ["x" * 81]),
        ("greenhouse_boards", [f"b{i}" for i in range(21)]),
    ],
)
def test_discover_endpoint_rejects_bad_board_names(
    client, auth_headers, monkeypatch, field, value
):
    monkeypatch.setattr("app.api.v1.jobs.discover_jobs", lambda **kw: {})

    response = client.post(
        "/api/v1/jobs/discover",
        json={"query": "x", field: value},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_prepare_opens_the_lever_apply_page(
    client, auth_headers, db_session, runner, monkeypatch
):
    fake_orchestrator(monkeypatch)
    job = Job(
        title="AI Intern",
        company="Acme",
        job_url="https://jobs.lever.co/acme/abc",
        source_platform="Lever",
        description="x",
    )
    db_session.add(job)
    db_session.commit()

    response = client.post(
        f"/api/v1/applications/{job.id}/prepare", json={}, headers=auth_headers
    )

    assert response.status_code == 202
    # run_prepare(application_id, user_id, job_id, url, resume_id)
    assert runner.calls[0][1][3] == "https://jobs.lever.co/acme/abc/apply"

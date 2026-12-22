from datetime import timezone

import pytest
import requests

from app.services.job_sources import greenhouse, lever
from app.services.job_sources.apply_urls import default_application_url
from app.services.job_sources.text_utils import html_to_text, matches_query


class FakeResponse:
    def __init__(self, payload=None, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")


def fake_get(monkeypatch, module, responses):
    """responses: one FakeResponse per call, in order. Returns the call log."""

    calls = []
    queue = list(responses)

    def get(url, params=None, headers=None, timeout=None):
        calls.append({"url": url, "params": params, "timeout": timeout})
        return queue.pop(0)

    monkeypatch.setattr(module.requests, "get", get)
    return calls


# ---- text helpers

def test_html_is_turned_into_text():
    html = "<p>Build <b>ML</b> models</p><ul><li>Python</li><li>SQL</li></ul>"

    assert html_to_text(html) == "Build ML models\nPython\nSQL"


def test_escaped_html_from_greenhouse_is_handled():
    escaped = "&lt;p&gt;Join us &amp;amp; build&lt;/p&gt;&lt;p&gt;Remote&lt;/p&gt;"

    assert html_to_text(escaped) == "Join us & build\nRemote"


def test_script_tags_do_not_survive_as_markup():
    text = html_to_text("<p>Hi</p><script>alert(1)</script>")

    assert "<" not in text and ">" not in text


def test_html_to_text_handles_empty_values():
    assert html_to_text(None) == ""
    assert html_to_text("") == ""


def test_query_words_can_appear_anywhere():
    assert matches_query("ai intern", "Intern", "works on AI") is True
    assert matches_query("ai intern", "Designer", "no match") is False
    assert matches_query("", "anything") is True
    assert matches_query("python", None, None) is False


# ---- greenhouse

GREENHOUSE_PAYLOAD = {
    "jobs": [
        {
            "id": 1,
            "title": "Machine Learning Intern",
            "absolute_url": "https://boards.greenhouse.io/acme/jobs/1",
            "location": {"name": "Bengaluru, India"},
            "first_published": "2026-12-10T08:00:00-05:00",
            "updated_at": "2026-12-12T08:00:00-05:00",
            "content": "&lt;p&gt;Work with &lt;b&gt;PyTorch&lt;/b&gt;. 2027 batch.&lt;/p&gt;",
            "departments": [{"name": "Research"}],
            "company_name": "Acme Labs",
        },
        {
            "id": 2,
            "title": "Office Manager",
            "absolute_url": "https://boards.greenhouse.io/acme/jobs/2",
            "location": None,
            "updated_at": "2026-12-01T08:00:00Z",
            "content": "&lt;p&gt;Run the office&lt;/p&gt;",
        },
        {"id": 3, "title": "No link job"},
        {"id": 4, "absolute_url": "https://boards.greenhouse.io/acme/jobs/4"},
    ]
}


def test_greenhouse_jobs_are_converted(monkeypatch):
    calls = fake_get(monkeypatch, greenhouse, [FakeResponse(GREENHOUSE_PAYLOAD)])

    jobs = greenhouse.fetch_greenhouse_jobs("acme")

    assert calls[0]["url"] == "https://boards-api.greenhouse.io/v1/boards/acme/jobs"
    assert calls[0]["params"] == {"content": "true"}
    assert calls[0]["timeout"] == 30
    assert len(jobs) == 2

    first = jobs[0]
    assert first == {
        "title": "Machine Learning Intern",
        "company": "Acme Labs",
        "location": "Bengaluru, India",
        "description": "Work with PyTorch. 2027 batch.",
        "job_url": "https://boards.greenhouse.io/acme/jobs/1",
        "source_platform": "Greenhouse",
        "employment_type": None,
        "posted_at": first["posted_at"],
    }
    assert first["posted_at"].tzinfo is not None


def test_greenhouse_company_name_falls_back_to_the_token(monkeypatch):
    fake_get(monkeypatch, greenhouse, [FakeResponse(GREENHOUSE_PAYLOAD)])

    jobs = greenhouse.fetch_greenhouse_jobs("acme-labs")

    assert jobs[1]["company"] == "Acme Labs"
    assert jobs[1]["location"] is None


def test_greenhouse_query_filters_title_description_and_department(monkeypatch):
    fake_get(monkeypatch, greenhouse, [FakeResponse(GREENHOUSE_PAYLOAD)] * 3)

    assert [j["title"] for j in greenhouse.fetch_greenhouse_jobs("acme", query="pytorch")] == [
        "Machine Learning Intern"
    ]
    assert [j["title"] for j in greenhouse.fetch_greenhouse_jobs("acme", query="research intern")] == [
        "Machine Learning Intern"
    ]
    assert greenhouse.fetch_greenhouse_jobs("acme", query="kubernetes") == []


def test_greenhouse_newest_first_and_capped(monkeypatch):
    payload = {
        "jobs": [
            {
                "title": f"Job {day}",
                "absolute_url": f"https://boards.greenhouse.io/acme/jobs/{day}",
                "updated_at": f"2026-12-{day:02d}T00:00:00Z",
            }
            for day in (3, 9, 5, 1)
        ]
    }
    fake_get(monkeypatch, greenhouse, [FakeResponse(payload)])

    jobs = greenhouse.fetch_greenhouse_jobs("acme", limit=2)

    assert [j["title"] for j in jobs] == ["Job 9", "Job 5"]


def test_greenhouse_default_cap_comes_from_settings(monkeypatch):
    monkeypatch.setattr(greenhouse.settings, "max_jobs_per_source", 1)
    fake_get(monkeypatch, greenhouse, [FakeResponse(GREENHOUSE_PAYLOAD)])

    assert len(greenhouse.fetch_greenhouse_jobs("acme")) == 1


def test_greenhouse_http_errors_are_raised(monkeypatch):
    fake_get(monkeypatch, greenhouse, [FakeResponse(status_code=404)])

    with pytest.raises(requests.HTTPError):
        greenhouse.fetch_greenhouse_jobs("missing")


@pytest.mark.parametrize(
    "token",
    ["", "a/b", "../etc", "acme?x=1", "acme jobs", "x" * 81, "acme#frag", "http://evil"],
)
def test_greenhouse_rejects_bad_tokens_before_any_request(monkeypatch, token):
    calls = fake_get(monkeypatch, greenhouse, [])

    with pytest.raises(ValueError):
        greenhouse.fetch_greenhouse_jobs(token)

    assert calls == []


# ---- lever

LEVER_PAYLOAD = [
    {
        "id": "abc",
        "text": "  Data Science Intern ",
        "hostedUrl": "https://jobs.lever.co/acme-labs/abc",
        "applyUrl": "https://jobs.lever.co/acme-labs/abc/apply",
        "createdAt": 1765350000000,
        "workplaceType": "remote",
        "categories": {
            "location": "Pune",
            "team": "Data",
            "department": "Engineering",
            "commitment": "Intern",
        },
        "descriptionPlain": "Analyse data with Python.",
        "lists": [
            {"text": "Requirements", "content": "<li>SQL</li><li>Statistics</li>"}
        ],
        "additionalPlain": "We are an equal opportunity employer.",
    },
    {
        "id": "def",
        "text": "Account Executive",
        "hostedUrl": "https://jobs.lever.co/acme-labs/def",
        "categories": {"location": "Delhi", "commitment": "Full-time"},
        "workplaceType": "on-site",
        "description": "<div>Sell things</div>",
    },
    {"id": "ghi", "text": "No url"},
    "not a dict",
]


def test_lever_postings_are_converted(monkeypatch):
    calls = fake_get(monkeypatch, lever, [FakeResponse(LEVER_PAYLOAD)])

    jobs = lever.fetch_lever_jobs("acme-labs")

    assert calls[0]["url"] == "https://api.lever.co/v0/postings/acme-labs"
    assert calls[0]["params"] == {"mode": "json"}
    assert len(jobs) == 2

    intern = jobs[0]
    assert intern["title"] == "Data Science Intern"
    assert intern["company"] == "Acme Labs"
    assert intern["location"] == "Pune (Remote)"
    assert intern["job_url"] == "https://jobs.lever.co/acme-labs/abc"
    assert intern["source_platform"] == "Lever"
    assert intern["employment_type"] == "Intern"
    assert intern["posted_at"].tzinfo == timezone.utc
    assert intern["posted_at"].year == 2025
    assert intern["description"] == (
        "Analyse data with Python.\n\nRequirements\n\nSQL\nStatistics"
        "\n\nWe are an equal opportunity employer."
    )


def test_lever_html_description_is_used_when_plain_is_missing(monkeypatch):
    fake_get(monkeypatch, lever, [FakeResponse(LEVER_PAYLOAD)])

    jobs = lever.fetch_lever_jobs("acme-labs")

    assert jobs[1]["description"] == "Sell things"
    assert jobs[1]["location"] == "Delhi"
    assert jobs[1]["posted_at"] is None


def test_lever_remote_without_location(monkeypatch):
    payload = [
        {
            "text": "Engineer",
            "hostedUrl": "https://jobs.lever.co/x/1",
            "workplaceType": "remote",
            "categories": {},
        }
    ]
    fake_get(monkeypatch, lever, [FakeResponse(payload)])

    assert lever.fetch_lever_jobs("x")[0]["location"] == "Remote"


def test_lever_query_filter(monkeypatch):
    fake_get(monkeypatch, lever, [FakeResponse(LEVER_PAYLOAD)] * 2)

    assert [j["title"] for j in lever.fetch_lever_jobs("acme-labs", query="statistics")] == [
        "Data Science Intern"
    ]
    assert lever.fetch_lever_jobs("acme-labs", query="rocket") == []


def test_lever_falls_back_to_the_eu_host(monkeypatch):
    calls = fake_get(
        monkeypatch,
        lever,
        [FakeResponse(status_code=404), FakeResponse(LEVER_PAYLOAD)],
    )

    jobs = lever.fetch_lever_jobs("eu-company")

    assert len(jobs) == 2
    assert [c["url"] for c in calls] == [
        "https://api.lever.co/v0/postings/eu-company",
        "https://api.eu.lever.co/v0/postings/eu-company",
    ]


def test_lever_unknown_site(monkeypatch):
    fake_get(
        monkeypatch,
        lever,
        [FakeResponse(status_code=404), FakeResponse(status_code=404)],
    )

    with pytest.raises(ValueError, match="not found"):
        lever.fetch_lever_jobs("nope")


def test_lever_server_error_is_raised_not_hidden(monkeypatch):
    fake_get(monkeypatch, lever, [FakeResponse(status_code=500)])

    with pytest.raises(requests.HTTPError):
        lever.fetch_lever_jobs("acme")


def test_lever_unexpected_payload(monkeypatch):
    fake_get(monkeypatch, lever, [FakeResponse({"error": "x"})])

    with pytest.raises(ValueError, match="Unexpected"):
        lever.fetch_lever_jobs("acme")


@pytest.mark.parametrize("site", ["", "a/b", "../x", "a b", "a?b=1", "x" * 81])
def test_lever_rejects_bad_site_names(monkeypatch, site):
    calls = fake_get(monkeypatch, lever, [])

    with pytest.raises(ValueError):
        lever.fetch_lever_jobs(site)

    assert calls == []


def test_lever_newest_first(monkeypatch):
    payload = [
        {"text": "Old", "hostedUrl": "https://jobs.lever.co/x/1", "createdAt": 1000000000000},
        {"text": "New", "hostedUrl": "https://jobs.lever.co/x/2", "createdAt": 1700000000000},
    ]
    fake_get(monkeypatch, lever, [FakeResponse(payload)])

    assert [j["title"] for j in lever.fetch_lever_jobs("x")] == ["New", "Old"]


# ---- where the application form is

def test_lever_form_is_at_the_apply_page():
    assert (
        default_application_url("Lever", "https://jobs.lever.co/acme/abc")
        == "https://jobs.lever.co/acme/abc/apply"
    )
    assert (
        default_application_url("Lever", "https://jobs.lever.co/acme/abc/")
        == "https://jobs.lever.co/acme/abc/apply"
    )
    assert (
        default_application_url("Lever", "https://jobs.lever.co/acme/abc/apply")
        == "https://jobs.lever.co/acme/abc/apply"
    )


@pytest.mark.parametrize("platform", ["Greenhouse", "Himalayas", "Remote OK", None])
def test_other_sources_use_the_job_url(platform):
    assert (
        default_application_url(platform, "https://example.com/job/1")
        == "https://example.com/job/1"
    )

import itertools

import pytest
from sqlalchemy import event

from app.models.application import Application
from app.models.candidate_profile import CandidateProfile
from app.models.job import Job
from app.models.job_analysis import JobAnalysis
from tests.conftest import test_engine
from tests.test_application_flow import fake_orchestrator, runner  # noqa: F401

_job_numbers = itertools.count(1)

MATCHED = "/api/v1/jobs/matched"
PREPARE = "/api/v1/applications/{job_id}/prepare"


def user_id(client, headers):
    return client.get("/api/v1/users/me", headers=headers).json()["id"]


def add_profile(db_session, uid, **overrides):
    values = dict(
        user_id=uid,
        location="Delhi",
        skills=["python", "sql"],
        experience=[],
        education=[],
        graduation_year=2027,
    )
    db_session.add(CandidateProfile(**{**values, **overrides}))
    db_session.commit()


def add_job(
    db_session,
    title="AI Intern",
    minimum_years=0,
    description="Build ML models with Python.",
    location="Delhi",
    employment_type="Internship",
    required=("python",),
    analyse=True,
):
    job = Job(
        title=title,
        company="Acme",
        location=location,
        job_url=f"https://jobs.example.com/{next(_job_numbers)}",
        source_platform="test",
        employment_type=employment_type,
        description=description,
    )
    db_session.add(job)
    db_session.commit()

    if analyse:
        db_session.add(
            JobAnalysis(
                job_id=job.id,
                job_title=title,
                required_skills=list(required),
                preferred_skills=[],
                minimum_experience_years=minimum_years,
            )
        )
        db_session.commit()

    return job


def matched(client, headers, **params):
    response = client.get(MATCHED, params=params, headers=headers)
    assert response.status_code == 200
    return response.json()


def titles(items):
    return [item["title"] for item in items]


def test_every_match_has_eligibility_fields(client, auth_headers, db_session):
    add_profile(db_session, user_id(client, auth_headers))
    add_job(db_session)

    item = matched(client, auth_headers)[0]

    assert item["eligible"] is True
    assert item["ineligible_reasons"] == []
    assert item["matches_preferences"] is True
    assert item["score_confidence"] > 0


def test_experience_gate(client, auth_headers, db_session):
    add_profile(db_session, user_id(client, auth_headers))
    add_job(db_session, title="Junior Role", minimum_years=0)
    add_job(db_session, title="Senior Role", minimum_years=3)

    everything = {item["title"]: item for item in matched(client, auth_headers)}

    assert everything["Junior Role"]["eligible"] is True
    assert everything["Senior Role"]["eligible"] is False
    assert "3 year(s)" in everything["Senior Role"]["ineligible_reasons"][0]

    only = matched(client, auth_headers, eligible_only=True)

    assert titles(only) == ["Junior Role"]


def test_experience_counts_internships(client, auth_headers, db_session):
    add_profile(
        db_session,
        user_id(client, auth_headers),
        experience=[
            {
                "job_title": "Intern",
                "experience_type": "internship",
                "start_date": "2025-01-01",
                "end_date": "2026-01-01",
            }
        ],
    )
    add_job(db_session, title="Needs One Year", minimum_years=1)

    assert matched(client, auth_headers)[0]["eligible"] is True


def test_batch_gate(client, auth_headers, db_session):
    uid = user_id(client, auth_headers)
    add_profile(db_session, uid, graduation_year=2027)
    add_job(db_session, title="Old Batch", description="Hiring the 2025 batch only.")
    add_job(db_session, title="Right Batch", description="Open to 2026 and 2027 batch.")
    add_job(db_session, title="No Batch", description="Anyone can apply.")

    result = {item["title"]: item for item in matched(client, auth_headers)}

    assert result["Old Batch"]["eligible"] is False
    assert "2025 batch" in result["Old Batch"]["ineligible_reasons"][0]
    assert result["Right Batch"]["eligible"] is True
    assert result["No Batch"]["eligible"] is True


def test_batch_without_graduation_year_is_only_a_warning(
    client, auth_headers, db_session
):
    add_profile(db_session, user_id(client, auth_headers), graduation_year=None)
    add_job(db_session, description="2025 batch")

    item = matched(client, auth_headers)[0]

    assert item["eligible"] is True
    assert len(item["eligibility_warnings"]) == 1


def test_job_without_analysis_still_gets_batch_check(
    client, auth_headers, db_session
):
    add_profile(db_session, user_id(client, auth_headers), graduation_year=2027)
    add_job(db_session, description="2025 batch", analyse=False)

    item = matched(client, auth_headers)[0]

    assert item["analysis_available"] is False
    assert item["eligible"] is False
    assert item["score_confidence"] == 0.0


def test_eligible_jobs_come_first(client, auth_headers, db_session):
    add_profile(db_session, user_id(client, auth_headers))
    # perfect skills but not eligible
    add_job(db_session, title="Great But Not Eligible", minimum_years=5)
    # worse skills but eligible
    add_job(db_session, title="Weaker Eligible", required=("rust", "go", "python"))

    assert titles(matched(client, auth_headers)) == [
        "Weaker Eligible",
        "Great But Not Eligible",
    ]


def test_preferences_filter(client, auth_headers, db_session):
    add_profile(
        db_session,
        user_id(client, auth_headers),
        preferred_employment_types=["internship"],
        desired_roles=["AI Intern"],
    )
    add_job(db_session, title="AI Intern")
    add_job(db_session, title="AI Intern", employment_type="Full Time", minimum_years=0, location="Delhi 2")
    add_job(db_session, title="Backend Intern")

    everything = matched(client, auth_headers)
    filtered = matched(client, auth_headers, apply_preferences=True)

    assert len(everything) == 3
    assert len(filtered) == 1
    assert filtered[0]["title"] == "AI Intern"
    assert filtered[0]["matches_preferences"] is True
    assert all(
        item["preference_reasons"]
        for item in everything
        if not item["matches_preferences"]
    )


def test_min_score_filter(client, auth_headers, db_session):
    add_profile(db_session, user_id(client, auth_headers))
    add_job(db_session, title="Strong", required=("python",))
    add_job(db_session, title="Weak", required=("rust", "go", "c++"), minimum_years=0)
    add_job(db_session, title="Not Analysed", analyse=False)

    everything = {item["title"]: item for item in matched(client, auth_headers)}
    cutoff = (everything["Strong"]["match_score"] + everything["Weak"]["match_score"]) / 2

    assert everything["Strong"]["match_score"] > everything["Weak"]["match_score"]
    assert titles(matched(client, auth_headers, min_score=cutoff)) == ["Strong"]


@pytest.mark.parametrize("value", [-1, 101])
def test_min_score_must_be_between_0_and_100(client, auth_headers, value):
    response = client.get(MATCHED, params={"min_score": value}, headers=auth_headers)

    assert response.status_code == 422


def test_unknown_experience_requirement_lowers_confidence(
    client, auth_headers, db_session
):
    add_profile(db_session, user_id(client, auth_headers))
    add_job(db_session, title="Known", minimum_years=0)
    add_job(db_session, title="Unknown", minimum_years=None)

    result = {item["title"]: item for item in matched(client, auth_headers)}

    assert result["Known"]["score_confidence"] - result["Unknown"]["score_confidence"] == pytest.approx(0.25)


def test_remote_job_scores_location_even_without_candidate_location(
    client, auth_headers, db_session
):
    add_profile(db_session, user_id(client, auth_headers), location=None)
    add_job(db_session, location="Remote")

    assert matched(client, auth_headers)[0]["score_breakdown"]["location"] == 100.0


def test_preferred_locations_count_for_the_location_score(
    client, auth_headers, db_session
):
    add_profile(
        db_session,
        user_id(client, auth_headers),
        location="Mumbai",
        preferred_locations=["Delhi"],
    )
    add_job(db_session, location="Delhi")

    assert matched(client, auth_headers)[0]["score_breakdown"]["location"] == 100.0


def test_matching_does_not_query_once_per_job(client, auth_headers, db_session):
    add_profile(db_session, user_id(client, auth_headers))

    for number in range(6):
        add_job(db_session, title=f"Job {number}", minimum_years=0)

    statements = []

    def record(conn, cursor, statement, *args):
        statements.append(statement)

    event.listen(test_engine, "before_cursor_execute", record)

    try:
        matched(client, auth_headers)
    finally:
        event.remove(test_engine, "before_cursor_execute", record)

    assert len([s for s in statements if "FROM job_analyses" in s]) == 1


# ---- saving and preparing applications

def test_saved_application_keeps_the_match_score(client, auth_headers, db_session):
    add_profile(db_session, user_id(client, auth_headers))
    job = add_job(db_session)

    response = client.post(
        f"/api/v1/applications/{job.id}", json={}, headers=auth_headers
    )

    assert response.status_code == 201
    assert isinstance(response.json()["match_score"], float)


def test_saved_application_without_profile_has_no_score(
    client, auth_headers, db_session
):
    job = add_job(db_session)

    response = client.post(
        f"/api/v1/applications/{job.id}", json={}, headers=auth_headers
    )

    assert response.status_code == 201
    assert response.json()["match_score"] is None


def test_prepare_refuses_a_job_you_are_not_eligible_for(
    client, auth_headers, db_session, runner, monkeypatch
):
    add_profile(db_session, user_id(client, auth_headers))
    job = add_job(db_session, minimum_years=4)

    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )

    assert response.status_code == 422
    assert "Not eligible" in response.json()["detail"]
    assert "force=true" in response.json()["detail"]
    assert runner.calls == []
    assert db_session.query(Application).count() == 0


def test_force_prepares_anyway_and_saves_the_score(
    client, auth_headers, db_session, runner, monkeypatch
):
    fake_orchestrator(monkeypatch)
    add_profile(db_session, user_id(client, auth_headers))
    job = add_job(db_session, minimum_years=4)

    response = client.post(
        PREPARE.format(job_id=job.id), json={"force": True}, headers=auth_headers
    )

    assert response.status_code == 202
    assert isinstance(response.json()["match_score"], float)


def test_minimum_score_blocks_weak_matches(
    client, auth_headers, db_session, runner, monkeypatch
):
    monkeypatch.setattr("app.api.v1.applications.settings.min_apply_score", 99.0)
    add_profile(db_session, user_id(client, auth_headers), location="Mumbai")
    job = add_job(db_session, required=("rust", "go"))

    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )

    assert response.status_code == 422
    assert "below the minimum 99" in response.json()["detail"]

    forced = client.post(
        PREPARE.format(job_id=job.id), json={"force": True}, headers=auth_headers
    )

    assert forced.status_code == 202


def test_no_minimum_score_by_default(
    client, auth_headers, db_session, runner, monkeypatch
):
    fake_orchestrator(monkeypatch)
    add_profile(db_session, user_id(client, auth_headers), location="Mumbai")
    job = add_job(db_session, required=("rust", "go"))

    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )

    assert response.status_code == 202


def test_prepare_without_a_profile_is_not_blocked(
    client, auth_headers, db_session, runner, monkeypatch
):
    fake_orchestrator(monkeypatch)
    job = add_job(db_session, minimum_years=4)

    response = client.post(
        PREPARE.format(job_id=job.id), json={}, headers=auth_headers
    )

    assert response.status_code == 202

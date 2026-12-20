import pytest

from app.models.application import Application
from app.models.candidate_profile import CandidateProfile
from app.models.job import Job
from app.models.job_analysis import JobAnalysis
from tests.conftest import register_and_login


@pytest.fixture
def job(db_session):
    job = Job(
        title="AI Intern",
        company="Acme",
        location="Remote",
        job_url="https://jobs.example.com/ai-intern",
        source_platform="test",
        employment_type="internship",
        description="Build ML models with Python.",
    )
    db_session.add(job)
    db_session.commit()
    return job


def user_id(client, headers):
    return client.get("/api/v1/users/me", headers=headers).json()["id"]


def save_job(client, headers, job):
    response = client.post(
        f"/api/v1/applications/{job.id}", json={}, headers=headers
    )
    assert response.status_code == 201
    return response.json()


def set_review_state(db_session, application_id, generated="Dear Acme"):
    application = db_session.get(Application, application_id)
    application.review_status = "pending_review"
    application.generated_cover_letter = generated
    db_session.commit()


def review(client, headers, application_id, body):
    return client.patch(
        f"/api/v1/applications/{application_id}/review",
        json=body,
        headers=headers,
    )


# ---- nested job and application_url

def test_application_includes_job_details(client, auth_headers, job):
    saved = save_job(client, auth_headers, job)

    assert saved["job"] == {
        "id": job.id,
        "title": "AI Intern",
        "company": "Acme",
        "location": "Remote",
        "job_url": "https://jobs.example.com/ai-intern",
        "source_platform": "test",
        "employment_type": "internship",
    }
    assert saved["application_url"] is None


def test_list_and_detail_include_job_and_url(
    client, auth_headers, job, db_session
):
    saved = save_job(client, auth_headers, job)

    application = db_session.get(Application, saved["id"])
    application.application_url = "https://boards.example.com/apply/1"
    db_session.commit()

    listed = client.get("/api/v1/applications/", headers=auth_headers).json()
    detail = client.get(
        f"/api/v1/applications/{saved['id']}", headers=auth_headers
    ).json()

    for item in (listed[0], detail):
        assert item["job"]["title"] == "AI Intern"
        assert item["job"]["company"] == "Acme"
        assert item["application_url"] == "https://boards.example.com/apply/1"


# ---- review keeps the user's edited letter

def test_approve_uses_edited_letter(client, auth_headers, job, db_session):
    saved = save_job(client, auth_headers, job)
    set_review_state(db_session, saved["id"])

    response = review(
        client,
        auth_headers,
        saved["id"],
        {"review_status": "approved", "approved_cover_letter": "  My own words.  "},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["approved_cover_letter"] == "My own words."
    assert body["generated_cover_letter"] == "Dear Acme"
    assert body["review_status"] == "approved"


@pytest.mark.parametrize("edited", [None, "", "   "])
def test_approve_without_edit_uses_generated_letter(
    client, auth_headers, job, db_session, edited
):
    saved = save_job(client, auth_headers, job)
    set_review_state(db_session, saved["id"], generated="  Dear Acme  ")

    response = review(
        client,
        auth_headers,
        saved["id"],
        {"review_status": "approved", "approved_cover_letter": edited},
    )

    assert response.status_code == 200
    assert response.json()["approved_cover_letter"] == "Dear Acme"


def test_approve_needs_some_letter(client, auth_headers, job, db_session):
    saved = save_job(client, auth_headers, job)
    set_review_state(db_session, saved["id"], generated="")

    response = review(
        client, auth_headers, saved["id"], {"review_status": "approved"}
    )

    assert response.status_code == 422


def test_approve_edited_letter_works_without_generated_one(
    client, auth_headers, job, db_session
):
    saved = save_job(client, auth_headers, job)
    set_review_state(db_session, saved["id"], generated="")

    response = review(
        client,
        auth_headers,
        saved["id"],
        {"review_status": "approved", "approved_cover_letter": "Written by me"},
    )

    assert response.status_code == 200
    assert response.json()["approved_cover_letter"] == "Written by me"


def test_reject_clears_approved_letter(client, auth_headers, job, db_session):
    saved = save_job(client, auth_headers, job)
    set_review_state(db_session, saved["id"])

    response = review(
        client,
        auth_headers,
        saved["id"],
        {"review_status": "rejected", "approved_cover_letter": "ignored"},
    )

    assert response.status_code == 200
    assert response.json()["approved_cover_letter"] is None
    assert response.json()["review_status"] == "rejected"


def test_too_long_letter_is_rejected(client, auth_headers, job, db_session):
    saved = save_job(client, auth_headers, job)
    set_review_state(db_session, saved["id"])

    response = review(
        client,
        auth_headers,
        saved["id"],
        {"review_status": "approved", "approved_cover_letter": "x" * 10001},
    )

    assert response.status_code == 422


# ---- typed /jobs/matched

def add_profile(db_session, uid):
    db_session.add(
        CandidateProfile(
            user_id=uid,
            location="Delhi",
            skills=["python", "sql"],
            experience=[],
            education=[],
        )
    )
    db_session.commit()


def test_matched_requires_login(client):
    assert client.get("/api/v1/jobs/matched").status_code in (401, 403)


def test_matched_is_empty_without_profile(client, auth_headers, job):
    response = client.get("/api/v1/jobs/matched", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == []


def test_matched_job_without_analysis(
    client, auth_headers, job, db_session
):
    add_profile(db_session, user_id(client, auth_headers))

    response = client.get("/api/v1/jobs/matched", headers=auth_headers)

    assert response.status_code == 200
    item = response.json()[0]
    assert item["job_id"] == job.id
    assert item["analysis_available"] is False
    assert item["match_score"] is None
    assert item["message"] == "Job analysis is not available yet."
    assert item["score_breakdown"] is None
    assert item["matched_required_skills"] == []


def test_matched_job_with_analysis(client, auth_headers, job, db_session):
    add_profile(db_session, user_id(client, auth_headers))
    db_session.add(
        JobAnalysis(
            job_id=job.id,
            job_title="AI Intern",
            required_skills=["python", "pytorch"],
            preferred_skills=["sql"],
            minimum_experience_years=0,
        )
    )
    db_session.commit()

    response = client.get("/api/v1/jobs/matched", headers=auth_headers)

    assert response.status_code == 200
    item = response.json()[0]
    assert item["analysis_available"] is True
    assert isinstance(item["match_score"], float)
    assert set(item["score_breakdown"]) == {
        "skills",
        "experience",
        "role",
        "location",
    }
    assert "python" in item["matched_required_skills"]
    assert "pytorch" in item["missing_required_skills"]
    assert isinstance(item["relevant_projects"], list)


def test_matched_schema_is_in_openapi(client):
    schemas = client.get("/openapi.json").json()["components"]["schemas"]

    assert "MatchedJobResponse" in schemas
    assert "JobSummary" in schemas

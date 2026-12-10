
from sqlalchemy.orm import Session

from app.models.candidate_profile import CandidateProfile
from app.models.job import Job
from app.services.skill_normalizer import (
    normalize_skill,
    normalize_skills,
)


def calculate_job_match(
    candidate_skills: list[str],
    job: Job,
) -> dict:
    searchable_text = (
        f"{job.title or ''} "
        f"{job.description or ''}"
    ).lower()

    normalized_skills = normalize_skills(candidate_skills)

    matched_skills = [
        skill
        for skill in sorted(normalized_skills)
        if skill in searchable_text
    ]

    match_score = (
        len(matched_skills) / len(normalized_skills) * 100
        if normalized_skills
        else 0.0
    )

    return {
        "job_id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "job_url": job.job_url,
        "match_score": round(match_score, 2),
        "matched_skills": matched_skills,
    }


def get_matched_jobs(
    db: Session,
    user_id: int,
) -> list[dict]:
    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == user_id)
        .first()
    )

    if not profile:
        return []

    jobs = db.query(Job).all()

    matched_jobs = [
        calculate_job_match(profile.skills or [], job)
        for job in jobs
    ]

    matched_jobs = [
        job for job in matched_jobs
        if job["match_score"] > 0
    ]

    return sorted(
        matched_jobs,
        key=lambda job: job["match_score"],
        reverse=True,
    )

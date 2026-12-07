
from sqlalchemy.orm import Session

from app.models.candidate_profile import CandidateProfile
from app.models.job import Job


def normalize_skill(skill: str) -> str:
    return skill.strip().lower()


def calculate_job_match(
    candidate_skills: list[str],
    job: Job,
) -> dict:
    searchable_text = (
        f"{job.title or ''} "
        f"{job.description or ''}"
    ).lower()

    normalized_skills = {
        normalize_skill(skill)
        for skill in candidate_skills
        if isinstance(skill, str) and skill.strip()
    }

    matched_skills = [
        skill
        for skill in normalized_skills
        if skill in searchable_text
    ]

    if not normalized_skills:
        match_score = 0.0
    else:
        match_score = (
            len(matched_skills) / len(normalized_skills)
        ) * 100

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

    candidate_skills = profile.skills or []

    jobs = db.query(Job).all()

    matched_jobs = [
        calculate_job_match(candidate_skills, job)
        for job in jobs
    ]

    matched_jobs.sort(
        key=lambda job: job["match_score"],
        reverse=True,
    )

    return matched_jobs

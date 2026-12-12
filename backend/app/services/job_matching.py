import re

from sqlalchemy.orm import Session

from app.models.candidate_profile import CandidateProfile
from app.models.job import Job
from app.models.job_analysis import JobAnalysis
from app.services.skill_normalizer import normalize_skills


def calculate_skill_score(
    candidate_skills: list[str],
    required_skills: list[str],
    preferred_skills: list[str],
) -> dict:
    candidate = normalize_skills(candidate_skills)
    required = normalize_skills(required_skills)
    preferred = normalize_skills(preferred_skills)

    required_matches = sorted(candidate & required)
    preferred_matches = sorted(candidate & preferred)

    # Required skills have twice the importance of preferred skills.
    total_weight = (len(required) * 2) + len(preferred)
    earned_weight = (len(required_matches) * 2) + len(preferred_matches)

    score = (
        earned_weight / total_weight * 100
        if total_weight
        else 0.0
    )

    return {
        "score": round(score, 2),
        "matched_required_skills": required_matches,
        "missing_required_skills": sorted(required - candidate),
        "matched_preferred_skills": preferred_matches,
        "missing_preferred_skills": sorted(preferred - candidate),
    }


def calculate_experience_score(
    candidate_experience: list[dict],
    minimum_experience_years: int | None,
) -> float | None:
    if minimum_experience_years is None:
        return None

    if minimum_experience_years <= 0:
        return 100.0

    # Until dates are available, don't invent years of experience.
    # Project experience is still used for role relevance.
    return None



import re

from app.services.skill_normalizer import normalize_skills


def calculate_role_score(
    candidate_experience: list[dict],
    job_title: str,
    job_description: str = "",
) -> dict:
    if not candidate_experience:
        return {
            "score": 0.0,
            "relevant_projects": [],
            "matched_terms": [],
        }

    candidate_projects = []

    for item in candidate_experience:
        if not isinstance(item, dict):
            continue

        project_text = " ".join([
            str(item.get("job_title") or ""),
            str(item.get("company") or ""),
            str(item.get("description") or ""),
        ])

        if project_text.strip():
            candidate_projects.append({
                "name": item.get("company") or item.get("job_title"),
                "text": project_text.lower(),
            })

    job_text = f"{job_title or ''} {job_description or ''}".lower()

    # Extract meaningful terms from the job title and description.
    job_terms = set(
        re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", job_text)
    )

    stop_words = {
        "the", "and", "for", "with", "from", "this",
        "that", "you", "your", "our", "are", "will",
        "have", "has", "years", "year", "work", "team",
        "job", "role", "developer", "engineer", "experience",
        "skills", "required", "preferred",
    }

    job_terms -= stop_words

    if not job_terms:
        return {
            "score": 0.0,
            "relevant_projects": [],
            "matched_terms": [],
        }

    project_text = " ".join(
        project["text"] for project in candidate_projects
    )

    matched_terms = sorted(
        term for term in job_terms
        if re.search(
            rf"(?<![a-zA-Z0-9]){re.escape(term)}(?![a-zA-Z0-9])",
            project_text,
        )
    )

    score = len(matched_terms) / len(job_terms) * 100

    relevant_projects = [
        project["name"]
        for project in candidate_projects
        if project["name"]
        and any(
            re.search(
                rf"(?<![a-zA-Z0-9]){re.escape(term)}(?![a-zA-Z0-9])",
                project["text"],
            )
            for term in matched_terms
        )
    ]

    return {
        "score": round(score, 2),
        "relevant_projects": relevant_projects,
        "matched_terms": matched_terms,
    }


def calculate_location_score(
    candidate_location: str | None,
    job_location: str | None,
    work_arrangement: str | None,
) -> float | None:
    if not candidate_location or not job_location:
        return None

    candidate = candidate_location.lower().strip()
    job = job_location.lower().strip()
    arrangement = (work_arrangement or "").lower()

    if "remote" in arrangement or "remote" in job:
        return 100.0

    if candidate in job or job in candidate:
        return 100.0

    return 0.0


def calculate_job_match(
    profile: CandidateProfile,
    job: Job,
    analysis: JobAnalysis | None,
) -> dict:
    if analysis is None:
        return {
            "job_id": job.id,
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "job_url": job.job_url,
            "match_score": None,
            "analysis_available": False,
            "message": "Job analysis is not available yet.",
        }

    skills = calculate_skill_score(
        profile.skills or [],
        analysis.required_skills or [],
        analysis.preferred_skills or [],
    )

    experience_score = calculate_experience_score(
        profile.experience or [],
        analysis.minimum_experience_years,
    )

    role_result = calculate_role_score(
        candidate_experience=profile.experience or [],
        job_title=analysis.job_title or job.title,
        job_description=job.description or "",
    )

    role_score = role_result["score"]

    location_score = calculate_location_score(
        profile.location,
        job.location,
        analysis.work_arrangement,
    )

    # Redistribute weights across available dimensions.
    components = [
        (skills["score"], 50),
        (experience_score, 25),
        (role_score, 15),
        (location_score, 10),
    ]

    available = [
        (score, weight)
        for score, weight in components
        if score is not None
    ]

    total_weight = sum(weight for _, weight in available)

    overall_score = (
        sum(score * weight for score, weight in available)
        / total_weight
        if total_weight
        else 0.0
    )

    return {
        "job_id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "job_url": job.job_url,
        "match_score": round(overall_score, 2),
        "analysis_available": True,
        "score_breakdown": {
            "skills": skills["score"],
            "experience": experience_score,
            "role": role_score,
            "location": location_score,
        },
        "matched_required_skills": skills["matched_required_skills"],
        "missing_required_skills": skills["missing_required_skills"],
        "matched_preferred_skills": skills["matched_preferred_skills"],
        "missing_preferred_skills": skills["missing_preferred_skills"],
        "relevant_projects": role_result["relevant_projects"],
        "matched_role_terms": role_result["matched_terms"],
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

    matched_jobs = []

    for job in jobs:
        analysis = (
            db.query(JobAnalysis)
            .filter(JobAnalysis.job_id == job.id)
            .first()
        )

        matched_jobs.append(
            calculate_job_match(profile, job, analysis)
        )

    return sorted(
        matched_jobs,
        key=lambda item: item["match_score"] or 0,
        reverse=True,
    )

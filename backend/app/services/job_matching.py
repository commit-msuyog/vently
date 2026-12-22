import re
from datetime import date
from sqlalchemy.orm import Session

from app.models.candidate_profile import CandidateProfile
from app.models.job import Job
from app.models.job_analysis import JobAnalysis
from app.services.job_eligibility import check_eligibility, check_preferences
from app.services.skill_normalizer import (
    normalize_skill,
    normalize_skills,
)

ROLE_STOP_WORDS = {
    "the", "and", "for", "with", "from", "this", "that",
    "you", "your", "our", "are", "will", "have", "has",
    "years", "year", "work", "team", "job", "role",
    "developer", "engineer", "experience", "skills",
    "required", "preferred", "using", "use", "used",
    "build", "built", "develop", "developed",
    "help", "based", "into", "across", "including",
    "strong", "good", "ability", "knowledge",
    "looking", "seeking", "candidate", "candidates",
    "responsibilities", "requirements", "plus",
    "etc", "new", "one", "two", "also",
}


TECHNICAL_CONCEPTS = {
    "python": {
        "python",
    },
    "llms": {
        "llm", "llms", "large language models",
        "gemini", "gpt",
    },
    "machine_learning": {
        "machine learning", "scikit-learn",
        "tensorflow", "pytorch", "random forest",
    },
    "testing": {
        "testing", "pytest", "unit tests",
        "integration tests", "test automation",
        "software testing",
    },
    "repository_work": {
        "repository", "repositories", "open source",
        "github", "codebase", "pull request",
        "code review", "version control",
    },
    "backend": {
        "fastapi", "django", "flask",
        "rest api", "rest apis", "backend",
    },
    "computer_vision": {
        "opencv", "yolov8", "object detection",
        "face recognition", "image processing",
    },
    "data": {
        "pandas", "numpy", "data preprocessing",
        "feature engineering", "data analysis",
    },
}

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

PROFESSIONAL_EXPERIENCE_TYPES = {
    "full_time",
    "internship",
    "freelance",
    "contract",
}


def calculate_professional_experience(
    candidate_experience: list[dict],
) -> dict:
    periods = {
        "full_time": [],
        "internship": [],
        "freelance": [],
        "contract": [],
    }

    today = date.today()

    for item in candidate_experience:
        if not isinstance(item, dict):
            continue

        experience_type = item.get("experience_type")

        if experience_type not in PROFESSIONAL_EXPERIENCE_TYPES:
            continue

        start = item.get("start_date")
        end = item.get("end_date") or today

        if not start:
            continue

        try:
            if isinstance(start, str):
                start = date.fromisoformat(start)

            if isinstance(end, str):
                end = date.fromisoformat(end)

            if end < start:
                continue

            periods[experience_type].append((start, end))

        except (ValueError, TypeError):
            continue

    def calculate_months(entries):
        if not entries:
            return 0

        entries.sort()
        merged = []

        for start, end in entries:
            if not merged or start > merged[-1][1]:
                merged.append([start, end])
            else:
                merged[-1][1] = max(merged[-1][1], end)

        total_days = sum(
            (end - start).days + 1
            for start, end in merged
        )

        return round(total_days / 30.4375, 1)

    all_periods = [
        period
        for entries in periods.values()
        for period in entries
    ]

    return {
        "full_time_months": calculate_months(periods["full_time"]),
        "internship_months": calculate_months(periods["internship"]),
        "freelance_months": calculate_months(periods["freelance"]),
        "contract_months": calculate_months(periods["contract"]),
        "total_professional_months": calculate_months(all_periods),
    }

def calculate_experience_score(
    candidate_experience: list[dict],
    minimum_experience_years: int | None,
) -> dict:
    experience = calculate_professional_experience(candidate_experience)

    if minimum_experience_years is None:
        return {
            **experience,
            "score": None,
            "experience_available": False,
        }

    required_months = minimum_experience_years * 12
    actual_months = experience["total_professional_months"]

    if required_months <= 0:
        score = 100.0
    else:
        score = min(
            actual_months / required_months * 100,
            100.0,
        )

    return {
        **experience,
        "score": round(score, 2),
        "experience_available": True,
        "required_experience_months": required_months,
    }

def calculate_role_score(
    candidate_experience: list[dict],
    job_title: str,
    job_description: str,
    required_skills: list[str],
    preferred_skills: list[str],
) -> dict:
    def has_evidence(skill: str, text: str) -> bool:
        """
        Conservative phrase matching.
        A skill is matched only when its normalized phrase
        or a known equivalent appears in the project description.
        """
        skill = normalize_skill(skill)
        text = text.lower()

        aliases = {
            "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
            "rest apis": ["rest api", "rest apis", "restful api", "restful apis"],
            "postgresql": ["postgresql", "postgres"],
            "javascript": ["javascript", "js"],
            "typescript": ["typescript", "ts"],
            "opencv": ["opencv", "cv2"],
            "yolov8": ["yolov8", "yolo v8", "yolo"],
            "llms": ["llm", "llms", "large language model", "large language models"],
            "ci/cd": ["ci/cd", "continuous integration", "continuous delivery"],
        }

        terms = aliases.get(skill, [skill])

        return any(
            re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text)
            for term in terms
        )

    projects = []

    for item in candidate_experience:
        if not isinstance(item, dict):
            continue

        # Only project-based experience is considered here.
        experience_type = item.get("experience_type")
        if experience_type not in {
            "personal_project",
            "academic_project",
            "open_source",
        }:
            continue

        description = item.get("description") or ""
        if not description.strip():
            continue

        matched_required = [
            skill for skill in required_skills
            if has_evidence(skill, description)
        ]

        matched_preferred = [
            skill for skill in preferred_skills
            if has_evidence(skill, description)
        ]

        missing_required = [
            skill for skill in required_skills
            if skill not in matched_required
        ]

        missing_preferred = [
            skill for skill in preferred_skills
            if skill not in matched_preferred
        ]

        total_weight = (len(required_skills) * 2) + len(preferred_skills)
        matched_weight = (len(matched_required) * 2) + len(matched_preferred)

        evidence_score = (
            round(matched_weight / total_weight * 100, 2)
            if total_weight else None
        )

        projects.append({
            "name": item.get("company") or item.get("job_title") or "Unnamed project",
            "experience_type": experience_type,
            "evidence_score": evidence_score,
            "matched_required_skills": matched_required,
            "missing_required_skills": missing_required,
            "matched_preferred_skills": matched_preferred,
            "missing_preferred_skills": missing_preferred,
        })

    # Aggregate evidence across projects without counting the same
    # requirement multiple times.
    all_matched_required = {
        skill
        for project in projects
        for skill in project["matched_required_skills"]
    }

    all_matched_preferred = {
        skill
        for project in projects
        for skill in project["matched_preferred_skills"]
    }

    total_weight = (len(required_skills) * 2) + len(preferred_skills)
    matched_weight = (
        len(all_matched_required) * 2
        + len(all_matched_preferred)
    )

    role_score = (
        round(matched_weight / total_weight * 100, 2)
        if total_weight else None
    )

    return {
        "score": role_score,
        "projects": projects,
        "matched_required_skills": sorted(all_matched_required),
        "matched_preferred_skills": sorted(all_matched_preferred),
        "missing_required_skills": [
            skill for skill in required_skills
            if skill not in all_matched_required
        ],
        "missing_preferred_skills": [
            skill for skill in preferred_skills
            if skill not in all_matched_preferred
        ],
    }

def calculate_location_score(candidate_location: str | None, job_location: str | None) -> float:
    if not job_location:
        return 0.0

    job = job_location.strip().lower()

    if "remote" in job:
        return 100.0

    if not candidate_location:
        return 0.0

    candidate = candidate_location.strip().lower()

    if candidate == job:
        return 100.0

    if candidate in job or job in candidate:
        return 75.0

    return 0.0

def evaluate_fit(
    profile: CandidateProfile,
    job: Job,
    analysis: JobAnalysis | None,
) -> dict:
    """Hard eligibility (experience, batch) and the candidate's preferences."""

    experience = calculate_professional_experience(profile.experience or [])

    eligibility = check_eligibility(
        graduation_year=profile.graduation_year,
        total_professional_months=experience["total_professional_months"],
        minimum_experience_years=(
            analysis.minimum_experience_years if analysis else None
        ),
        job_text=f"{job.title}\n{job.description or ''}",
    )

    preferences = check_preferences(
        preferred_employment_types=profile.preferred_employment_types or [],
        preferred_locations=profile.preferred_locations or [],
        desired_roles=profile.desired_roles or [],
        job_title=job.title,
        employment_type=(
            analysis.employment_type
            if analysis and analysis.employment_type
            else job.employment_type
        ),
        job_location=job.location,
        work_arrangement=analysis.work_arrangement if analysis else None,
    )

    return {**eligibility, **preferences}


def calculate_job_match(
    profile: CandidateProfile,
    job: Job,
    analysis: JobAnalysis | None,
) -> dict:
    fit = evaluate_fit(profile, job, analysis)

    if analysis is None:
        return {
            **fit,
            "score_confidence": 0.0,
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

    experience = calculate_experience_score(
        profile.experience or [],
        analysis.minimum_experience_years,
    )

    role_result = calculate_role_score(
        candidate_experience=profile.experience or [],
        job_title=analysis.job_title or job.title,
        job_description=job.description or "",
        required_skills=analysis.required_skills or [],
        preferred_skills=analysis.preferred_skills or [],
    )

    # the best of the candidate's own location and preferred locations
    location_score = max(
        calculate_location_score(place, job.location)
        for place in [profile.location, *(profile.preferred_locations or [])]
    )

    components = [
        (skills["score"], 50),
        (experience["score"], 25),
        (role_result["score"], 15),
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
    **fit,
    # share of the score weights that had data (1.0 = every signal known)
    "score_confidence": round(total_weight / 100, 2),
    "job_id": job.id,
    "title": job.title,
    "company": job.company,
    "location": job.location,
    "job_url": job.job_url,
    "match_score": round(overall_score, 2),
    "analysis_available": True,

    "score_breakdown": {
        "skills": skills["score"],
        "experience": experience["score"],
        "role": role_result["score"],
        "location": location_score,
    },

    "experience_details": experience,

    "matched_required_skills": skills["matched_required_skills"],
    "missing_required_skills": skills["missing_required_skills"],

    "matched_preferred_skills": skills["matched_preferred_skills"],
    "missing_preferred_skills": skills["missing_preferred_skills"],

    "relevant_projects": role_result["projects"],

    "matched_role_terms": role_result["matched_required_skills"],
    "missing_role_terms": role_result["missing_required_skills"],

    "project_evidence": {
        "matched_required_skills": role_result["matched_required_skills"],
        "missing_required_skills": role_result["missing_required_skills"],
        "matched_preferred_skills": role_result["matched_preferred_skills"],
        "missing_preferred_skills": role_result["missing_preferred_skills"],
    },
}

def get_matched_jobs(
    db: Session,
    user_id: int,
    *,
    eligible_only: bool = False,
    apply_preferences: bool = False,
    min_score: float | None = None,
) -> list[dict]:
    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == user_id)
        .first()
    )

    if not profile:
        return []

    jobs = db.query(Job).all()

    # one query for all analyses instead of one per job
    analyses = {}

    if jobs:
        for analysis in (
            db.query(JobAnalysis)
            .filter(JobAnalysis.job_id.in_([job.id for job in jobs]))
            .all()
        ):
            analyses.setdefault(analysis.job_id, analysis)

    results = [
        calculate_job_match(profile, job, analyses.get(job.id))
        for job in jobs
    ]

    if eligible_only:
        results = [item for item in results if item["eligible"]]

    if apply_preferences:
        results = [item for item in results if item["matches_preferences"]]

    if min_score is not None:
        results = [
            item
            for item in results
            if item["match_score"] is not None
            and item["match_score"] >= min_score
        ]

    # eligible jobs first, then the best score
    return sorted(
        results,
        key=lambda item: (not item["eligible"], -(item["match_score"] or 0)),
    )


def get_job_match(db: Session, user_id: int, job_id: int) -> dict | None:
    """Match result for one job, or None without a profile or job."""

    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == user_id)
        .first()
    )
    job = db.query(Job).filter(Job.id == job_id).first()

    if not profile or not job:
        return None

    analysis = (
        db.query(JobAnalysis)
        .filter(JobAnalysis.job_id == job_id)
        .first()
    )

    return calculate_job_match(profile, job, analysis)

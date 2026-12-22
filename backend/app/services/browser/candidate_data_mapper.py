from datetime import date
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.candidate_profile import CandidateProfile
from app.models.resume import Resume

def calculate_total_experience(experience: list) -> float:
    """Calculate professional experience in years."""

    total_days = 0

    eligible_types = {
        "full_time",
        "contract",
        "freelance",
    }

    today = date.today()

    for item in experience:
        if item.get("experience_type") not in eligible_types:
            continue

        start = item.get("start_date")
        end = item.get("end_date")

        if not start:
            continue

        try:
            start_date = date.fromisoformat(start)
            end_date = (
                date.fromisoformat(end)
                if end else today
            )

            if end_date > today:
                end_date = today

            if end_date > start_date:
                total_days += (end_date - start_date).days

        except (ValueError, TypeError):
            continue

    return round(total_days / 365.25, 1)


def get_candidate_data(
    db: Session,
    user_id: int,
    resume_id: int | None = None,
) -> dict:
    """Collect candidate information for job applications."""

    user = (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )

    if not user:
        raise ValueError("Candidate user not found.")

    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == user_id)
        .first()
    )

    resume_query = db.query(Resume).filter(
        Resume.user_id == user_id
    )

    if resume_id is not None:
        resume_query = resume_query.filter(
            Resume.id == resume_id
        )

    resume = (
        resume_query
        .order_by(Resume.uploaded_at.desc())
        .first()
    )

    return {
        "full_name": user.full_name,
        "email": user.email,

        "phone": profile.phone if profile else None,
        "location": profile.location if profile else None,
        "summary": profile.summary if profile else None,

        "linkedin_url": profile.linkedin_url if profile else None,
        "github_url": profile.github_url if profile else None,
        "portfolio_url": profile.portfolio_url if profile else None,
        "graduation_year": profile.graduation_year if profile else None,

        "skills": profile.skills if profile else [],
        "experience": profile.experience if profile else [],
        "education": profile.education if profile else [],
        "total_experience": calculate_total_experience(
            profile.experience if profile else []),

        "resume": {
            "id": resume.id,
            "filename": resume.original_filename,
            "storage_path": resume.storage_path,
            "content_type": resume.content_type,
        } if resume else None,
    }

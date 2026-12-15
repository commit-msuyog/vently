
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.candidate_profile import CandidateProfile
from app.models.resume import Resume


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
    print("DEBUG user_id:", user_id)
    print("DEBUG profile:", profile)
    print("DEBUG profile user_id:", profile.user_id if profile else None)
    print("DEBUG phone:", profile.phone if profile else None)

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

        "skills": profile.skills if profile else [],
        "experience": profile.experience if profile else [],
        "education": profile.education if profile else [],

        "resume": {
            "id": resume.id,
            "filename": resume.original_filename,
            "storage_path": resume.storage_path,
            "content_type": resume.content_type,
        } if resume else None,
    }

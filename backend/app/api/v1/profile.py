from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.user import User
from app.models.candidate_profile import CandidateProfile
from app.schemas.candidate_profile import (
    CandidateProfileCreate,
    CandidateProfileUpdate,
    CandidateProfileResponse,
)

router = APIRouter(prefix="/profile", tags=["Candidate Profile"])

# these columns cannot be null
LIST_FIELDS = {
    "skills",
    "experience",
    "education",
    "desired_roles",
    "preferred_locations",
    "preferred_employment_types",
}


@router.get("/me", response_model=CandidateProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(CandidateProfile).filter(
        CandidateProfile.user_id == current_user.id
    ).first()

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile not found",
        )

    return profile


@router.post("/", response_model=CandidateProfileResponse, status_code=201)
def create_profile(
    profile_data: CandidateProfileCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing_profile = db.query(CandidateProfile).filter(
        CandidateProfile.user_id == current_user.id
    ).first()

    if existing_profile:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Candidate profile already exists",
        )

    # mode="json" turns dates into text, the JSON columns need that
    values = profile_data.model_dump(mode="json")

    for field in LIST_FIELDS:
        if values.get(field) is None:
            values[field] = []

    new_profile = CandidateProfile(
        user_id=current_user.id,
        **values,
    )

    db.add(new_profile)
    db.commit()
    db.refresh(new_profile)

    return new_profile


@router.patch("/me", response_model=CandidateProfileResponse)
def update_profile(
    profile_data: CandidateProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(CandidateProfile).filter(
        CandidateProfile.user_id == current_user.id
    ).first()

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile not found",
        )

    updates = profile_data.model_dump(mode="json", exclude_unset=True)

    for field, value in updates.items():
        if field in LIST_FIELDS and value is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} cannot be null",
            )

        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)

    return profile
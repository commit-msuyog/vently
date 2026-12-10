import os
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session
from fastapi.responses import FileResponse
from app.services.resume_parser import extract_resume_text

from app.api.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.user import User
from app.models.resume import Resume
from app.schemas.resume import ResumeResponse

from app.models.candidate_profile import CandidateProfile
from app.schemas.candidate_profile import CandidateProfileResponse
from app.services.resume_analyzer import analyze_resume_text

router = APIRouter(prefix="/resumes", tags=["Resumes"])

UPLOAD_DIR = Path("uploads/resumes")
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


@router.post(
    "/upload",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed",
        )

    original_filename = Path(file.filename or "resume.pdf").name

    if not original_filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="File must have a PDF extension",
        )

    file_content = file.file.read(MAX_FILE_SIZE + 1)

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 5 MB",
        )

    if not file_content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid4().hex}.pdf"
    storage_path = UPLOAD_DIR / stored_filename

    try:
        storage_path.write_bytes(file_content)

        resume = Resume(
            user_id=current_user.id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=str(storage_path),
            file_size=len(file_content),
            content_type="application/pdf",
        )

        db.add(resume)
        db.commit()
        db.refresh(resume)

    except Exception:
        db.rollback()

        if storage_path.exists():
            storage_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Could not save resume",
        )

    return resume

@router.get("/", response_model=list[ResumeResponse])
def list_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resumes = (
        db.query(Resume)
        .filter(Resume.user_id == current_user.id)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )

    return resumes

@router.get("/{resume_id}/download")
def download_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .first()
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )

    file_path = Path(resume.storage_path)

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume file not found",
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=resume.original_filename,
    )

@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .first()
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )

    file_path = Path(resume.storage_path)

    if file_path.is_file():
        file_path.unlink()

    db.delete(resume)
    db.commit()

    return None

@router.post("/{resume_id}/parse")
def parse_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .first()
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )

    file_path = Path(resume.storage_path)

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume file not found",
        )

    try:
        extracted_text = extract_resume_text(str(file_path))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not extract text from this PDF",
        )

    if not extracted_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No readable text found in this PDF",
        )

    resume.extracted_text = extracted_text

    db.commit()
    db.refresh(resume)

    return {
        "resume_id": resume.id,
        "filename": resume.original_filename,
        "extracted_text": extracted_text,
    }


@router.post(
    "/{resume_id}/analyze",
    response_model=CandidateProfileResponse,
)
def analyze_uploaded_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.user_id == current_user.id,
        )
        .first()
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found",
        )

    file_path = Path(resume.storage_path)

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Resume file not found",
        )

    # Extract text if the resume has not been parsed yet.
    if not resume.extracted_text:
        try:
            resume.extracted_text = extract_resume_text(str(file_path))
        except Exception:
            raise HTTPException(
                status_code=422,
                detail="Could not extract text from this PDF",
            )

    if not resume.extracted_text:
        raise HTTPException(
            status_code=422,
            detail="No readable text found in this PDF",
        )

    # Analyze resume using Gemini.
    try:
        profile_data = analyze_resume_text(resume.extracted_text)
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Resume analysis failed. Please try again.",
        )

    # Find existing candidate profile.
    profile = (
        db.query(CandidateProfile)
        .filter(
            CandidateProfile.user_id == current_user.id
        )
        .first()
    )

    if profile is None:
        profile = CandidateProfile(
            user_id=current_user.id,
            **profile_data,
        )
        db.add(profile)
    else:
        # Update only fields that contain extracted information.
        for field, value in profile_data.items():
            if value:
                setattr(profile, field, value)

    try:
        db.commit()
        db.refresh(profile)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save candidate profile",
        )

    return profile
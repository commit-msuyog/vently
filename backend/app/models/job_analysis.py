
from sqlalchemy import (
    ForeignKey,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class JobAnalysis(Base):
    __tablename__ = "job_analyses"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    job_title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    required_skills: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )

    preferred_skills: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )

    minimum_experience_years: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    employment_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    work_arrangement: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

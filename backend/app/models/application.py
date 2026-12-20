from sqlalchemy import JSON
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    Float,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Application(Base):
    __tablename__ = "applications"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "job_id",
            name="uq_user_job_application",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        default="saved",
        nullable=False,
    )

    match_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    applied_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    generated_cover_letter: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    approved_cover_letter: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    review_status: Mapped[str] = mapped_column(
        String(50),
        default="not_started",
        nullable=False,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    preparation_data: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )
    
    application_url: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    # background task state, so the frontend can poll
    # preparation_status: not_started, running, prepared, failed
    preparation_status: Mapped[str] = mapped_column(
        String(50),
        default="not_started",
        server_default="not_started",
        nullable=False,
    )

    preparation_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # fill_status: not_started, running, filled, failed
    fill_status: Mapped[str] = mapped_column(
        String(50),
        default="not_started",
        server_default="not_started",
        nullable=False,
    )

    fill_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # loaded together with the application, so lists need no extra queries
    job: Mapped["Job"] = relationship("Job", lazy="joined")

"""Run model - audit trail for pipeline executions."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from finstat.pipeline.types import RunStatus

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .extraction import Extraction
    from .source import Source


class Run(Base, TimestampMixin):
    """
    Audit trail for a pipeline execution.

    Tracks what was processed, success/failure counts, and timing.
    source_id is NULL for runs that process all sources.
    """

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id"),
        nullable=True,
        index=True,
    )

    # Run metadata
    status: Mapped[RunStatus] = mapped_column(
        SQLEnum(RunStatus),
        default=RunStatus.PENDING,
        nullable=False,
        index=True,
    )
    triggered_by: Mapped[str] = mapped_column(String(100), nullable=False)

    # Config snapshot (frozen at run time for reproducibility)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    # Timing
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Metrics
    documents_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    documents_fetched: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    documents_parsed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    documents_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    documents_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    documents_errored: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Error details
    error_message: Mapped[str | None] = mapped_column(Text)

    # Relationships
    source: Mapped["Source | None"] = relationship(back_populates="runs")
    extractions: Mapped[list["Extraction"]] = relationship(back_populates="run")

    def __repr__(self) -> str:
        return f"<Run(id={self.id}, status='{self.status}')>"

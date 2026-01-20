"""Document model - represents a fetched document."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from finstat.pipeline.types import DocumentStatus

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .extraction import Extraction
    from .parse import Parse
    from .source import Source


class Document(Base, TimestampMixin):
    """
    A document fetched from a source.

    Stores metadata and file path to the raw document.
    The sha256 is the authoritative deduplication key.
    """

    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_source_url", "source_id", "canonical_url"),
        Index("ix_documents_doc_type_date", "doc_type", "filing_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), nullable=False, index=True)

    # Document identification
    canonical_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(1024))
    sha256: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer)
    mime_type: Mapped[str | None] = mapped_column(String(255))

    # Document metadata
    doc_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(1024))
    filing_date: Mapped[date | None] = mapped_column(Date)

    # Processing status
    status: Mapped[DocumentStatus] = mapped_column(
        SQLEnum(DocumentStatus),
        default=DocumentStatus.DISCOVERED,
        nullable=False,
        index=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text)

    # Timestamps
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    source: Mapped["Source"] = relationship(back_populates="documents")
    parses: Mapped[list["Parse"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )
    extractions: Mapped[list["Extraction"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Document(id={self.id}, doc_type='{self.doc_type}', status='{self.status}')>"

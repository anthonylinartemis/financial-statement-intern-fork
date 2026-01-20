"""Parse model - represents a parsed document."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .document import Document


class Parse(Base, TimestampMixin):
    """
    A parsed representation of a document.

    Stores metadata about the parsing and path to extracted text.
    Multiple parses can exist per document (different parser versions).
    """

    __tablename__ = "parses"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"),
        nullable=False,
        index=True,
    )

    # Parser info
    parser_name: Mapped[str] = mapped_column(String(100), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(50), nullable=False)

    # Output
    text_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    text_length: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer)

    # Future: structured extraction
    tables_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    sections_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    # Timestamps
    parsed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Relationships
    document: Mapped["Document"] = relationship(back_populates="parses")

    def __repr__(self) -> str:
        return f"<Parse(id={self.id}, parser='{self.parser_name}')>"

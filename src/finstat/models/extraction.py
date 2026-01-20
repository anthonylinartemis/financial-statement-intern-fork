"""Extraction model - represents LLM-extracted data."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .document import Document
    from .run import Run


class Extraction(Base, TimestampMixin):
    """
    LLM-extracted structured data from a document.

    Stores the extraction schema version, model used, and evidence snippets.
    Multiple extractions can exist per document (different schemas, re-runs).
    """

    __tablename__ = "extractions"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"),
        nullable=False,
        index=True,
    )
    run_id: Mapped[int] = mapped_column(
        ForeignKey("runs.id"),
        nullable=False,
        index=True,
    )

    # Schema info
    schema_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)

    # LLM info
    llm_model: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(50), nullable=False)

    # Extracted data
    extracted_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    raw_llm_response: Mapped[str | None] = mapped_column(Text)

    # Quality metrics
    confidence_score: Mapped[float | None] = mapped_column(Float)
    validation_errors: Mapped[list[str] | None] = mapped_column(JSON)

    # Usage tracking
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    extraction_time_ms: Mapped[int] = mapped_column(Integer, nullable=False)

    # Timestamps
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Relationships
    document: Mapped["Document"] = relationship(back_populates="extractions")
    run: Mapped["Run"] = relationship(back_populates="extractions")

    def __repr__(self) -> str:
        return f"<Extraction(id={self.id}, schema='{self.schema_name}')>"

"""Data access layer for database operations."""

from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from finstat.core.logging import get_logger
from finstat.models import Document, ExportJob, Extraction, Parse, Run, Source
from finstat.models.export import ExportStatus
from finstat.pipeline.types import DocumentCandidate, DocumentStatus, RunStatus

log = get_logger(__name__)


class Repository:
    """
    Data access layer for all database operations.

    Encapsulates all SQL queries and provides a clean interface
    for the rest of the application.
    """

    def __init__(self, session: Session):
        self.session = session

    # =========================================================================
    # Source Operations
    # =========================================================================

    def get_source_by_name(self, name: str) -> Source | None:
        """Get a source by its unique name."""
        return self.session.execute(select(Source).where(Source.name == name)).scalar_one_or_none()

    def get_active_sources(self) -> Sequence[Source]:
        """Get all active sources."""
        return (
            self.session.execute(select(Source).where(Source.is_active == True))  # noqa: E712
            .scalars()
            .all()
        )

    def upsert_source(
        self,
        name: str,
        connector_type: str,
        base_url: str,
        config_hash: str,
    ) -> Source:
        """Create or update a source."""
        source = self.get_source_by_name(name)
        if source:
            source.connector_type = connector_type
            source.base_url = base_url
            source.config_hash = config_hash
        else:
            source = Source(
                name=name,
                connector_type=connector_type,
                base_url=base_url,
                config_hash=config_hash,
            )
            self.session.add(source)
        self.session.flush()
        return source

    def update_source_last_run(self, source_id: int) -> None:
        """Update the last_run_at timestamp for a source."""
        source = self.session.get(Source, source_id)
        if source:
            source.last_run_at = datetime.utcnow()

    # =========================================================================
    # Document Operations
    # =========================================================================

    def get_document_by_url(self, source_id: int, url: str) -> Document | None:
        """Get a document by source and URL."""
        return self.session.execute(
            select(Document).where(
                Document.source_id == source_id,
                Document.canonical_url == url,
            )
        ).scalar_one_or_none()

    def get_document_by_sha256(self, sha256: str) -> Document | None:
        """Get a document by SHA256 hash."""
        return self.session.execute(
            select(Document).where(Document.sha256 == sha256)
        ).scalar_one_or_none()

    def create_document_from_candidate(
        self,
        source_id: int,
        candidate: DocumentCandidate,
    ) -> Document:
        """Create a document record from a discovery candidate."""
        doc = Document(
            source_id=source_id,
            canonical_url=candidate.url,
            doc_type=candidate.doc_type,
            title=candidate.title,
            filing_date=candidate.filing_date,
            status=DocumentStatus.DISCOVERED,
            discovered_at=candidate.discovered_at,
        )
        self.session.add(doc)
        self.session.flush()
        log.debug("Created document", document_id=doc.id, url=candidate.url)
        return doc

    def update_document_fetched(
        self,
        document_id: int,
        file_path: str,
        sha256: str,
        file_size_bytes: int,
        mime_type: str,
    ) -> None:
        """Update document after successful fetch."""
        doc = self.session.get(Document, document_id)
        if doc:
            doc.file_path = file_path
            doc.sha256 = sha256
            doc.file_size_bytes = file_size_bytes
            doc.mime_type = mime_type
            doc.status = DocumentStatus.FETCHED
            doc.fetched_at = datetime.utcnow()

    def update_document_parsed(self, document_id: int) -> None:
        """Update document status to parsed."""
        doc = self.session.get(Document, document_id)
        if doc:
            doc.status = DocumentStatus.PARSED

    def update_document_extracted(self, document_id: int) -> None:
        """Update document status to extracted."""
        doc = self.session.get(Document, document_id)
        if doc:
            doc.status = DocumentStatus.EXTRACTED

    def update_document_error(self, document_id: int, error_message: str) -> None:
        """Update document status to error."""
        doc = self.session.get(Document, document_id)
        if doc:
            doc.status = DocumentStatus.ERROR
            doc.error_message = error_message

    def get_documents_for_reprocessing(
        self,
        source_id: int | None = None,
        since: date | None = None,
        schema_name: str | None = None,
    ) -> Sequence[Document]:
        """Get documents that need reprocessing."""
        query = select(Document).where(
            Document.status.in_([DocumentStatus.FETCHED, DocumentStatus.PARSED])
        )
        if source_id:
            query = query.where(Document.source_id == source_id)
        if since:
            query = query.where(Document.filing_date >= since)
        return self.session.execute(query).scalars().all()

    def get_documents_by_status(
        self,
        status: DocumentStatus,
        source_id: int | None = None,
        limit: int | None = None,
    ) -> Sequence[Document]:
        """Get documents with a specific status."""
        query = select(Document).where(Document.status == status)
        if source_id:
            query = query.where(Document.source_id == source_id)
        if limit:
            query = query.limit(limit)
        return self.session.execute(query).scalars().all()

    # =========================================================================
    # Parse Operations
    # =========================================================================

    def create_parse(
        self,
        document_id: int,
        parser_name: str,
        parser_version: str,
        text_path: str,
        text_length: int,
        page_count: int | None,
    ) -> Parse:
        """Create a parse record."""
        parse = Parse(
            document_id=document_id,
            parser_name=parser_name,
            parser_version=parser_version,
            text_path=text_path,
            text_length=text_length,
            page_count=page_count,
            parsed_at=datetime.utcnow(),
        )
        self.session.add(parse)
        self.session.flush()
        return parse

    def get_latest_parse(self, document_id: int) -> Parse | None:
        """Get the most recent parse for a document."""
        return self.session.execute(
            select(Parse).where(Parse.document_id == document_id).order_by(Parse.parsed_at.desc())
        ).scalar_one_or_none()

    # =========================================================================
    # Extraction Operations
    # =========================================================================

    def create_extraction(
        self,
        document_id: int,
        run_id: int,
        schema_name: str,
        schema_version: str,
        llm_model: str,
        prompt_version: str,
        extracted_data: dict[str, Any],
        evidence: list[dict[str, Any]],
        input_tokens: int,
        output_tokens: int,
        extraction_time_ms: int,
        raw_llm_response: str | None = None,
        confidence_score: float | None = None,
        validation_errors: list[str] | None = None,
    ) -> Extraction:
        """Create an extraction record."""
        extraction = Extraction(
            document_id=document_id,
            run_id=run_id,
            schema_name=schema_name,
            schema_version=schema_version,
            llm_model=llm_model,
            prompt_version=prompt_version,
            extracted_data=extracted_data,
            evidence=evidence,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            extraction_time_ms=extraction_time_ms,
            raw_llm_response=raw_llm_response,
            confidence_score=confidence_score,
            validation_errors=validation_errors,
            extracted_at=datetime.utcnow(),
        )
        self.session.add(extraction)
        self.session.flush()
        return extraction

    def get_extractions_by_schema(
        self,
        schema_name: str,
        since: date | None = None,
        source_id: int | None = None,
    ) -> Sequence[Extraction]:
        """Get extractions for a specific schema."""
        query = select(Extraction).where(Extraction.schema_name == schema_name)
        if since:
            query = query.where(
                Extraction.extracted_at >= datetime.combine(since, datetime.min.time())
            )
        if source_id:
            query = query.join(Document).where(Document.source_id == source_id)
        return self.session.execute(query.order_by(Extraction.extracted_at.desc())).scalars().all()

    def get_extraction_with_document(
        self, extraction_id: int
    ) -> tuple[Extraction, Document] | None:
        """Get an extraction along with its document."""
        result = self.session.execute(
            select(Extraction, Document).join(Document).where(Extraction.id == extraction_id)
        ).first()
        if result is None:
            return None
        return (result[0], result[1])

    # =========================================================================
    # Run Operations
    # =========================================================================

    def create_run(
        self,
        triggered_by: str,
        config_snapshot: dict[str, Any],
        source_id: int | None = None,
    ) -> Run:
        """Create a new run record."""
        run = Run(
            source_id=source_id,
            triggered_by=triggered_by,
            config_snapshot=config_snapshot,
            status=RunStatus.PENDING,
        )
        self.session.add(run)
        self.session.flush()
        return run

    def start_run(self, run_id: int) -> None:
        """Mark a run as started."""
        run = self.session.get(Run, run_id)
        if run:
            run.status = RunStatus.RUNNING
            run.started_at = datetime.utcnow()

    def complete_run(
        self,
        run_id: int,
        status: RunStatus,
        documents_discovered: int = 0,
        documents_fetched: int = 0,
        documents_parsed: int = 0,
        documents_extracted: int = 0,
        documents_skipped: int = 0,
        documents_errored: int = 0,
        error_message: str | None = None,
    ) -> None:
        """Mark a run as completed."""
        run = self.session.get(Run, run_id)
        if run:
            run.status = status
            run.completed_at = datetime.utcnow()
            run.documents_discovered = documents_discovered
            run.documents_fetched = documents_fetched
            run.documents_parsed = documents_parsed
            run.documents_extracted = documents_extracted
            run.documents_skipped = documents_skipped
            run.documents_errored = documents_errored
            run.error_message = error_message

    def get_recent_runs(self, limit: int = 10) -> Sequence[Run]:
        """Get recent runs ordered by creation time."""
        return (
            self.session.execute(select(Run).order_by(Run.created_at.desc()).limit(limit))
            .scalars()
            .all()
        )

    # =========================================================================
    # Export Job Operations
    # =========================================================================

    def create_export_job(
        self,
        export_type: str,
        schema_name: str,
        filters: dict[str, Any],
    ) -> ExportJob:
        """Create a new export job."""
        job = ExportJob(
            export_type=export_type,
            schema_name=schema_name,
            filters=filters,
            status=ExportStatus.PENDING,
        )
        self.session.add(job)
        self.session.flush()
        return job

    def start_export_job(self, job_id: int) -> None:
        """Mark an export job as started."""
        job = self.session.get(ExportJob, job_id)
        if job:
            job.status = ExportStatus.RUNNING
            job.started_at = datetime.utcnow()

    def complete_export_job(
        self,
        job_id: int,
        output_path: str,
        row_count: int,
    ) -> None:
        """Mark an export job as completed."""
        job = self.session.get(ExportJob, job_id)
        if job:
            job.status = ExportStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            job.output_path = output_path
            job.row_count = row_count

    def fail_export_job(self, job_id: int, error_message: str) -> None:
        """Mark an export job as failed."""
        job = self.session.get(ExportJob, job_id)
        if job:
            job.status = ExportStatus.FAILED
            job.completed_at = datetime.utcnow()
            job.error_message = error_message

    # =========================================================================
    # Statistics
    # =========================================================================

    def get_document_counts_by_status(self, source_id: int | None = None) -> dict[str, int]:
        """Get count of documents per status."""
        query = select(Document.status, Document.id)
        if source_id:
            query = query.where(Document.source_id == source_id)

        results = self.session.execute(query).all()
        counts: dict[str, int] = {}
        for status, _ in results:
            counts[status.value] = counts.get(status.value, 0) + 1
        return counts

    def get_extraction_count(
        self,
        schema_name: str | None = None,
        since: date | None = None,
    ) -> int:
        """Get count of extractions."""
        query = select(Extraction)
        if schema_name:
            query = query.where(Extraction.schema_name == schema_name)
        if since:
            cutoff = datetime.combine(since, datetime.min.time())
            query = query.where(Extraction.extracted_at >= cutoff)
        return len(self.session.execute(query).scalars().all())

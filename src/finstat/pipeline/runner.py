"""Pipeline runner - orchestrates the document processing pipeline."""

from datetime import date, timedelta
from typing import Any

from finstat.core.config import ConfigLoader
from finstat.core.logging import get_logger
from finstat.db import Repository, get_session
from finstat.pipeline.types import DocumentCandidate, RunMetrics, RunStatus

log = get_logger(__name__)


class PipelineRunner:
    """
    Orchestrates the document processing pipeline.

    Coordinates connectors, storage, parsers, and extractors
    to process documents from configured sources.
    """

    def __init__(self, config: ConfigLoader):
        self.config = config

    def run(
        self,
        source_names: list[str] | None = None,
        dry_run: bool = False,
        lookback_days: int | None = None,
    ) -> RunMetrics:
        """
        Run the pipeline for specified sources.

        Args:
            source_names: List of source names to process. If None, process all.
            dry_run: If True, discover documents but don't download.
            lookback_days: Override the lookback period in days.

        Returns:
            RunMetrics with processing statistics.
        """
        metrics = RunMetrics()

        if source_names is None:
            source_names = self.config.list_sources()

        for source_name in source_names:
            log.info("Processing source", source=source_name)
            try:
                source_metrics = self._process_source(
                    source_name=source_name,
                    dry_run=dry_run,
                    lookback_days=lookback_days,
                )
                metrics.documents_discovered += source_metrics.documents_discovered
                metrics.documents_fetched += source_metrics.documents_fetched
                metrics.documents_parsed += source_metrics.documents_parsed
                metrics.documents_extracted += source_metrics.documents_extracted
                metrics.documents_skipped += source_metrics.documents_skipped
                metrics.documents_errored += source_metrics.documents_errored
            except Exception as e:
                log.error("Source processing failed", source=source_name, error=str(e))
                metrics.documents_errored += 1

        return metrics

    def _process_source(
        self,
        source_name: str,
        dry_run: bool = False,
        lookback_days: int | None = None,
    ) -> RunMetrics:
        """Process a single source."""
        from finstat.connectors import get_connector
        from finstat.storage import get_storage

        metrics = RunMetrics()
        source_config = self.config.load_source(source_name)

        # Use configured lookback or override
        effective_lookback = lookback_days or source_config.filters.lookback_days
        cutoff_date = date.today() - timedelta(days=effective_lookback)

        with get_session() as session:
            repo = Repository(session)

            # Ensure source exists in DB
            source = repo.upsert_source(
                name=source_config.name,
                connector_type=source_config.connector,
                base_url=source_config.base_url,
                config_hash=source_config.get_config_hash(),
            )

            # Create run record
            run = repo.create_run(
                triggered_by="cli",
                config_snapshot=source_config.model_dump(),
                source_id=source.id,
            )
            repo.start_run(run.id)

            try:
                # Initialize components
                connector = get_connector(source_config)
                storage = get_storage(self.config.settings.data_dir)

                # Discover documents
                log.info("Discovering documents", source=source_name)
                candidates = connector.discover()
                metrics.documents_discovered = len(candidates)

                # Filter by date and type
                candidates = self._filter_candidates(
                    candidates,
                    source_config.filters.include_doc_types,
                    source_config.filters.exclude_doc_types,
                    cutoff_date,
                )

                if dry_run:
                    log.info(
                        "Dry run - skipping fetch",
                        discovered=metrics.documents_discovered,
                    )
                    for candidate in candidates:
                        log.info(
                            "Would fetch",
                            url=candidate.url,
                            title=candidate.title,
                            doc_type=candidate.doc_type,
                        )
                    repo.complete_run(
                        run.id,
                        status=RunStatus.COMPLETED,
                        documents_discovered=metrics.documents_discovered,
                    )
                    return metrics

                # Process each candidate
                for candidate in candidates:
                    try:
                        self._process_document(
                            candidate=candidate,
                            source=source,
                            source_config=source_config,
                            repo=repo,
                            run_id=run.id,
                            connector=connector,
                            storage=storage,
                            metrics=metrics,
                        )
                    except Exception as e:
                        log.error(
                            "Document processing failed",
                            url=candidate.url,
                            error=str(e),
                        )
                        metrics.documents_errored += 1

                # Update run record
                status = (
                    RunStatus.COMPLETED if metrics.documents_errored == 0 else RunStatus.PARTIAL
                )
                repo.complete_run(
                    run.id,
                    status=status,
                    documents_discovered=metrics.documents_discovered,
                    documents_fetched=metrics.documents_fetched,
                    documents_parsed=metrics.documents_parsed,
                    documents_extracted=metrics.documents_extracted,
                    documents_skipped=metrics.documents_skipped,
                    documents_errored=metrics.documents_errored,
                )
                repo.update_source_last_run(source.id)

            except Exception as e:
                log.error("Pipeline failed", source=source_name, error=str(e))
                repo.complete_run(
                    run.id,
                    status=RunStatus.FAILED,
                    error_message=str(e),
                    documents_discovered=metrics.documents_discovered,
                    documents_errored=metrics.documents_errored,
                )
                raise

        return metrics

    def _filter_candidates(
        self,
        candidates: list[DocumentCandidate],
        include_types: list[str],
        exclude_types: list[str],
        cutoff_date: date,
    ) -> list[DocumentCandidate]:
        """Filter candidates by document type and date."""
        filtered = []

        for candidate in candidates:
            # Filter by type
            if include_types and candidate.doc_type not in include_types:
                continue
            if exclude_types and candidate.doc_type in exclude_types:
                continue

            # Filter by date
            if candidate.filing_date and candidate.filing_date < cutoff_date:
                continue

            filtered.append(candidate)

        return filtered

    def _process_document(
        self,
        candidate: DocumentCandidate,
        source: Any,
        source_config: Any,
        repo: Repository,
        run_id: int,
        connector: Any,
        storage: Any,
        metrics: RunMetrics,
    ) -> None:
        """Process a single document through the pipeline."""
        from finstat.extractors import LLMExtractor
        from finstat.parsers import get_parser_for_mime_type

        # Check for existing document by URL
        existing = repo.get_document_by_url(source.id, candidate.url)
        if existing and existing.sha256:
            log.debug("Document already exists", url=candidate.url)
            metrics.documents_skipped += 1
            return

        # Create document record
        doc = existing or repo.create_document_from_candidate(source.id, candidate)

        # Fetch document
        log.info("Fetching document", url=candidate.url)
        raw_doc = connector.fetch(candidate)

        # Check for duplicate by content hash
        existing_by_hash = repo.get_document_by_sha256(raw_doc.sha256)
        if existing_by_hash and existing_by_hash.id != doc.id:
            log.info("Duplicate content detected", sha256=raw_doc.sha256)
            metrics.documents_skipped += 1
            return

        # Store document
        file_path = storage.store(raw_doc, source_config.name)
        repo.update_document_fetched(
            doc.id,
            file_path=str(file_path),
            sha256=raw_doc.sha256,
            file_size_bytes=raw_doc.size_bytes,
            mime_type=raw_doc.content_type,
        )
        metrics.documents_fetched += 1

        # Parse document
        log.info("Parsing document", doc_id=doc.id)
        parser = get_parser_for_mime_type(raw_doc.content_type)
        parsed = parser.parse(doc.id, file_path)

        # Store parsed text
        text_path = storage.store_text(parsed.text, source_config.name, doc.id)
        repo.create_parse(
            document_id=doc.id,
            parser_name=parsed.parser_name,
            parser_version=parsed.parser_version,
            text_path=str(text_path),
            text_length=len(parsed.text),
            page_count=parsed.page_count,
        )
        repo.update_document_parsed(doc.id)
        metrics.documents_parsed += 1

        # Extract data using LLM
        for extraction_cfg in source_config.extraction:
            if not extraction_cfg.enabled:
                continue

            log.info(
                "Extracting data",
                doc_id=doc.id,
                schema=extraction_cfg.schema_name,
            )
            schema_config = self.config.load_schema(extraction_cfg.schema_name)
            extractor = LLMExtractor(schema_config, self.config.settings)

            result = extractor.extract(doc.id, parsed.text)

            repo.create_extraction(
                document_id=doc.id,
                run_id=run_id,
                schema_name=result.schema_name,
                schema_version=result.schema_version,
                llm_model=result.llm_model,
                prompt_version=result.prompt_version,
                extracted_data=result.data,
                evidence=[
                    {"field_name": e.field_name, "snippet": e.snippet, "page_number": e.page_number}
                    for e in result.evidence
                ],
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                extraction_time_ms=result.extraction_time_ms,
                confidence_score=result.confidence_score,
                validation_errors=result.validation_errors if result.validation_errors else None,
            )
            repo.update_document_extracted(doc.id)
            metrics.documents_extracted += 1

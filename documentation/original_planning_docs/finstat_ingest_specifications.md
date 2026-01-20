# finstat_ingest Specifications

This document defines the build specifications for a **config-driven document ingestion + parsing + extraction** system, implemented as a **Python package** with strong separation of concerns, ORM persistence, and LLM-powered classification/extraction.

---

## 1) Problem Statement

Every Monday, analysts must visit multiple sources and manually extract financial statements. The initial target is **Form 8-K** documents from Strategy's Financial Documents page:

- https://www.strategy.com/financial-documents

The system must be **scalable to additional websites** and **generalizable** via **YAML configuration**, so that adding a new source typically requires configuration plus (occasionally) a new connector plugin.

---

## 2) High-Level Outcomes

The system must:

1. **Discover** new documents from configured sources (web pages/APIs).
2. **Normalize** each discovered item into a standard metadata shape.
3. **Fetch & persist** raw documents (PDF/HTML/XLSX/etc.) to durable storage.
4. **Parse** raw documents into machine-usable representations (text + optional tables/sections).
5. **Classify & extract** structured data using rules and/or an LLM.
6. **Store** everything in a database (idempotent, deduped, auditable).
7. **Run on schedule** (every Monday) via CLI, with support for backfills.

---

## 3) Core Design Principles

### 3.1 Separation of Concerns

- **Connectors**: discovery + fetch only. No PDF parsing. No LLM.
- **Storage**: raw bytes and derived artifacts stored independently (local/S3).
- **Parsing**: generic parsers by file type (PDF/HTML/XLSX).
- **Classification/Extraction**: LLM and schema validation; versioned.
- **Persistence**: ORM-backed repository layer.
- **Pipeline**: orchestrates steps; handles idempotency and run logging.

### 3.2 Config-First Architecture

- Sources, discovery rules, filters, storage naming, parsing preferences, and extraction schemas are configured in **YAML**.
- Adding a new source should usually be a YAML change, not a code change (unless a new connector is needed).

### 3.3 Idempotent, Dedupe-Driven

- Dedupe with:
  - sha256 of raw bytes (authoritative)
  - canonical URL (helpful)
  - source_id + doc_type + filing_date (secondary)
- Re-runs should be safe: previously ingested documents are skipped unless reprocessing is explicitly requested.

### 3.4 Auditable LLM Extraction

- LLM output MUST validate against a typed schema (Pydantic).
- Extraction must capture:
  - model id
  - prompt version
  - schema version
  - evidence snippets (text excerpts supporting key fields)

---

## 4) End-to-End Pipeline

### 4.1 Standard Types

**DocumentCandidate**
- Represents a discovered document before download.
- Fields:
  - `source_name`
  - `discovered_at`
  - `title`
  - `doc_type` (e.g., `SEC_8K`)
  - `filing_date`
  - `url` (target doc URL)
  - `metadata` (connector-specific extra context)

**RawDocument**
- Result of fetching bytes from the candidate URL.
- Fields:
  - `candidate`
  - `final_url`
  - `content_type`
  - `content_bytes`
  - `sha256`
  - `fetched_at`

**ParsedDocument**
- Parser output.
- Fields:
  - `raw_document_ref`
  - `text` (string)
  - `tables` (optional JSON)
  - `sections` (optional JSON)
  - `parser_name`
  - `parser_version`
  - `parsed_at`

**ExtractionResult**
- LLM (or rules) output.
- Fields:
  - `schema_name`
  - `schema_version`
  - `data` (validated dict)
  - `evidence` (list of snippets/spans)
  - `engine` (llm/rules)
  - `model`
  - `prompt_version`
  - `confidence` (optional)
  - `extracted_at`

### 4.2 Pipeline Steps

1. **Load config** (YAML → Pydantic config models)
2. **Discover** candidates via connector
3. **Filter** candidates (doc types, lookback window, etc.)
4. **Fetch** each candidate (HTTP)
5. **Store raw** bytes (local or S3), compute sha256
6. **Dedupe**:
   - If sha exists → skip downstream steps
   - If exists but parsing/extraction versions differ → reprocess accordingly
7. **Parse** based on file type (PDF first)
8. **Classify/extract**:
   - Run configured extraction schema(s)
   - Validate output via Pydantic
   - Persist extraction + evidence + versions
9. **Record run metrics** (discovered, downloaded, parsed, extracted, skipped, errors)

---

## 5) YAML Configuration Specification

### 5.1 Top-Level Shape

- `sources`: list of source definitions

Each source definition includes:

- `name`: unique source id
- `connector`: connector plugin name
- `start_url`: initial URL or API endpoint
- `discovery`: connector-specific discovery options
- `filters`: selection rules
- `storage`: namespace and naming rules
- `parsing`: parse strategy preferences
- `extraction`: list of extraction schema runs

### 5.2 Example: Strategy Financial Documents (MVP)

```yaml
sources:
  - name: strategy_financial_documents
    connector: html_table
    start_url: "https://www.strategy.com/financial-documents"

    discovery:
      # Connector-specific rules:
      # - Find rows of filings and locate "PDF" link
      # - Pull title text ("Form 8-K"), filing date, and PDF URL
      row_strategy: "adjacent_text"
      pdf_link_text: "PDF"
      date_format: "%b %d, %Y"
      newest_first: true
      max_pages: 5

      title_patterns:
        - match: "^Form 8-K$"
          doc_type: "SEC_8K"

    filters:
      include_doc_types: ["SEC_8K"]
      lookback_days: 14

    storage:
      namespace: "strategy"
      file_naming: "{doc_type}/{filing_date}/{source_name}_{sha256}.pdf"

    parsing:
      pdf:
        engine: "pymupdf"
        extract_tables: false

    extraction:
      - schema: "sec_8k_core"
        engine: "llm"
        model: "gpt-5"
        prompt_version: "v1"
        schema_version: "v1"
        max_input_chars: 180000
```

---

## 6) Package Structure (Python)

Use a **src-layout** package with explicit modules and interfaces.

```text
finstat_ingest/
  pyproject.toml
  README.md

  src/finstat/
    __init__.py

    config/
      loader.py
      models.py

    connectors/
      base.py
      html_table.py
      # future: sec_edgar.py, rss.py, s3.py

    storage/
      base.py
      local.py
      s3.py

    parsing/
      base.py
      pdf_pymupdf.py
      html.py

    llm/
      client.py
      prompts/
        sec_8k_core_system.txt
        sec_8k_core_user.txt
      schemas/
        sec_8k_core.py
      extractors.py

    db/
      engine.py
      models.py
      repo.py
      migrations/          # Alembic

    pipeline/
      runner.py
      types.py

    cli/
      main.py

    observability/
      logging.py
      metrics.py

  tests/
    fixtures/
      strategy_financial_documents.html
    test_config.py
    test_strategy_connector.py
    test_dedupe.py
```

---

## 7) Connector Specifications

### 7.1 BaseConnector Interface

Requirements:

- Must implement:
  - `discover(config) -> list[DocumentCandidate]`
  - `fetch(candidate) -> RawDocument`
- Must be thin: discovery and fetch only.
- Should:
  - use requests session with retries and timeouts
  - normalize discovered items into `DocumentCandidate`
  - return best-effort metadata but never parse PDFs

### 7.2 html_table Connector (MVP)

Purpose:
- Investor relations pages listing filings in HTML, with PDF links.

Discovery behavior:
- Load start_url
- Identify filing rows
- Extract:
  - title (e.g., "Form 8-K")
  - filing_date (parsed with configured date_format)
  - pdf_url (anchor matching pdf_link_text)
- Support pagination (max_pages)

---

## 8) Storage Specifications

### 8.1 StorageService

Responsibilities:
- Store raw files and derived artifacts.
- Compute and expose sha256.
- Provide stable paths/URIs for DB references.

Implementations:
- `LocalStorage` (dev)
- `S3Storage` (prod)

Artifacts:
- raw document bytes
- extracted text files
- tables JSON (optional)
- chunk payloads (optional)

---

## 9) Parsing Specifications

### 9.1 PDF Parsing (MVP)

- Engine: `pymupdf` (fitz)
- Output:
  - concatenated text in reading order as best effort
  - store text artifact with parser name/version
- Table extraction optional for later; keep interface stable.

---

## 10) ORM + Database Schema (SQLAlchemy)

### 10.1 Core Tables

**sources**
- id, name, connector, start_url, config_hash, created_at

**runs**
- id, started_at, finished_at, status
- discovered_count, downloaded_count, parsed_count, extracted_count, skipped_count, error_count
- logs pointer (optional)

**documents**
- id, source_id, doc_type, title, filing_date
- canonical_url, discovered_at
- sha256 (nullable until fetched)
- status (discovered/fetched/parsed/extracted/error)
- unique constraints:
  - (source_id, canonical_url)
  - (sha256) when available

**document_files**
- id, document_id, storage_uri, content_type, byte_size, sha256, created_at

**document_parses**
- id, document_id, parser_name, parser_version, text_uri, tables_uri, created_at

**extractions**
- id, document_id
- schema_name, schema_version
- engine, model, prompt_version
- extracted_json (JSONB)
- evidence_json (JSONB)
- created_at

### 10.2 Repository Layer

A `repo.py` that owns:
- upsert source
- insert run
- upsert document by canonical_url and/or sha256
- persist file + parse + extraction
- query for already-seen sha256s to skip work

---

## 11) LLM Extraction Specifications

### 11.1 Typed Schema (Pydantic)

Schema: `Sec8KCore` (MVP)

Fields (minimum set):
- `company_name: str | None`
- `report_date: date | None`
- `items: list[str]` (e.g., ["Item 8.01", "Item 7.01"])
- `atm_update: dict | None`
- `btc_update: dict | None`
- `evidence: list[dict]` where each item includes:
  - `field`: string
  - `snippet`: string
  - `location_hint`: optional (page/section)

Design notes:
- Allow partial extraction (nullable fields).
- Capture evidence for major fields.
- Store prompt_version and schema_version with results.

### 11.2 Extraction Orchestration

- Input: parsed text (possibly truncated by max_input_chars)
- Output: JSON that validates against schema
- Failure modes:
  - validation errors → store error record and mark extraction status
  - model errors/timeouts → retry policy; then fail gracefully

---

## 12) CLI Specifications

Provide command line interface entrypoints:

### 12.1 Commands

**Run**
```bash
finstat run --config configs/strategy.yaml
```

- Runs discovery → ingestion for all configured sources
- Writes a run record with counts and status

**Backfill**
```bash
finstat backfill --config configs/strategy.yaml --start 2025-01-01 --end 2025-12-31
```

- Overrides lookback filters with explicit date range when possible
- Connector may need specialized discovery logic for historical navigation

**Reprocess**
```bash
finstat reprocess --config configs/strategy.yaml --schema sec_8k_core --since 2026-01-01
```

- Re-runs extraction for documents matching criteria (without re-downloading unless requested)

---

## 13) Observability and Error Handling

Requirements:
- Structured logs with source_name, document_id, sha256, step name
- Retry logic for HTTP fetch and LLM calls
- Record errors at document-level and run-level
- Never fail the entire run because one document failed; isolate failures

---

## 14) Testing Specifications

Minimum unit tests:

1. **Config loading & validation**
   - YAML loads into Pydantic models
   - invalid configs fail with clear errors

2. **Strategy connector discovery**
   - Use saved HTML fixture
   - Ensure discovery returns candidates with correct title/date/url

3. **Dedupe logic**
   - Insert a document with sha256
   - Verify pipeline skips fetch/parse/extract on rerun

Optional:
- Parser test with a sample PDF fixture
- Extraction tests with mocked LLM client

---

## 15) Engineering Prompt for Claude Code

Use the following prompt as the implementation spec for your engineering team:

```text
You are building a Python package named `finstat_ingest` that ingests financial documents from configurable sources, stores raw files + metadata, parses documents, and runs LLM-powered classification/extraction into typed schemas.

Core requirements
- Use YAML configuration to define sources, discovery rules, filters, storage rules, parsing preferences, and extraction schemas.
- Clear separation of concerns: connectors (discovery/fetch), storage, parsing, LLM extraction, DB persistence, pipeline runner, CLI.
- Use SQLAlchemy ORM models for persistence (Postgres by default, SQLite allowed for local dev).
- Idempotent runs with dedupe using sha256 of raw bytes + canonical URL.
- First implemented source: Strategy SEC Filings page https://www.strategy.com/financial-documents
  - Discover “Form 8-K” rows and capture: title, filing_date, doc_type, pdf_url.
  - Download PDF and store it via StorageService.
  - Parse PDF into extracted text (minimum viable parse) using pymupdf.
  - Run LLM extraction into a Pydantic schema `Sec8KCore` with fields:
    - company_name, report_date, items (list of strings),
    - atm_update (optional structured fields),
    - btc_update (optional structured fields),
    - evidence (snippets for key extracted claims)
- Provide a CLI:
  - `finstat run --config configs/strategy.yaml`
  - `finstat backfill --config ... --start YYYY-MM-DD --end YYYY-MM-DD`
- Provide unit tests for:
  - config loading + validation
  - Strategy connector discovery parsing (use saved HTML fixture)
  - dedupe logic

Implementation details
- Use `requests` + `selectolax` or `beautifulsoup4` for HTML parsing. Avoid headless browsers unless required.
- Use `pymupdf` for PDF text extraction (store text artifact).
- Structure code under `src/finstat/...` as a real package and include pyproject.toml.
- Add robust logging and a `Run` table that records counts (discovered, downloaded, parsed, extracted, skipped, errors).
- Make it easy to add new connectors by subclassing `BaseConnector`.

Deliverables
- Full repository scaffold with the package structure above
- Example YAML config for Strategy
- SQLAlchemy ORM models + Alembic migration setup
- CLI entrypoints
- Tests and fixtures

Focus on production-grade patterns: clean interfaces, typed models, good error handling, and minimal coupling between modules.
```

---

## 16) Scope Control (Recommended)

To avoid building a fragile “universal scraper” upfront:

Implement 2–3 connector archetypes first:
- `html_table` (Strategy-style investor relations listings)
- `sec_edgar` (API-based SEC feed ingestion)
- `rss` or `sitemap` connector (common for press releases)

Everything else can evolve from these.

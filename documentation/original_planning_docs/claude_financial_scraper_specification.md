# Financial Scraper - Technical Specification

## Project Overview

A config-driven Python package for extracting, categorizing, and parsing financial statements from various web sources. Designed for extensibility, reproducibility, and LLM-powered extraction.

### Goals

- **Generalizable**: YAML-driven configuration for any source website
- **Modular**: Clear separation of concerns across services
- **Auditable**: Full tracking of extraction runs and raw document storage
- **Scalable**: Async-first design, rate limiting, retry logic

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      YAML Configuration                         │
│  (sources, extraction rules, schedules, LLM prompts)           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Orchestration Layer                         │
│              (CLI + Job Runner)                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│    Scraper    │    │   Document    │    │    Parser     │
│    Service    │───▶│    Service    │───▶│    Service    │
│  (fetching)   │    │  (storage)    │    │ (LLM extract) │
└───────────────┘    └───────────────┘    └───────────────┘
                              │                     │
                              ▼                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Storage Layer (ORM)                         │
│     Sources | Documents | Statements | Extractions | Runs      │
└─────────────────────────────────────────────────────────────────┘
```

---

## Package Structure

```
financial_scraper/
├── config/
│   ├── sources/
│   │   └── strategy.yaml
│   ├── schemas/
│   │   ├── 8k.yaml
│   │   ├── 10k.yaml
│   │   └── 10q.yaml
│   └── settings.yaml
├── src/
│   └── financial_scraper/
│       ├── __init__.py
│       ├── models/
│       │   ├── __init__.py
│       │   ├── base.py
│       │   ├── source.py
│       │   ├── document.py
│       │   ├── statement.py
│       │   ├── extraction.py
│       │   └── run.py
│       ├── services/
│       │   ├── __init__.py
│       │   ├── config.py
│       │   ├── scraper.py
│       │   ├── document.py
│       │   ├── parser.py
│       │   └── llm.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── config.py
│       │   ├── database.py
│       │   ├── dependencies.py
│       │   └── exceptions.py
│       └── cli.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_models/
│   ├── test_services/
│   └── test_integration/
├── pyproject.toml
├── README.md
└── .env.example
```

---

## ORM Models

### Base Model

```python
# src/financial_scraper/models/base.py
from datetime import datetime
from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


class TimestampMixin:
    """Mixin for created_at and updated_at timestamps."""
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
```

### Source Model

```python
# src/financial_scraper/models/source.py
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, Boolean, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class Source(Base, TimestampMixin):
    """
    Represents a configured source website for financial documents.
    
    Each source corresponds to a YAML config file in config/sources/.
    """
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    base_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    config_path: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_scraped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    notes: Mapped[Optional[str]] = mapped_column(Text)

    # Relationships
    documents: Mapped[list["Document"]] = relationship(back_populates="source")
    extraction_runs: Mapped[list["ExtractionRun"]] = relationship(back_populates="source")
```

### Document Model

```python
# src/financial_scraper/models/document.py
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, Integer, ForeignKey, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class Document(Base, TimestampMixin):
    """
    Represents a raw document fetched from a source.
    
    Stores metadata and file path to the raw document.
    Raw documents are stored before any processing for reproducibility.
    """
    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_source_url", "source_id", "source_url"),
        Index("ix_documents_document_date", "document_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), nullable=False)
    
    # Document identification
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    
    # Metadata from source
    title: Mapped[Optional[str]] = mapped_column(String(1024))
    document_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Processing status
    is_processed: Mapped[bool] = mapped_column(default=False)
    processing_error: Mapped[Optional[str]] = mapped_column(Text)

    # Relationships
    source: Mapped["Source"] = relationship(back_populates="documents")
    statements: Mapped[list["FinancialStatement"]] = relationship(back_populates="document")
```

### Financial Statement Model

```python
# src/financial_scraper/models/statement.py
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, ForeignKey, Enum, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from .base import Base, TimestampMixin


class StatementType(enum.Enum):
    """Enumeration of supported financial statement types."""
    FORM_8K = "8-K"
    FORM_10K = "10-K"
    FORM_10Q = "10-Q"
    FORM_S1 = "S-1"
    ANNUAL_REPORT = "annual_report"
    QUARTERLY_REPORT = "quarterly_report"
    PRESS_RELEASE = "press_release"
    OTHER = "other"


class FinancialStatement(Base, TimestampMixin):
    """
    Represents a categorized financial statement derived from a document.
    
    A single document may contain multiple statements.
    """
    __tablename__ = "financial_statements"
    __table_args__ = (
        Index("ix_statements_type_date", "statement_type", "filing_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), nullable=False)
    
    # Statement classification
    statement_type: Mapped[StatementType] = mapped_column(Enum(StatementType), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    
    # Filing metadata
    filing_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    period_end_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    company_name: Mapped[Optional[str]] = mapped_column(String(512))
    ticker_symbol: Mapped[Optional[str]] = mapped_column(String(20))
    cik_number: Mapped[Optional[str]] = mapped_column(String(20))

    # Relationships
    document: Mapped["Document"] = relationship(back_populates="statements")
    extractions: Mapped[list["Extraction"]] = relationship(back_populates="statement")
```

### Extraction Model

```python
# src/financial_scraper/models/extraction.py
from typing import Optional, Any
from sqlalchemy import String, ForeignKey, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class Extraction(Base, TimestampMixin):
    """
    Represents extracted data from a financial statement.
    
    Stores the LLM-extracted structured data as JSONB.
    Multiple extractions can exist per statement (re-runs, different schemas).
    """
    __tablename__ = "extractions"

    id: Mapped[int] = mapped_column(primary_key=True)
    statement_id: Mapped[int] = mapped_column(ForeignKey("financial_statements.id"), nullable=False)
    run_id: Mapped[int] = mapped_column(ForeignKey("extraction_runs.id"), nullable=False)
    
    # Extraction metadata
    schema_name: Mapped[str] = mapped_column(String(255), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    llm_model: Mapped[str] = mapped_column(String(255), nullable=False)
    
    # Extracted data
    extracted_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    raw_llm_response: Mapped[Optional[str]] = mapped_column(Text)
    
    # Quality metrics
    confidence_score: Mapped[Optional[float]] = mapped_column()
    validation_errors: Mapped[Optional[list[str]]] = mapped_column(JSON)

    # Relationships
    statement: Mapped["FinancialStatement"] = relationship(back_populates="extractions")
    run: Mapped["ExtractionRun"] = relationship(back_populates="extractions")
```

### Extraction Run Model

```python
# src/financial_scraper/models/run.py
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, ForeignKey, Integer, Enum, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from .base import Base, TimestampMixin


class RunStatus(enum.Enum):
    """Status of an extraction run."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class ExtractionRun(Base, TimestampMixin):
    """
    Audit trail for extraction runs.
    
    Tracks each execution of the extraction pipeline for a source.
    """
    __tablename__ = "extraction_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), nullable=False)
    
    # Run metadata
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.PENDING)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Run configuration
    config_snapshot: Mapped[dict] = mapped_column(JSON)  # Frozen config at run time
    triggered_by: Mapped[str] = mapped_column(String(255))  # "cli", "scheduler", "manual"
    
    # Results
    documents_found: Mapped[int] = mapped_column(Integer, default=0)
    documents_processed: Mapped[int] = mapped_column(Integer, default=0)
    documents_failed: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text)

    # Relationships
    source: Mapped["Source"] = relationship(back_populates="extraction_runs")
    extractions: Mapped[list["Extraction"]] = relationship(back_populates="run")
```

---

## Services

### ConfigService

```python
# src/financial_scraper/services/config.py
"""
Configuration loading and validation service.

Responsibilities:
- Load YAML config files from disk
- Validate configs against Pydantic schemas
- Provide typed access to configuration
- Support config hot-reloading (optional)
"""

from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field, HttpUrl


class RateLimitConfig(BaseModel):
    requests_per_second: float = 2.0
    retry_attempts: int = 3
    retry_delay_seconds: float = 1.0


class SelectorConfig(BaseModel):
    document_links: str
    document_type: Optional[str] = None
    document_date: Optional[str] = None
    title: Optional[str] = None


class PaginationConfig(BaseModel):
    type: str = "none"  # none, numbered, next_button, infinite_scroll
    next_selector: Optional[str] = None
    max_pages: int = 100


class DiscoveryConfig(BaseModel):
    method: str = "html_parse"  # html_parse, api, sitemap, rss
    selectors: SelectorConfig
    pagination: PaginationConfig = PaginationConfig()


class DocumentTypeConfig(BaseModel):
    type: str
    pattern: str
    schema: str


class SourceConfig(BaseModel):
    name: str
    base_url: HttpUrl
    discovery: DiscoveryConfig
    documents: list[DocumentTypeConfig]
    rate_limit: RateLimitConfig = RateLimitConfig()


class LLMConfig(BaseModel):
    provider: str = "anthropic"
    model: str = "claude-sonnet-4-20250514"
    max_tokens: int = 4096
    temperature: float = 0.0


class StorageConfig(BaseModel):
    documents_path: Path = Path("./data/documents")
    database_url: str


class Settings(BaseModel):
    storage: StorageConfig
    llm: LLMConfig
    log_level: str = "INFO"


class ConfigService:
    """Service for loading and managing configuration."""
    
    def __init__(self, config_dir: Path):
        self.config_dir = config_dir
        self._settings: Optional[Settings] = None
        self._sources: dict[str, SourceConfig] = {}
    
    def load_settings(self) -> Settings:
        """Load main settings.yaml file."""
        ...
    
    def load_source(self, name: str) -> SourceConfig:
        """Load a specific source configuration."""
        ...
    
    def list_sources(self) -> list[str]:
        """List all available source configurations."""
        ...
    
    def load_schema(self, schema_path: str) -> dict:
        """Load an extraction schema definition."""
        ...
```

### ScraperService

```python
# src/financial_scraper/services/scraper.py
"""
Async web scraping service.

Responsibilities:
- Fetch web pages with rate limiting
- Handle retries and error recovery
- Parse HTML for document discovery
- Support various pagination strategies
- Manage sessions and cookies
"""

from dataclasses import dataclass
from datetime import datetime
from typing import AsyncIterator, Optional
import httpx


@dataclass
class DiscoveredDocument:
    """A document discovered during scraping."""
    url: str
    title: Optional[str]
    document_type: Optional[str]
    document_date: Optional[datetime]
    metadata: dict


class ScraperService:
    """Async web scraping with rate limiting and retries."""
    
    def __init__(
        self,
        rate_limit: float = 2.0,
        max_retries: int = 3,
        timeout: float = 30.0
    ):
        self.rate_limit = rate_limit
        self.max_retries = max_retries
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self) -> "ScraperService":
        """Initialize async HTTP client."""
        ...
    
    async def __aexit__(self, *args) -> None:
        """Close async HTTP client."""
        ...
    
    async def fetch_page(self, url: str) -> str:
        """Fetch a single page with rate limiting."""
        ...
    
    async def discover_documents(
        self,
        source_config: "SourceConfig"
    ) -> AsyncIterator[DiscoveredDocument]:
        """
        Discover documents from a source.
        
        Handles pagination and yields documents as they're found.
        """
        ...
    
    async def download_document(
        self,
        url: str,
        destination: "Path"
    ) -> tuple[str, int]:
        """
        Download a document to disk.
        
        Returns (file_hash, file_size_bytes).
        """
        ...
```

### DocumentService

```python
# src/financial_scraper/services/document.py
"""
Document lifecycle management service.

Responsibilities:
- Coordinate document download and storage
- Manage file organization on disk
- Track document metadata in database
- Handle deduplication via content hashing
- Support document retrieval for processing
"""

from pathlib import Path
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.document import Document
from ..models.source import Source
from .scraper import DiscoveredDocument


class DocumentService:
    """Manages document storage and retrieval."""
    
    def __init__(
        self,
        storage_path: Path,
        scraper_service: "ScraperService",
        session: AsyncSession
    ):
        self.storage_path = storage_path
        self.scraper = scraper_service
        self.session = session
    
    async def process_discovered_document(
        self,
        source: Source,
        discovered: DiscoveredDocument
    ) -> Optional[Document]:
        """
        Process a discovered document.
        
        Downloads if new, skips if already exists (by hash).
        Returns the Document model or None if skipped.
        """
        ...
    
    async def get_unprocessed_documents(
        self,
        source_id: int,
        limit: int = 100
    ) -> list[Document]:
        """Get documents pending extraction."""
        ...
    
    async def mark_processed(
        self,
        document_id: int,
        error: Optional[str] = None
    ) -> None:
        """Mark a document as processed or failed."""
        ...
    
    def get_document_path(self, document: Document) -> Path:
        """Get the full filesystem path for a document."""
        ...
    
    def _generate_storage_path(
        self,
        source: Source,
        discovered: DiscoveredDocument
    ) -> Path:
        """Generate organized storage path for a document."""
        # Example: data/documents/strategy_financial/2024/01/filename.pdf
        ...
```

### ParserService

```python
# src/financial_scraper/services/parser.py
"""
Document parsing and extraction coordination service.

Responsibilities:
- Load and parse document content (PDF, HTML)
- Coordinate LLM extraction calls
- Validate extracted data against schemas
- Create FinancialStatement and Extraction records
"""

from pathlib import Path
from typing import Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.document import Document
from ..models.statement import FinancialStatement, StatementType
from ..models.extraction import Extraction


class ParserService:
    """Coordinates document parsing and LLM extraction."""
    
    def __init__(
        self,
        llm_service: "LLMService",
        config_service: "ConfigService",
        session: AsyncSession
    ):
        self.llm = llm_service
        self.config = config_service
        self.session = session
    
    async def parse_document(
        self,
        document: Document,
        run_id: int
    ) -> list[Extraction]:
        """
        Parse a document and extract structured data.
        
        1. Load document content
        2. Classify statement type
        3. Load appropriate extraction schema
        4. Call LLM for extraction
        5. Validate and store results
        """
        ...
    
    async def extract_text(self, file_path: Path, mime_type: str) -> str:
        """Extract text content from a document."""
        ...
    
    async def classify_statement_type(
        self,
        text: str,
        source_config: "SourceConfig"
    ) -> StatementType:
        """Classify the type of financial statement."""
        ...
    
    async def validate_extraction(
        self,
        data: dict[str, Any],
        schema: dict
    ) -> tuple[bool, list[str]]:
        """Validate extracted data against schema."""
        ...
```

### LLMService

```python
# src/financial_scraper/services/llm.py
"""
LLM integration service.

Responsibilities:
- Abstract LLM provider details
- Manage prompts and system messages
- Handle structured output extraction
- Implement retry logic for API failures
- Track token usage and costs
"""

from typing import Any, Optional
from pydantic import BaseModel


class ExtractionResult(BaseModel):
    """Result from an LLM extraction call."""
    data: dict[str, Any]
    raw_response: str
    model: str
    input_tokens: int
    output_tokens: int
    confidence_score: Optional[float] = None


class LLMService:
    """Abstracted LLM service for document extraction."""
    
    def __init__(
        self,
        provider: str = "anthropic",
        model: str = "claude-sonnet-4-20250514",
        api_key: Optional[str] = None,
        max_retries: int = 3
    ):
        self.provider = provider
        self.model = model
        self.api_key = api_key
        self.max_retries = max_retries
    
    async def extract_structured_data(
        self,
        text: str,
        schema: dict,
        system_prompt: Optional[str] = None
    ) -> ExtractionResult:
        """
        Extract structured data from text using LLM.
        
        Uses the schema to guide extraction and validate output.
        """
        ...
    
    async def classify_document(
        self,
        text: str,
        categories: list[str]
    ) -> tuple[str, float]:
        """
        Classify a document into one of the given categories.
        
        Returns (category, confidence_score).
        """
        ...
    
    def _build_extraction_prompt(
        self,
        text: str,
        schema: dict
    ) -> str:
        """Build the extraction prompt from schema definition."""
        ...
```

---

## Configuration Examples

### Main Settings

```yaml
# config/settings.yaml
storage:
  documents_path: "./data/documents"
  database_url: "postgresql+asyncpg://user:pass@localhost:5432/financial_scraper"

llm:
  provider: "anthropic"
  model: "claude-sonnet-4-20250514"
  max_tokens: 4096
  temperature: 0.0

log_level: "INFO"
```

### Source Configuration

```yaml
# config/sources/strategy.yaml
source:
  name: strategy_financial
  base_url: https://www.strategy.com/financial-documents
  
  discovery:
    method: html_parse
    selectors:
      document_links: "a.document-link, a[href*='.pdf']"
      document_type: ".document-type, .filing-type"
      document_date: ".document-date, time[datetime]"
      title: ".document-title, h3"
    pagination:
      type: numbered
      next_selector: "a.next-page, a[rel='next']"
      max_pages: 50

  documents:
    - type: "8-K"
      pattern: "8-K|8K|Form 8-K"
      schema: "schemas/8k.yaml"
    - type: "10-K"
      pattern: "10-K|10K|Form 10-K|Annual Report"
      schema: "schemas/10k.yaml"
    - type: "10-Q"
      pattern: "10-Q|10Q|Form 10-Q|Quarterly Report"
      schema: "schemas/10q.yaml"

  rate_limit:
    requests_per_second: 2
    retry_attempts: 3
    retry_delay_seconds: 1.5
```

### Extraction Schema

```yaml
# config/schemas/8k.yaml
schema:
  name: "form_8k_extraction"
  version: "1.0.0"
  description: "Extraction schema for SEC Form 8-K filings"
  
  system_prompt: |
    You are a financial document analyst. Extract structured data from 
    SEC Form 8-K filings. Be precise and only include information that 
    is explicitly stated in the document. If a field cannot be determined,
    use null.

  fields:
    - name: filing_date
      type: date
      description: "Date the form was filed with the SEC"
      required: true
      
    - name: company_name
      type: string
      description: "Full legal name of the reporting company"
      required: true
      
    - name: ticker_symbol
      type: string
      description: "Stock ticker symbol"
      required: false
      
    - name: cik_number
      type: string
      description: "SEC Central Index Key number"
      required: false
      
    - name: items_reported
      type: array
      items:
        type: object
        properties:
          item_number:
            type: string
            description: "Item number (e.g., 'Item 1.01')"
          item_title:
            type: string
            description: "Title of the item"
          summary:
            type: string
            description: "Brief summary of the reported event"
      description: "List of items reported in the 8-K"
      required: true
      
    - name: exhibits
      type: array
      items:
        type: object
        properties:
          exhibit_number:
            type: string
          description:
            type: string
      description: "List of exhibits attached to the filing"
      required: false
      
    - name: financial_highlights
      type: object
      properties:
        revenue:
          type: number
          description: "Revenue if reported"
        net_income:
          type: number
          description: "Net income if reported"
        eps:
          type: number
          description: "Earnings per share if reported"
      description: "Key financial figures if disclosed"
      required: false

  validation:
    - rule: "filing_date must be a valid date"
    - rule: "items_reported must have at least one item"
```

---

## CLI Interface

```python
# src/financial_scraper/cli.py
"""
Command-line interface for financial scraper.

Commands:
- run: Execute extraction for one or all sources
- list-sources: Show available source configurations
- backfill: Re-process documents from a specific date
- status: Show extraction run status
- validate-config: Validate configuration files
"""

import click
from datetime import date


@click.group()
@click.option("--config-dir", default="./config", help="Configuration directory")
@click.pass_context
def cli(ctx, config_dir):
    """Financial document scraper and extractor."""
    ctx.ensure_object(dict)
    ctx.obj["config_dir"] = config_dir


@cli.command()
@click.option("--source", "-s", help="Source name to process")
@click.option("--all", "all_sources", is_flag=True, help="Process all sources")
@click.option("--dry-run", is_flag=True, help="Show what would be done")
@click.pass_context
def run(ctx, source, all_sources, dry_run):
    """Run extraction for specified source(s)."""
    ...


@cli.command("list-sources")
@click.pass_context
def list_sources(ctx):
    """List all configured sources."""
    ...


@cli.command()
@click.option("--source", "-s", required=True, help="Source name")
@click.option("--since", required=True, type=click.DateTime(), help="Start date")
@click.option("--until", type=click.DateTime(), help="End date (default: today)")
@click.pass_context
def backfill(ctx, source, since, until):
    """Backfill documents from a specific date range."""
    ...


@cli.command()
@click.option("--run-id", "-r", type=int, help="Specific run ID")
@click.option("--source", "-s", help="Filter by source")
@click.option("--limit", default=10, help="Number of runs to show")
@click.pass_context
def status(ctx, run_id, source, limit):
    """Show extraction run status."""
    ...


@cli.command("validate-config")
@click.option("--source", "-s", help="Validate specific source")
@click.pass_context
def validate_config(ctx, source):
    """Validate configuration files."""
    ...


if __name__ == "__main__":
    cli()
```

### CLI Usage Examples

```bash
# Run extraction for a specific source
financial-scraper run --source strategy_financial

# Run all sources
financial-scraper run --all

# Dry run to see what would happen
financial-scraper run --source strategy_financial --dry-run

# List available sources
financial-scraper list-sources

# Backfill from a specific date
financial-scraper backfill --source strategy_financial --since 2024-01-01

# Check status of recent runs
financial-scraper status --limit 5

# Check specific run
financial-scraper status --run-id 42

# Validate configuration
financial-scraper validate-config
financial-scraper validate-config --source strategy_financial
```

---

## Database Schema

```sql
-- PostgreSQL schema for reference

CREATE TYPE statement_type AS ENUM (
    '8-K', '10-K', '10-Q', 'S-1', 
    'annual_report', 'quarterly_report', 'press_release', 'other'
);

CREATE TYPE run_status AS ENUM (
    'pending', 'running', 'completed', 'failed', 'partial'
);

CREATE TABLE sources (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) UNIQUE NOT NULL,
    base_url VARCHAR(2048) NOT NULL,
    config_path VARCHAR(512) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    last_scraped_at TIMESTAMPTZ,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE documents (
    id SERIAL PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id),
    source_url VARCHAR(2048) NOT NULL,
    file_path VARCHAR(1024) NOT NULL,
    file_hash VARCHAR(64) NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    mime_type VARCHAR(255) NOT NULL,
    title VARCHAR(1024),
    document_date TIMESTAMPTZ,
    is_processed BOOLEAN DEFAULT FALSE,
    processing_error TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX ix_documents_source_url ON documents(source_id, source_url);
CREATE INDEX ix_documents_document_date ON documents(document_date);
CREATE INDEX ix_documents_file_hash ON documents(file_hash);

CREATE TABLE financial_statements (
    id SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id),
    statement_type statement_type NOT NULL,
    schema_version VARCHAR(50) NOT NULL,
    filing_date TIMESTAMPTZ,
    period_end_date TIMESTAMPTZ,
    company_name VARCHAR(512),
    ticker_symbol VARCHAR(20),
    cik_number VARCHAR(20),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX ix_statements_type_date ON financial_statements(statement_type, filing_date);

CREATE TABLE extraction_runs (
    id SERIAL PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id),
    status run_status DEFAULT 'pending',
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    config_snapshot JSONB NOT NULL,
    triggered_by VARCHAR(255) NOT NULL,
    documents_found INTEGER DEFAULT 0,
    documents_processed INTEGER DEFAULT 0,
    documents_failed INTEGER DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE extractions (
    id SERIAL PRIMARY KEY,
    statement_id INTEGER NOT NULL REFERENCES financial_statements(id),
    run_id INTEGER NOT NULL REFERENCES extraction_runs(id),
    schema_name VARCHAR(255) NOT NULL,
    schema_version VARCHAR(50) NOT NULL,
    llm_model VARCHAR(255) NOT NULL,
    extracted_data JSONB NOT NULL,
    raw_llm_response TEXT,
    confidence_score FLOAT,
    validation_errors JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX ix_extractions_statement_id ON extractions(statement_id);
CREATE INDEX ix_extractions_run_id ON extractions(run_id);
```

---

## Project Setup (pyproject.toml)

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "financial-scraper"
version = "0.1.0"
description = "Config-driven financial document scraper and extractor"
readme = "README.md"
requires-python = ">=3.11"
license = "MIT"
authors = [
    { name = "Your Name", email = "you@example.com" }
]
dependencies = [
    "httpx>=0.27.0",
    "beautifulsoup4>=4.12.0",
    "lxml>=5.0.0",
    "sqlalchemy[asyncio]>=2.0.0",
    "asyncpg>=0.29.0",
    "pydantic>=2.0.0",
    "pydantic-settings>=2.0.0",
    "pyyaml>=6.0.0",
    "click>=8.1.0",
    "anthropic>=0.25.0",
    "pypdf>=4.0.0",
    "python-magic>=0.4.27",
    "tenacity>=8.2.0",
    "structlog>=24.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.23.0",
    "pytest-cov>=4.1.0",
    "ruff>=0.3.0",
    "mypy>=1.8.0",
    "pre-commit>=3.6.0",
]

[project.scripts]
financial-scraper = "financial_scraper.cli:cli"

[tool.hatch.build.targets.wheel]
packages = ["src/financial_scraper"]

[tool.ruff]
target-version = "py311"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "N", "W", "UP", "B", "C4", "SIM"]

[tool.mypy]
python_version = "3.11"
strict = true
plugins = ["pydantic.mypy"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "-v --cov=src/financial_scraper --cov-report=term-missing"
```

---

## Implementation Phases

### Phase 1: Foundation (Week 1)

- [ ] Project structure and pyproject.toml
- [ ] Core module (config loading, database setup, exceptions)
- [ ] ORM models with migrations (alembic)
- [ ] Basic ConfigService with validation
- [ ] Unit tests for config loading

### Phase 2: Scraping (Week 2)

- [ ] ScraperService with rate limiting
- [ ] HTML parsing and document discovery
- [ ] Pagination handling
- [ ] DocumentService for storage
- [ ] Integration tests with mock server

### Phase 3: Extraction (Week 3)

- [ ] LLMService with Anthropic integration
- [ ] ParserService for coordination
- [ ] PDF text extraction
- [ ] Schema-driven extraction
- [ ] Validation and error handling

### Phase 4: CLI & Polish (Week 4)

- [ ] CLI implementation
- [ ] Logging and monitoring
- [ ] Error recovery and retry logic
- [ ] Documentation
- [ ] End-to-end tests

---

## Claude Code Implementation Prompt

Use the following prompt to begin implementation with Claude Code:

---

I need to build a Python package called `financial_scraper` for extracting financial statements from websites. This is a config-driven system that needs to be highly generalizable.

**Requirements**

Core Architecture:
- Python 3.11+ package using modern tooling (pyproject.toml, ruff, pytest)
- Config-driven via YAML files (sources, schemas, settings)
- Clear separation: models/, services/, core/
- Async-first for scraping efficiency (httpx + asyncio)
- SQLAlchemy 2.0 ORM with PostgreSQL

Services Needed:
1. ConfigService - Loads and validates YAML configs, provides typed access
2. ScraperService - Async web fetching with rate limiting, retries, session management
3. DocumentService - Downloads documents, stores raw files, manages document lifecycle
4. ParserService - Coordinates LLM extraction, validates outputs against schemas
5. LLMService - Abstracted LLM calls (start with Anthropic), structured output extraction

ORM Models:
- Source - Website definitions, last scraped timestamp
- Document - Raw document metadata, file path, source FK
- FinancialStatement - Categorized statement (type: 8K, 10K, etc.), document FK
- Extraction - Parsed data as JSONB, schema version, statement FK
- ExtractionRun - Audit trail for each run (start, end, status, errors)

Config Structure:
- config/settings.yaml - Database URL, LLM config, storage paths
- config/sources/*.yaml - One per website with discovery rules, selectors, rate limits
- config/schemas/*.yaml - Extraction schemas per document type (what fields to extract)

First Implementation Target:
- Source: https://www.strategy.com/financial-documents
- Document type: 8K statements
- Extract: filing date, form type, items reported, key financial figures

CLI Interface:

```text
financial-scraper run --source strategy_financial
financial-scraper run --all
financial-scraper list-sources
financial-scraper backfill --source strategy_financial --since 2024-01-01
```

Key Principles:
- Every service should be independently testable with clear interfaces
- Use dependency injection pattern for services
- Comprehensive logging throughout
- Pydantic for config validation and extraction schemas
- Store raw documents before any processing (reproducibility)

Please start by:
1. Setting up the package structure with pyproject.toml
2. Implementing the core/ module (config loading, database setup, exceptions)
3. Implementing the ORM models
4. Creating example YAML configs for the strategy.com source

I'll iterate with you on the services after the foundation is solid.

---

## Open Questions

Before finalizing implementation, consider:

1. **Storage**: Local filesystem for now, or S3/cloud storage abstraction from the start?
2. **Scheduling**: Build scheduling into the package, or handle externally (cron, Airflow)?
3. **Auth handling**: Any sources require login/API keys, or all public?
4. **Output format**: Just database storage, or also exports (CSV, JSON)?
5. **Notifications**: Alert on failures via email/Slack?

# Financial Document Intelligence Scraper - System Specifications

## 1. Executive Summary
This document outlines the architecture and technical specifications for `findoc_scraper`, a Python-based generalized ETL pipeline. The system is designed to scrape financial websites, identify specific documents (starting with 8-K statements), persist them, and extract structured data using LLMs. The system is driven by YAML configuration files to ensure scalability across different data sources.

## 2. Architecture Overview

The system adheres to a strict "Separation of Concerns" philosophy, divided into four distinct layers:

### A. Configuration Layer (The Brain)
* **Responsibility:** Loads, validates, and serves the scraping strategy.
* **Tech:** `PyYAML` for loading, `Pydantic` for strict schema validation.
* **Input:** YAML files defining targets (URLs) and goals (Document Types).

### B. Ingestion Service (The Hands)
* **Responsibility:** Resilient data fetching. It treats the target as a "black box" and returns raw HTML or binary data.
* **Tech:** `requests` (Phase 1), with hooks for `Selenium`/`Playwright` (Phase 2).
* **Key Feature:** Rate limiting, retry logic, and user-agent rotation.

### C. Extraction & Routing Service (The Eyes)
* **Responsibility:** Analyzing raw content to find and parse target documents.
* **Tech:** LLM integration (via `LangChain` or `Instructor`) for semantic extraction.
* **Workflow:**
    1.  **Discovery:** "Find the link to the latest 8K."
    2.  **Classification:** "Is this PDF actually an 8K?"
    3.  **Extraction:** "Extract the financial tables and material events."

### D. Persistence Layer (The Memory)
* **Responsibility:** Storing the raw files and the structured data.
* **Tech:** `PostgreSQL` (Async), `SQLModel` (ORM).
* **Data Strategy:**
    * Metadata in Postgres.
    * Raw files (PDF/HTML) in Blob Storage (S3/Local MinIO), referenced by file path in Postgres.

---

## 3. Project Structure

The package will use `poetry` for dependency management.

```text
findoc_scraper/
├── config/
│   ├── __init__.py
│   ├── loader.py           # YAML loading logic
│   └── schema.py           # Pydantic models for config validation
├── database/
│   ├── __init__.py
│   ├── engine.py           # Async DB connection setup
│   └── models.py           # SQLModel definitions (Source, Document, Extraction)
├── services/
│   ├── ingestion/
│   │   ├── __init__.py
│   │   └── fetcher.py      # HTTP Request handling
│   └── processing/
│       ├── __init__.py
│       ├── classifier.py   # LLM logic to identify doc types
│       └── parser.py       # LLM logic to extract fields
├── orchestrator/
│   ├── __init__.py
│   └── pipeline.py         # Main loop: Config -> Ingest -> Process -> Save
├── tests/
├── poetry.lock
├── pyproject.toml
└── config.yaml             # Example configuration
```

---

## 4. Configuration Schema (YAML)

The system behavior is defined entirely by YAML. This allows non-engineers to add new sources later.

**File:** `config.yaml`
```yaml
global_settings:
  user_agent: "FinDocBot/1.0"
  max_retries: 3
  storage_backend: "local" # or "s3"

sources:
  - id: "strategy_co_ir"
    name: "Strategy Co Investor Relations"
    base_url: "[https://www.strategy.com/financial-documents](https://www.strategy.com/financial-documents)"
    frequency: "weekly"
    
    # Strategy for fetching (static vs dynamic)
    ingestion_type: "static_html" 
    
    # What are we looking for?
    targets:
      - doc_type: "8K"
        description: "Current Report 8-K"
        # Optional: Hints for the LLM to find the link
        search_hints: ["8-K", "Current Report", "SEC Filing"]
        
    extraction_schema:
      model: "FinancialStatement8K" # Maps to a Pydantic model in the code
```

---

## 5. Data Models (ORM)

We use `SQLModel` to combine Pydantic validation with SQLAlchemy table definitions.

**File:** `database/models.py`

```python
from typing import Optional, List
from datetime import datetime
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import Column

class Source(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    base_url: str
    config_hash: str # To track if the YAML changed
    last_scraped_at: Optional[datetime] = None
    
    documents: List["Document"] = Relationship(back_populates="source")

class Document(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    source_id: int = Field(foreign_key="source.id")
    
    doc_type: str # e.g., "8K", "10Q"
    url_found: str
    storage_path: str # Path to local disk or S3 key
    checksum: str # SHA256 to prevent duplicate downloads
    captured_at: datetime = Field(default_factory=datetime.utcnow)
    
    source: Source = Relationship(back_populates="documents")
    extractions: List["Extraction"] = Relationship(back_populates="document")

class Extraction(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    document_id: int = Field(foreign_key="document.id")
    
    schema_version: str
    # Flexible JSON storage for the parsed data (e.g. material events)
    data: dict = Field(default={}, sa_column=Column(JSONB))
    
    document: Document = Relationship(back_populates="extractions")
```

---

## 6. Implementation Prompt for Claude Code

Use the following prompt to initialize the coding session with your AI agent.

```text
I am building a modular Python package for automated financial document intelligence. I need you to act as the Lead Architect and implement the core scaffolding and the first vertical slice of functionality.

**Project Goal:**
Build a system that scrapes financial websites based on YAML configurations, identifies specific documents (starting with 8K statements), stores them, and uses an LLM to parse them into structured data.

**Tech Stack Constraints:**
- Language: Python 3.10+
- Package Manager: Poetry
- Database: PostgreSQL (async)
- ORM: SQLModel (for combining Pydantic/SQLAlchemy)
- LLM Integration: LangChain or Instructor (for structured output)
- Configuration: PyYAML + Pydantic Settings

**Architecture Requirements:**
I require a strict "Separation of Concerns." Please structure the package as follows:

1. `config/`: Handles loading and validating YAML configuration files.
2. `services/ingestion/`: Purely responsible for HTTP requests. Returns raw bytes/text.
3. `services/processing/`: The LLM logic. Takes raw text -> Classifies -> Extracts structured Pydantic objects.
4. `database/`: SQLModel definitions.
5. `orchestrator/`: The glue code that reads config, calls ingestion, calls processing, and saves to DB.

**Key Data Models (ORM):**
1. `Source`: Represents a website (URL, config_hash, last_scraped).
2. `Document`: Represents a raw file (S3 path or blob, raw_text, checksum).
3. `Extraction`: Represents the parsed data linked to a Document (JSONB column for flexibility).

**The Task:**
We are starting with the **Configuration** and **Data Model** layer.

1. Create a file structure for the package named `findoc_scraper`.
2. Define a Pydantic model for the YAML configuration that allows us to define a `Source` and a list of `TargetDocuments`.
3. Define the SQLModel database entities for `Source`, `Document`, and `Extraction`.
4. Create a dummy `config.yaml` example for "Strategy Co" targeting an 8K document.

Please implement the file structure and these initial models.
```
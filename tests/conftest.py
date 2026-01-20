"""Pytest configuration and fixtures."""

from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from finstat.core.config import ConfigLoader
from finstat.models.base import Base


@pytest.fixture(scope="session")
def test_config_dir(tmp_path_factory) -> Path:
    """Create a temporary config directory with test configurations."""
    config_dir = tmp_path_factory.mktemp("config")

    # Create subdirectories
    (config_dir / "sources").mkdir()
    (config_dir / "schemas").mkdir()
    (config_dir / "exports").mkdir()

    # Create a test source config
    source_yaml = """
source:
  name: test_source
  connector: html_table
  base_url: https://example.com/documents
  is_active: true
  discovery:
    selectors:
      table: "table.documents"
      rows: "tbody tr"
      date: "td:nth-child(1)"
      title: "td:nth-child(2) a"
      link: "td:nth-child(2) a"
      type: "td:nth-child(3)"
    date_format: "%Y-%m-%d"
    type_patterns:
      - pattern: "8-K"
        doc_type: SEC_8K
  filters:
    include_doc_types:
      - SEC_8K
    lookback_days: 30
  extraction:
    - schema: test_schema
      enabled: true
"""
    (config_dir / "sources" / "test_source.yaml").write_text(source_yaml)

    # Create a test schema config
    schema_yaml = """
schema:
  name: test_schema
  version: "1.0.0"
  description: "Test extraction schema"
  system_prompt: "Extract information from the document."
  fields:
    - name: title
      type: string
      required: true
      description: "Document title"
    - name: date
      type: date
      required: false
      description: "Document date"
  evidence_fields:
    - title
  max_input_chars: 50000
"""
    (config_dir / "schemas" / "test_schema.yaml").write_text(schema_yaml)

    # Create a test export config
    export_yaml = """
export:
  name: test_export
  description: "Test export"
  schema: test_schema
  format: csv
  columns:
    - name: Title
      source: extraction.title
    - name: Date
      source: extraction.date
"""
    (config_dir / "exports" / "test_export.yaml").write_text(export_yaml)

    return config_dir


@pytest.fixture
def config_loader(test_config_dir) -> ConfigLoader:
    """Create a ConfigLoader with test configuration."""
    return ConfigLoader(test_config_dir)


@pytest.fixture(scope="session")
def test_db_url() -> str:
    """Get test database URL (SQLite in memory)."""
    return "sqlite:///:memory:"


@pytest.fixture(scope="session")
def test_engine(test_db_url):
    """Create test database engine."""
    engine = create_engine(test_db_url, echo=False)
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture
def db_session(test_engine) -> Session:
    """Create a test database session."""
    session_factory = sessionmaker(bind=test_engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def test_data_dir(tmp_path) -> Path:
    """Create a temporary data directory."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    return data_dir


@pytest.fixture
def sample_html() -> str:
    """Sample HTML for connector testing."""
    return """
<!DOCTYPE html>
<html>
<head><title>Financial Documents</title></head>
<body>
<table class="documents">
    <thead>
        <tr>
            <th>Date</th>
            <th>Title</th>
            <th>Type</th>
        </tr>
    </thead>
    <tbody>
        <tr>
            <td>2024-01-15</td>
            <td><a href="/docs/8k-2024-01-15.pdf">Q4 2023 Results</a></td>
            <td>8-K</td>
        </tr>
        <tr>
            <td>2024-01-10</td>
            <td><a href="/docs/8k-2024-01-10.pdf">Management Change</a></td>
            <td>8-K</td>
        </tr>
    </tbody>
</table>
</body>
</html>
"""


@pytest.fixture
def sample_pdf_path(tmp_path) -> Path:
    """Path for a sample PDF (doesn't create actual PDF)."""
    pdf_path = tmp_path / "sample.pdf"
    return pdf_path

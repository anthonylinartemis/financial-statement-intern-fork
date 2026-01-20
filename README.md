# Financial Statement Scraper (finstat)

Automated financial statement extraction pipeline that discovers, fetches, parses, and extracts structured data from financial documents using LLMs.

## Features

- **Config-First**: All sources, schemas, and exports defined in YAML
- **Fail Gracefully**: One document failure never crashes a run
- **Idempotent**: Re-running produces the same result via deduplication
- **Auditable**: Every extraction stores model, prompt version, and evidence snippets
- **Extensible**: New connectors/parsers/exporters via base class inheritance

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 16+
- Docker (optional, for database)

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd finstat

# Create virtual environment and install dependencies
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Or use uv if available
uv sync
```

### Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env and set your ANTHROPIC_API_KEY
```

### Database Setup

```bash
# Start PostgreSQL with Docker
make db-up

# Run migrations
make db-migrate
```

### Running the Pipeline

```bash
# Validate configuration
finstat validate

# List configured sources
finstat sources

# Run a dry-run (discover without downloading)
finstat run --source strategy_financial --dry-run

# Run full pipeline
finstat run

# Export extractions to CSV
finstat export --schema sec_8k --format csv

# Check pipeline status
finstat status
```

## Project Structure

```
finstat/
├── config/              # YAML configuration files
│   ├── sources/         # Source definitions
│   ├── schemas/         # Extraction schemas
│   └── exports/         # Export definitions
├── src/finstat/         # Main package
│   ├── cli/             # CLI commands
│   ├── connectors/      # Document discovery
│   ├── core/            # Config, logging, exceptions
│   ├── db/              # Database layer
│   ├── exporters/       # Export functionality
│   ├── extractors/      # LLM extraction
│   ├── models/          # SQLAlchemy models
│   ├── parsers/         # Document parsing
│   ├── pipeline/        # Pipeline orchestration
│   └── storage/         # File storage
├── migrations/          # Alembic migrations
└── tests/               # Test suite
```

## Development

```bash
# Run tests
make test

# Run linter
make lint

# Run type checker
make typecheck

# Format code
make format

# Run all checks
make check
```

## Adding a New Source

1. Create a YAML file in `config/sources/`:

```yaml
source:
  name: my_new_source
  connector: html_table
  base_url: https://example.com/documents
  # ... rest of configuration
```

2. Validate: `finstat validate`
3. Test discovery: `finstat run --source my_new_source --dry-run`
4. Run: `finstat run --source my_new_source`

## License

MIT

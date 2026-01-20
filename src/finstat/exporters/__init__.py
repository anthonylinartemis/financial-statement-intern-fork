"""Exporters module - export extractions to various formats."""

from datetime import datetime
from pathlib import Path

from finstat.core.config import ConfigLoader
from finstat.core.logging import get_logger
from finstat.db import Repository, get_session

from .base import BaseExporter
from .csv_exporter import CsvExporter
from .json_exporter import JsonExporter

log = get_logger(__name__)


def run_export(
    config: ConfigLoader,
    schema_name: str,
    output_format: str = "csv",
    output_path: Path | None = None,
) -> Path:
    """
    Run an export for the given schema.

    Args:
        config: Configuration loader.
        schema_name: Name of the extraction schema to export.
        output_format: Output format ("csv" or "json").
        output_path: Optional custom output path.

    Returns:
        Path to the generated export file.
    """
    # Get exporter
    exporters = {
        "csv": CsvExporter,
        "json": JsonExporter,
    }

    exporter_class = exporters.get(output_format)
    if exporter_class is None:
        raise ValueError(f"Unknown export format: {output_format}")

    exporter = exporter_class()

    # Determine output path
    if output_path is None:
        exports_dir = Path("./exports")
        exports_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = exports_dir / f"{schema_name}_{timestamp}.{output_format}"

    # Get extractions from database
    with get_session() as session:
        repo = Repository(session)
        extractions = repo.get_extractions_by_schema(schema_name)

        if not extractions:
            log.warning("No extractions found", schema=schema_name)
            # Create empty file
            output_path.touch()
            return output_path

        # Export data
        exporter.export(extractions, output_path, repo)

    log.info("Export complete", path=str(output_path), count=len(extractions))
    return output_path


__all__ = [
    "BaseExporter",
    "CsvExporter",
    "JsonExporter",
    "run_export",
]

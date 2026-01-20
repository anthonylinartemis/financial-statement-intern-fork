"""Main CLI entry point for finstat."""

import sys
from pathlib import Path

import click

from finstat.core.config import ConfigLoader, get_config
from finstat.core.logging import get_logger, setup_logging


@click.group()
@click.option(
    "--config-dir",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="Path to configuration directory",
)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"]),
    default="INFO",
    help="Logging level",
)
@click.option(
    "--log-format",
    type=click.Choice(["console", "json"]),
    default="console",
    help="Log output format",
)
@click.pass_context
def cli(ctx: click.Context, config_dir: Path | None, log_level: str, log_format: str) -> None:
    """Financial Statement Scraper - Automated extraction pipeline."""
    setup_logging(log_level=log_level, log_format=log_format)

    ctx.ensure_object(dict)
    if config_dir:
        ctx.obj["config"] = ConfigLoader(config_dir)
    else:
        ctx.obj["config"] = get_config()


@cli.command()
@click.pass_context
def sources(ctx: click.Context) -> None:
    """List configured sources."""
    config: ConfigLoader = ctx.obj["config"]
    source_names = config.list_sources()

    if not source_names:
        click.echo("No sources configured.")
        click.echo(f"Add source YAML files to: {config.config_dir / 'sources'}")
        return

    click.echo("Configured sources:")
    for name in source_names:
        try:
            source_config = config.load_source(name)
            status = "active" if source_config.is_active else "inactive"
            click.echo(f"  - {name} ({source_config.connector}) [{status}]")
        except Exception as e:
            click.echo(f"  - {name} [ERROR: {e}]")


@cli.command()
@click.pass_context
def schemas(ctx: click.Context) -> None:
    """List configured extraction schemas."""
    config: ConfigLoader = ctx.obj["config"]
    schema_names = config.list_schemas()

    if not schema_names:
        click.echo("No schemas configured.")
        click.echo(f"Add schema YAML files to: {config.config_dir / 'schemas'}")
        return

    click.echo("Configured extraction schemas:")
    for name in schema_names:
        try:
            schema_config = config.load_schema(name)
            field_count = len(schema_config.fields)
            click.echo(f"  - {name} v{schema_config.version} ({field_count} fields)")
        except Exception as e:
            click.echo(f"  - {name} [ERROR: {e}]")


@cli.command()
@click.pass_context
def validate(ctx: click.Context) -> None:
    """Validate all configuration files."""
    config: ConfigLoader = ctx.obj["config"]
    errors = []

    click.echo("Validating configuration files...")

    # Validate sources
    source_names = config.list_sources()
    for name in source_names:
        try:
            config.load_source(name)
            click.echo(f"  ✓ sources/{name}.yaml")
        except Exception as e:
            errors.append(f"sources/{name}.yaml: {e}")
            click.echo(f"  ✗ sources/{name}.yaml: {e}")

    # Validate schemas
    schema_names = config.list_schemas()
    for name in schema_names:
        try:
            config.load_schema(name)
            click.echo(f"  ✓ schemas/{name}.yaml")
        except Exception as e:
            errors.append(f"schemas/{name}.yaml: {e}")
            click.echo(f"  ✗ schemas/{name}.yaml: {e}")

    # Validate exports
    export_names = config.list_exports()
    for name in export_names:
        try:
            config.load_export(name)
            click.echo(f"  ✓ exports/{name}.yaml")
        except Exception as e:
            errors.append(f"exports/{name}.yaml: {e}")
            click.echo(f"  ✗ exports/{name}.yaml: {e}")

    if errors:
        click.echo(f"\nValidation failed with {len(errors)} error(s)")
        sys.exit(1)
    else:
        click.echo("\nAll configuration files are valid!")


@cli.command()
@click.option("--source", "-s", "source_name", help="Run only this source")
@click.option("--dry-run", is_flag=True, help="Discover documents without downloading")
@click.pass_context
def run(ctx: click.Context, source_name: str | None, dry_run: bool) -> None:
    """Run the document processing pipeline."""
    from finstat.pipeline.runner import PipelineRunner

    config: ConfigLoader = ctx.obj["config"]
    log = get_logger(__name__)

    # Determine which sources to process
    source_names = [source_name] if source_name else config.list_sources()

    if not source_names:
        click.echo("No sources configured. Add source YAML files to config/sources/")
        return

    click.echo(f"Running pipeline for {len(source_names)} source(s)...")
    if dry_run:
        click.echo("(Dry run mode - documents will be discovered but not downloaded)")

    runner = PipelineRunner(config)
    try:
        metrics = runner.run(source_names=source_names, dry_run=dry_run)

        click.echo("\nPipeline completed:")
        click.echo(f"  Discovered: {metrics.documents_discovered}")
        click.echo(f"  Fetched:    {metrics.documents_fetched}")
        click.echo(f"  Parsed:     {metrics.documents_parsed}")
        click.echo(f"  Extracted:  {metrics.documents_extracted}")
        click.echo(f"  Skipped:    {metrics.documents_skipped}")
        click.echo(f"  Errors:     {metrics.documents_errored}")
    except Exception as e:
        log.error("Pipeline failed", error=str(e))
        click.echo(f"Pipeline failed: {e}")
        sys.exit(1)


@cli.command()
@click.option("--schema", "-s", "schema_name", required=True, help="Extraction schema name")
@click.option(
    "--format",
    "-f",
    "output_format",
    type=click.Choice(["csv", "json"]),
    default="csv",
    help="Output format",
)
@click.option("--output", "-o", type=click.Path(path_type=Path), help="Output file path")
@click.pass_context
def export(
    ctx: click.Context,
    schema_name: str,
    output_format: str,
    output: Path | None,
) -> None:
    """Export extractions to CSV or JSON."""
    from finstat.exporters import run_export

    config: ConfigLoader = ctx.obj["config"]
    log = get_logger(__name__)

    click.echo(f"Exporting {schema_name} extractions to {output_format}...")

    try:
        output_path = run_export(
            config=config,
            schema_name=schema_name,
            output_format=output_format,
            output_path=output,
        )
        click.echo(f"Export completed: {output_path}")
    except Exception as e:
        log.error("Export failed", error=str(e))
        click.echo(f"Export failed: {e}")
        sys.exit(1)


@cli.command()
@click.pass_context
def status(ctx: click.Context) -> None:
    """Show pipeline status and statistics."""
    from finstat.db import Repository, get_session

    config: ConfigLoader = ctx.obj["config"]

    click.echo("Pipeline Status")
    click.echo("=" * 40)

    try:
        with get_session() as session:
            repo = Repository(session)

            # Show source status
            click.echo("\nSources:")
            source_names = config.list_sources()
            for name in source_names:
                source = repo.get_source_by_name(name)
                if source:
                    last_run = (
                        source.last_run_at.strftime("%Y-%m-%d %H:%M")
                        if source.last_run_at
                        else "Never"
                    )
                    click.echo(f"  - {name}: Last run: {last_run}")
                else:
                    click.echo(f"  - {name}: Not yet registered")

            # Show document counts
            click.echo("\nDocuments by status:")
            counts = repo.get_document_counts_by_status()
            for status_value, count in sorted(counts.items()):
                click.echo(f"  - {status_value}: {count}")

            # Show recent runs
            click.echo("\nRecent runs:")
            runs = repo.get_recent_runs(limit=5)
            for run_record in runs:
                run_time = (
                    run_record.started_at.strftime("%Y-%m-%d %H:%M")
                    if run_record.started_at
                    else "N/A"
                )
                extracted = run_record.documents_extracted
                errored = run_record.documents_errored
                click.echo(f"  - {run_time}: {run_record.status.value} ")
                click.echo(f"    ({extracted} extracted, {errored} errors)")

    except Exception as e:
        click.echo(f"Error retrieving status: {e}")
        click.echo("(Database may not be initialized. Run 'make db-migrate' first.)")


@cli.command()
@click.option("--source", "-s", "source_name", help="Backfill only this source")
@click.option("--days", type=int, default=90, help="Number of days to look back")
@click.pass_context
def backfill(ctx: click.Context, source_name: str | None, days: int) -> None:
    """Backfill historical documents."""
    from finstat.pipeline.runner import PipelineRunner

    config: ConfigLoader = ctx.obj["config"]
    log = get_logger(__name__)

    source_names = [source_name] if source_name else config.list_sources()

    click.echo(f"Backfilling {days} days of documents from {len(source_names)} source(s)...")

    runner = PipelineRunner(config)
    try:
        metrics = runner.run(source_names=source_names, lookback_days=days)

        click.echo("\nBackfill completed:")
        click.echo(f"  Discovered: {metrics.documents_discovered}")
        click.echo(f"  Fetched:    {metrics.documents_fetched}")
        click.echo(f"  Parsed:     {metrics.documents_parsed}")
        click.echo(f"  Extracted:  {metrics.documents_extracted}")
        click.echo(f"  Skipped:    {metrics.documents_skipped}")
        click.echo(f"  Errors:     {metrics.documents_errored}")
    except Exception as e:
        log.error("Backfill failed", error=str(e))
        click.echo(f"Backfill failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    cli()

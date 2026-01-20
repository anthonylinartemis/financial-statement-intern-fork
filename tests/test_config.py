"""Tests for configuration loading."""

import pytest

from finstat.core.config import Settings


class TestSettings:
    """Tests for Settings class."""

    def test_default_settings(self):
        """Test default settings values."""
        settings = Settings()
        assert settings.db_pool_size == 5
        assert settings.log_level == "INFO"
        assert settings.log_format == "console"

    def test_database_url_default(self):
        """Test default database URL."""
        settings = Settings()
        assert "finstat" in settings.database_url


class TestConfigLoader:
    """Tests for ConfigLoader class."""

    def test_load_source(self, config_loader):
        """Test loading a source configuration."""
        source = config_loader.load_source("test_source")
        assert source.name == "test_source"
        assert source.connector == "html_table"
        assert source.base_url == "https://example.com/documents"

    def test_load_source_not_found(self, config_loader):
        """Test loading a non-existent source."""
        with pytest.raises(FileNotFoundError):
            config_loader.load_source("nonexistent")

    def test_load_schema(self, config_loader):
        """Test loading a schema configuration."""
        schema = config_loader.load_schema("test_schema")
        assert schema.name == "test_schema"
        assert schema.version == "1.0.0"
        assert len(schema.fields) == 2

    def test_load_export(self, config_loader):
        """Test loading an export configuration."""
        export = config_loader.load_export("test_export")
        assert export.name == "test_export"
        assert export.format == "csv"

    def test_list_sources(self, config_loader):
        """Test listing available sources."""
        sources = config_loader.list_sources()
        assert "test_source" in sources

    def test_list_schemas(self, config_loader):
        """Test listing available schemas."""
        schemas = config_loader.list_schemas()
        assert "test_schema" in schemas

    def test_source_caching(self, config_loader):
        """Test that source configs are cached."""
        source1 = config_loader.load_source("test_source")
        source2 = config_loader.load_source("test_source")
        assert source1 is source2

    def test_source_config_hash(self, config_loader):
        """Test config hash generation."""
        source = config_loader.load_source("test_source")
        hash1 = source.get_config_hash()
        hash2 = source.get_config_hash()
        assert hash1 == hash2
        assert len(hash1) == 64  # SHA256 hex length

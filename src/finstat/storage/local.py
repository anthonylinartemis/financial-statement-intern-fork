"""Local filesystem storage implementation."""

from pathlib import Path
from urllib.parse import urlparse

from finstat.core.exceptions import StorageReadError, StorageWriteError
from finstat.core.logging import get_logger
from finstat.pipeline.types import RawDocument

from .base import BaseStorage

log = get_logger(__name__)


class LocalStorage(BaseStorage):
    """
    Local filesystem storage backend.

    Organizes documents in a directory structure:
        data/
        ├── raw/
        │   └── {source_name}/
        │       └── {sha256[:2]}/
        │           └── {sha256}.pdf
        └── parsed/
            └── {source_name}/
                └── {document_id}.txt
    """

    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.raw_dir = self.base_dir / "raw"
        self.parsed_dir = self.base_dir / "parsed"

    def store(self, document: RawDocument, source_name: str) -> Path:
        """
        Store a raw document to the filesystem.

        Uses content-addressable storage (SHA256) for deduplication.
        """
        try:
            # Determine file extension from URL or content type
            ext = self._get_extension(document)

            # Create directory structure
            source_dir = self.raw_dir / source_name / document.sha256[:2]
            source_dir.mkdir(parents=True, exist_ok=True)

            # Write file
            file_path = source_dir / f"{document.sha256}{ext}"
            file_path.write_bytes(document.content)

            log.debug(
                "Stored document",
                path=str(file_path),
                size=document.size_bytes,
            )
            return file_path

        except OSError as e:
            raise StorageWriteError(f"Failed to store document: {e}") from e

    def store_text(self, text: str, source_name: str, document_id: int) -> Path:
        """Store parsed text to the filesystem."""
        try:
            # Create directory structure
            source_dir = self.parsed_dir / source_name
            source_dir.mkdir(parents=True, exist_ok=True)

            # Write file
            file_path = source_dir / f"{document_id}.txt"
            file_path.write_text(text, encoding="utf-8")

            log.debug(
                "Stored parsed text",
                path=str(file_path),
                length=len(text),
            )
            return file_path

        except OSError as e:
            raise StorageWriteError(f"Failed to store text: {e}") from e

    def read(self, path: Path) -> bytes:
        """Read a stored document."""
        try:
            return Path(path).read_bytes()
        except OSError as e:
            raise StorageReadError(f"Failed to read document: {e}") from e

    def read_text(self, path: Path) -> str:
        """Read stored text."""
        try:
            return Path(path).read_text(encoding="utf-8")
        except OSError as e:
            raise StorageReadError(f"Failed to read text: {e}") from e

    def _get_extension(self, document: RawDocument) -> str:
        """Determine file extension from content type or URL."""
        # Map content types to extensions
        content_type_map = {
            "application/pdf": ".pdf",
            "text/html": ".html",
            "application/json": ".json",
            "text/plain": ".txt",
        }

        if document.content_type in content_type_map:
            return content_type_map[document.content_type]

        # Try to get from URL
        url_path = urlparse(document.final_url).path
        if "." in url_path:
            return "." + url_path.rsplit(".", 1)[-1].lower()

        # Default to .bin
        return ".bin"

"""Base storage class."""

from abc import ABC, abstractmethod
from pathlib import Path

from finstat.pipeline.types import RawDocument


class BaseStorage(ABC):
    """
    Abstract base class for document storage.

    Storage backends are responsible for:
    1. Storing raw documents (store method)
    2. Storing parsed text (store_text method)
    3. Retrieving stored content (read method)
    """

    @abstractmethod
    def store(self, document: RawDocument, source_name: str) -> Path:
        """
        Store a raw document.

        Args:
            document: The raw document to store.
            source_name: Name of the source for organizing storage.

        Returns:
            Path where the document was stored.
        """
        pass

    @abstractmethod
    def store_text(self, text: str, source_name: str, document_id: int) -> Path:
        """
        Store parsed text.

        Args:
            text: The extracted text content.
            source_name: Name of the source.
            document_id: ID of the document.

        Returns:
            Path where the text was stored.
        """
        pass

    @abstractmethod
    def read(self, path: Path) -> bytes:
        """
        Read a stored document.

        Args:
            path: Path to the stored document.

        Returns:
            Document content as bytes.
        """
        pass

    @abstractmethod
    def read_text(self, path: Path) -> str:
        """
        Read stored text.

        Args:
            path: Path to the stored text file.

        Returns:
            Text content.
        """
        pass

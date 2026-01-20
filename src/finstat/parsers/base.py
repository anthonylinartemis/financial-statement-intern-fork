"""Base parser class."""

from abc import ABC, abstractmethod
from pathlib import Path

from finstat.pipeline.types import ParsedDocument


class BaseParser(ABC):
    """
    Abstract base class for document parsers.

    Parsers are responsible for extracting text from raw documents.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the parser."""
        pass

    @property
    @abstractmethod
    def version(self) -> str:
        """Version of the parser/underlying library."""
        pass

    @abstractmethod
    def parse(self, document_id: int, file_path: Path | str) -> ParsedDocument:
        """
        Parse a document and extract text.

        Args:
            document_id: ID of the document in the database.
            file_path: Path to the document file.

        Returns:
            ParsedDocument with extracted text.
        """
        pass

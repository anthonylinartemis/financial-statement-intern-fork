"""Base exporter class."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from pathlib import Path

from finstat.db.repository import Repository
from finstat.models import Extraction


class BaseExporter(ABC):
    """
    Abstract base class for data exporters.

    Exporters are responsible for converting extractions to output files.
    """

    @abstractmethod
    def export(
        self,
        extractions: Sequence[Extraction],
        output_path: Path,
        repo: Repository,
    ) -> None:
        """
        Export extractions to a file.

        Args:
            extractions: List of extraction records to export.
            output_path: Path for the output file.
            repo: Repository for additional data lookups.
        """
        pass

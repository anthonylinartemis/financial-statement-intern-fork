"""Storage module - document and text storage."""

from pathlib import Path

from .base import BaseStorage
from .local import LocalStorage


def get_storage(data_dir: Path) -> BaseStorage:
    """Factory function to get the appropriate storage backend."""
    return LocalStorage(data_dir)


__all__ = [
    "BaseStorage",
    "LocalStorage",
    "get_storage",
]

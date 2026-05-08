"""Base class for OCR providers."""

from abc import ABC, abstractmethod
from typing import Optional


class OCRProvider(ABC):
    """Abstract base class for OCR providers."""

    @abstractmethod
    async def extract_text(self, image_bytes: bytes) -> str:
        """Extract text from an image.

        Args:
            image_bytes: Raw image bytes (PNG, JPEG, etc.)

        Returns:
            Extracted text
        """
        pass

    @abstractmethod
    def extract_text_sync(self, image_bytes: bytes) -> str:
        """Synchronous version of extract_text.

        Args:
            image_bytes: Raw image bytes

        Returns:
            Extracted text
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name."""
        pass

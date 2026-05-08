"""Tesseract OCR provider."""

import shutil
from typing import Optional

import fitz

from .base import OCRProvider


def is_tesseract_available() -> bool:
    """Check if Tesseract is installed."""
    return shutil.which("tesseract") is not None


class TesseractOCR(OCRProvider):
    """OCR provider using Tesseract via PyMuPDF."""

    def __init__(self, language: str = "eng"):
        """Initialize Tesseract OCR.

        Args:
            language: Tesseract language code (default: "eng")
        """
        self.language = language
        if not is_tesseract_available():
            raise RuntimeError(
                "Tesseract is not installed. Install with: brew install tesseract"
            )

    @property
    def name(self) -> str:
        return "tesseract"

    async def extract_text(self, image_bytes: bytes) -> str:
        """Extract text from image using Tesseract."""
        return self.extract_text_sync(image_bytes)

    def extract_text_sync(self, image_bytes: bytes) -> str:
        """Extract text from image using Tesseract (sync)."""
        try:
            # Create pixmap from image bytes
            pix = fitz.Pixmap(image_bytes)

            # Use PyMuPDF's OCR integration
            ocr_pdf = pix.pdfocr_tobytes(language=self.language)

            # Extract text from OCR'd PDF
            doc = fitz.open("pdf", ocr_pdf)
            if len(doc) > 0:
                text = doc[0].get_text()
                doc.close()
                return text

            doc.close()
            return ""

        except Exception as e:
            print(f"Tesseract OCR error: {e}")
            return ""

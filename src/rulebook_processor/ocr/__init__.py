"""OCR services for text extraction from images."""

from .base import OCRProvider
from .tesseract_ocr import TesseractOCR
from .claude_ocr import ClaudeVisionOCR, OCRResult
from .preprocessing import (
    preprocess_for_ocr,
    preprocess_page_for_ocr,
    preprocess_rulebook_page,
    create_combined_ocr_image,
    extract_dual_color_text,
)
from .image_to_text import (
    image_to_ascii,
    describe_image_with_ai,
    image_to_text_representation,
)
from .text_cleanup import (
    clean_ocr_text,
    clean_line,
    is_garbage_token,
)

__all__ = [
    "OCRProvider",
    "TesseractOCR",
    "ClaudeVisionOCR",
    "OCRResult",
    "preprocess_for_ocr",
    "preprocess_page_for_ocr",
    "preprocess_rulebook_page",
    "create_combined_ocr_image",
    "extract_dual_color_text",
    "image_to_ascii",
    "describe_image_with_ai",
    "image_to_text_representation",
    "clean_ocr_text",
    "clean_line",
    "is_garbage_token",
]

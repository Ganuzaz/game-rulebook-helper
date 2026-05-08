"""PDF reading functionality using PyMuPDF (fitz)."""

import fitz  # PyMuPDF
from pathlib import Path
from typing import List, Dict, Any, Optional, TYPE_CHECKING
from datetime import datetime

from .models import DocumentMetadata, Position

if TYPE_CHECKING:
    from .config import OCRConfig


class PDFReader:
    """Wrapper around PyMuPDF for reading PDF files."""

    def __init__(
        self,
        pdf_path: Path,
        ocr_config: Optional["OCRConfig"] = None,
    ):
        """Initialize PDF reader.

        Args:
            pdf_path: Path to the PDF file
            ocr_config: OCR configuration (if None, uses defaults)
        """
        self.pdf_path = Path(pdf_path)
        self.doc: Optional[fitz.Document] = None
        self._ocr_cache: Dict[int, str] = {}  # Cache OCR results by page
        self._ocr_results: Dict[int, Any] = {}  # Store full OCR results for logging

        # Set up OCR config
        if ocr_config is None:
            from .config import OCRConfig
            ocr_config = OCRConfig()

        self.ocr_config = ocr_config
        self._ocr_provider = None

    @property
    def MIN_TEXT_THRESHOLD(self) -> int:
        """Minimum text to consider page as having text."""
        return self.ocr_config.min_text_threshold

    @property
    def use_ocr(self) -> bool:
        """Whether OCR is enabled."""
        return self.ocr_config.enabled

    def _get_ocr_provider(self):
        """Get or create the OCR provider."""
        if self._ocr_provider is not None:
            return self._ocr_provider

        if not self.ocr_config.enabled:
            return None

        try:
            if self.ocr_config.provider == "claude-vision":
                from .ocr import ClaudeVisionOCR
                self._ocr_provider = ClaudeVisionOCR()
            else:  # tesseract
                from .ocr import TesseractOCR
                self._ocr_provider = TesseractOCR()
        except Exception as e:
            print(f"Failed to initialize OCR provider: {e}")
            return None

        return self._ocr_provider

    def __enter__(self):
        """Context manager entry."""
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    def open(self) -> None:
        """Open the PDF document.

        Raises:
            FileNotFoundError: If PDF file doesn't exist
        """
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {self.pdf_path}")
        self.doc = fitz.open(str(self.pdf_path))

    def close(self) -> None:
        """Close the PDF document."""
        if self.doc:
            self.doc.close()
            self.doc = None

    def get_metadata(self) -> DocumentMetadata:
        """Extract document metadata.

        Returns:
            DocumentMetadata object with PDF information

        Raises:
            RuntimeError: If document is not opened
        """
        if not self.doc:
            raise RuntimeError("Document not opened. Call open() first.")

        metadata_dict = self.doc.metadata

        return DocumentMetadata(
            filename=self.pdf_path.name,
            file_path=str(self.pdf_path.absolute()),
            total_pages=len(self.doc),
            title=metadata_dict.get('title') if metadata_dict.get('title') else None,
            author=metadata_dict.get('author') if metadata_dict.get('author') else None,
            subject=metadata_dict.get('subject') if metadata_dict.get('subject') else None,
            creator=metadata_dict.get('creator') if metadata_dict.get('creator') else None,
            producer=metadata_dict.get('producer') if metadata_dict.get('producer') else None,
            creation_date=self._parse_pdf_date(metadata_dict.get('creationDate'))
        )

    def get_page(self, page_num: int) -> fitz.Page:
        """Get a specific page.

        Args:
            page_num: Page number (0-indexed)

        Returns:
            fitz.Page object

        Raises:
            RuntimeError: If document is not opened
            IndexError: If page number is out of range
        """
        if not self.doc:
            raise RuntimeError("Document not opened. Call open() first.")
        return self.doc[page_num]

    def get_page_text(self, page_num: int, preserve_layout: bool = False) -> str:
        """Extract text from a page, using OCR if needed.

        Args:
            page_num: Page number (0-indexed)
            preserve_layout: Whether to preserve text layout

        Returns:
            Extracted text as string
        """
        page = self.get_page(page_num)

        # Try normal text extraction first
        if preserve_layout:
            text = page.get_text("text")
        else:
            text = page.get_text()

        # If insufficient text and OCR is enabled, try OCR
        if len(text.strip()) < self.MIN_TEXT_THRESHOLD and self.use_ocr:
            ocr_text = self._ocr_page(page_num)
            if ocr_text:
                return ocr_text

        return text

    def _ocr_page(self, page_num: int) -> Optional[str]:
        """Perform OCR on a page using configured provider and preprocessing.

        Args:
            page_num: Page number (0-indexed)

        Returns:
            OCR text or None if failed
        """
        # Check cache first
        if page_num in self._ocr_cache:
            return self._ocr_cache[page_num]

        try:
            page = self.get_page(page_num)

            # Get page as image with configured zoom
            zoom = self.ocr_config.zoom
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            image_bytes = pix.tobytes("png")

            # Apply preprocessing only for traditional OCR (not AI-based)
            # AI vision models like Claude work better with original images
            is_ai_ocr = self.ocr_config.provider in ("claude-vision",)
            if self.ocr_config.preprocess and not is_ai_ocr:
                from .ocr.preprocessing import preprocess_rulebook_page
                image_bytes = preprocess_rulebook_page(
                    image_bytes,
                    handle_dual_colors=True,
                    high_contrast=True,
                )

            # Use configured OCR provider
            ocr_provider = self._get_ocr_provider()
            if ocr_provider:
                # Check if provider supports metadata extraction
                if hasattr(ocr_provider, 'extract_text_with_metadata'):
                    result = ocr_provider.extract_text_with_metadata(image_bytes)
                    # Store full result for logging
                    self._ocr_results[page_num] = result
                    text = result.text
                else:
                    text = ocr_provider.extract_text_sync(image_bytes)
                    # Store basic result
                    self._ocr_results[page_num] = {
                        'text': text,
                        'provider': ocr_provider.name,
                        'success': bool(text),
                    }

                if text and len(text.strip()) > 0:
                    # Cache the result
                    self._ocr_cache[page_num] = text
                    return text

            # Fallback to PyMuPDF's built-in OCR if provider fails
            ocr_pdf = pix.pdfocr_tobytes(language="eng", tessdata=None)
            ocr_doc = fitz.open("pdf", ocr_pdf)
            if len(ocr_doc) > 0:
                text = ocr_doc[0].get_text()
                ocr_doc.close()
                self._ocr_cache[page_num] = text
                return text
            ocr_doc.close()

        except Exception as e:
            print(f"OCR error on page {page_num + 1}: {e}")

        return None

    def get_ocr_results(self) -> Dict[int, Any]:
        """Get all OCR results with metadata for logging.

        Returns:
            Dict mapping page numbers (0-indexed) to OCR results
        """
        return self._ocr_results.copy()

    def needs_ocr(self, page_num: int) -> bool:
        """Check if a page needs OCR (has images but no text).

        Args:
            page_num: Page number (0-indexed)

        Returns:
            True if page likely needs OCR
        """
        page = self.get_page(page_num)
        text = page.get_text().strip()
        images = page.get_images()

        return len(text) < self.MIN_TEXT_THRESHOLD and len(images) > 0

    def get_page_blocks(self, page_num: int) -> List[Dict[str, Any]]:
        """Get text blocks with position information.

        Returns blocks in dict format from PyMuPDF which includes:
        - type: 0 for text, 1 for image
        - bbox: (x0, y0, x1, y1) bounding box
        - lines: list of text lines (for text blocks)
        - number: block number

        If the page has no text but has images, OCR is attempted.

        Args:
            page_num: Page number (0-indexed)

        Returns:
            List of block dictionaries with text and position data
        """
        page = self.get_page(page_num)
        blocks_dict = page.get_text("dict")
        blocks = blocks_dict.get("blocks", [])

        # Check if we have meaningful text blocks
        text_blocks = [b for b in blocks if b.get("type") == 0]
        total_text = sum(
            len(span.get("text", ""))
            for b in text_blocks
            for line in b.get("lines", [])
            for span in line.get("spans", [])
        )

        # If insufficient text, try OCR
        if total_text < self.MIN_TEXT_THRESHOLD and self.use_ocr:
            ocr_text = self._ocr_page(page_num)
            if ocr_text and len(ocr_text.strip()) >= self.MIN_TEXT_THRESHOLD:
                # Create synthetic blocks from OCR text
                return self._create_blocks_from_text(ocr_text, page)

        return blocks

    def _create_blocks_from_text(self, text: str, page: fitz.Page) -> List[Dict[str, Any]]:
        """Create synthetic block structures from plain text.

        Args:
            text: Plain text (e.g., from OCR)
            page: The page object for dimensions

        Returns:
            List of synthetic block dictionaries
        """
        rect = page.rect
        blocks = []

        # Split text into paragraphs
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        if not paragraphs:
            # If no paragraph breaks, split by single newlines
            paragraphs = [p.strip() for p in text.split("\n") if p.strip()]

        # Create a block for each paragraph
        y_offset = rect.y0
        block_height = (rect.height) / max(len(paragraphs), 1)

        for i, para in enumerate(paragraphs):
            y0 = y_offset + (i * block_height)
            y1 = y0 + block_height

            # Create block structure matching PyMuPDF format
            block = {
                "type": 0,  # Text block
                "bbox": [rect.x0, y0, rect.x1, y1],
                "number": i,
                "lines": [
                    {
                        "spans": [
                            {
                                "text": para,
                                "size": 12.0,  # Default font size
                                "font": "OCR",
                                "flags": 0,
                            }
                        ],
                        "bbox": [rect.x0, y0, rect.x1, y1],
                    }
                ],
            }
            blocks.append(block)

        return blocks

    def get_page_images(self, page_num: int) -> List[Dict[str, Any]]:
        """Get list of images on a page with metadata.

        Args:
            page_num: Page number (0-indexed)

        Returns:
            List of image dictionaries with xref, base_image data, and positions
        """
        page = self.get_page(page_num)
        image_list = page.get_images(full=True)

        images = []
        for img_index, img_info in enumerate(image_list):
            xref = img_info[0]
            base_image = self.doc.extract_image(xref)

            # Get image position on page
            img_rects = page.get_image_rects(xref)

            images.append({
                'xref': xref,
                'index': img_index,
                'base_image': base_image,
                'rectangles': img_rects,
                'page_num': page_num
            })

        return images

    def get_tables(self, page_num: int) -> List[Any]:
        """Extract tables from page.

        Note: This is a placeholder for basic table detection.
        Advanced table extraction could use pymupdf4llm or custom logic.

        Args:
            page_num: Page number (0-indexed)

        Returns:
            List of table data (currently empty - to be implemented)
        """
        # Table detection is complex and requires either:
        # 1. pymupdf4llm library
        # 2. Custom logic based on text block positions
        # 3. External table extraction libraries
        # For now, return empty list
        return []

    @staticmethod
    def _parse_pdf_date(date_str: Optional[str]) -> Optional[datetime]:
        """Parse PDF date format to datetime.

        PDF date format: D:YYYYMMDDHHmmSSOHH'mm

        Args:
            date_str: Date string from PDF metadata

        Returns:
            datetime object or None if parsing fails
        """
        if not date_str:
            return None

        try:
            # Remove 'D:' prefix if present
            if date_str.startswith('D:'):
                date_str = date_str[2:]

            # Parse at minimum YYYYMMDDHHmmSS (14 characters)
            if len(date_str) >= 14:
                date_str = date_str[:14]
                return datetime.strptime(date_str, '%Y%m%d%H%M%S')
        except (ValueError, AttributeError):
            pass

        return None

"""Data models for the rulebook processor using Pydantic."""

from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any, Literal
from datetime import datetime
from pathlib import Path
from enum import Enum
import json
import pickle


class ChunkType(str, Enum):
    """Types of content chunks in rulebooks."""

    TITLE = "title"
    SECTION_HEADER = "section_header"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    LIST_GROUP = "list_group"  # Grouped list items
    RULE = "rule"  # Numbered rule (e.g., "1.", "1.1", "Step 1:")
    RULE_WITH_CONTEXT = "rule_with_context"  # Rule with its header/examples
    EXAMPLE = "example"  # Example text
    TABLE = "table"
    FOOTER = "footer"
    HEADER = "header"
    UNKNOWN = "unknown"


class Position(BaseModel):
    """Position on a page (coordinates in points)."""

    x0: float = Field(..., description="Left x-coordinate")
    y0: float = Field(..., description="Top y-coordinate")
    x1: float = Field(..., description="Right x-coordinate")
    y1: float = Field(..., description="Bottom y-coordinate")

    @property
    def width(self) -> float:
        """Calculate width of the bounding box."""
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        """Calculate height of the bounding box."""
        return self.y1 - self.y0


class ImageMetadata(BaseModel):
    """Metadata for extracted images."""

    image_id: str = Field(..., description="Unique identifier for the image")
    file_path: str = Field(..., description="Path to saved image file")
    page_number: int = Field(..., ge=0, description="Page number (0-indexed)")
    position: Position = Field(..., description="Position on page")
    width: int = Field(..., gt=0, description="Image width in pixels")
    height: int = Field(..., gt=0, description="Image height in pixels")
    format: str = Field(..., description="Image format (PNG, JPEG, etc.)")
    size_bytes: int = Field(..., ge=0, description="File size in bytes")
    extraction_timestamp: datetime = Field(default_factory=datetime.utcnow)

    # Optional semantic metadata
    alt_text: Optional[str] = Field(None, description="Alternative text if available")
    is_diagram: bool = Field(False, description="Flag if identified as diagram")
    is_decorative: bool = Field(False, description="Flag if decorative only")


class TextChunk(BaseModel):
    """A chunk of text from the PDF."""

    chunk_id: str = Field(..., description="Unique identifier for the chunk")
    text: str = Field(..., min_length=1, description="The actual text content")
    page_number: int = Field(..., ge=0, description="Page number (0-indexed)")
    position: Position = Field(..., description="Position on page")
    chunk_type: ChunkType = Field(default=ChunkType.UNKNOWN)

    # Chunking metadata
    chunk_index: int = Field(..., ge=0, description="Index in the document")
    word_count: int = Field(0, ge=0, description="Number of words")
    char_count: int = Field(0, ge=0, description="Number of characters")

    # Contextual information
    font_info: Optional[Dict[str, Any]] = Field(None, description="Font metadata")
    nearby_images: List[str] = Field(default_factory=list, description="Image IDs on same page")
    section_title: Optional[str] = Field(None, description="Section this belongs to")

    @field_validator('word_count', mode='before')
    @classmethod
    def calculate_word_count(cls, v: int, info) -> int:
        """Calculate word count from text if not provided."""
        if v == 0 and 'text' in info.data:
            return len(info.data['text'].split())
        return v

    @field_validator('char_count', mode='before')
    @classmethod
    def calculate_char_count(cls, v: int, info) -> int:
        """Calculate character count from text if not provided."""
        if v == 0 and 'text' in info.data:
            return len(info.data['text'])
        return v


class TableData(BaseModel):
    """Structured table data."""

    table_id: str = Field(..., description="Unique identifier for the table")
    page_number: int = Field(..., ge=0)
    position: Position
    rows: int = Field(..., gt=0)
    columns: int = Field(..., gt=0)

    # Table content - multiple representations
    raw_text: str = Field(..., description="Raw text representation")
    structured_data: Optional[List[List[str]]] = Field(None, description="2D array of cells")
    headers: Optional[List[str]] = Field(None, description="Column headers if detected")

    # Context
    caption: Optional[str] = Field(None, description="Table caption if present")
    section_title: Optional[str] = Field(None)


class DocumentMetadata(BaseModel):
    """Metadata about the processed PDF document."""

    filename: str = Field(..., description="Original PDF filename")
    file_path: str = Field(..., description="Path to source PDF")
    total_pages: int = Field(..., gt=0)
    processing_timestamp: datetime = Field(default_factory=datetime.utcnow)

    # PDF metadata
    title: Optional[str] = None
    author: Optional[str] = None
    subject: Optional[str] = None
    creator: Optional[str] = None
    producer: Optional[str] = None
    creation_date: Optional[datetime] = None

    # Processing stats
    total_text_chunks: int = 0
    total_images: int = 0
    total_tables: int = 0
    total_words: int = 0
    processing_time_seconds: float = 0.0


class ProcessedDocument(BaseModel):
    """Complete processed document with all extracted data."""

    metadata: DocumentMetadata
    text_chunks: List[TextChunk] = Field(default_factory=list)
    images: List[ImageMetadata] = Field(default_factory=list)
    tables: List[TableData] = Field(default_factory=list)

    # Optional full-text index for search
    page_text_map: Dict[int, str] = Field(
        default_factory=dict,
        description="Raw text by page number"
    )

    # OCR results for logging (page_num -> OCR result dict)
    ocr_results: Dict[int, Any] = Field(
        default_factory=dict,
        description="OCR results with metadata by page number"
    )

    def to_json_file(self, output_path: Path) -> None:
        """Export to JSON file.

        Args:
            output_path: Path where JSON file should be saved
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(self.model_dump_json(indent=2))

    def to_pickle_file(self, output_path: Path) -> None:
        """Export to pickle file for faster loading.

        Args:
            output_path: Path where pickle file should be saved
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'wb') as f:
            pickle.dump(self, f)

    @classmethod
    def from_json_file(cls, input_path: Path) -> "ProcessedDocument":
        """Load from JSON file.

        Args:
            input_path: Path to JSON file

        Returns:
            ProcessedDocument instance
        """
        with open(input_path, 'r', encoding='utf-8') as f:
            return cls.model_validate_json(f.read())

    @classmethod
    def from_pickle_file(cls, input_path: Path) -> "ProcessedDocument":
        """Load from pickle file.

        Args:
            input_path: Path to pickle file

        Returns:
            ProcessedDocument instance
        """
        with open(input_path, 'rb') as f:
            return pickle.load(f)

    def get_chunks_by_page(self, page_number: int) -> List[TextChunk]:
        """Get all text chunks for a specific page.

        Args:
            page_number: Page number (0-indexed)

        Returns:
            List of text chunks on that page
        """
        return [chunk for chunk in self.text_chunks if chunk.page_number == page_number]

    def get_images_by_page(self, page_number: int) -> List[ImageMetadata]:
        """Get all images for a specific page.

        Args:
            page_number: Page number (0-indexed)

        Returns:
            List of images on that page
        """
        return [img for img in self.images if img.page_number == page_number]

    def search_chunks(self, query: str, case_sensitive: bool = False) -> List[TextChunk]:
        """Search for text chunks containing a query string.

        Args:
            query: Search query
            case_sensitive: Whether to perform case-sensitive search

        Returns:
            List of matching text chunks
        """
        if not case_sensitive:
            query = query.lower()
            return [
                chunk for chunk in self.text_chunks
                if query in chunk.text.lower()
            ]
        else:
            return [
                chunk for chunk in self.text_chunks
                if query in chunk.text
            ]

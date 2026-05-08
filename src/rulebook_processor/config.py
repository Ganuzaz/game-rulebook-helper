"""Configuration management for the rulebook processor."""

from pydantic import BaseModel, Field, field_validator
from pathlib import Path
from typing import Literal, Optional
import yaml


class ChunkingConfig(BaseModel):
    """Configuration for text chunking."""

    strategy: Literal["semantic", "fixed_size", "page_based", "hybrid", "rulebook"] = Field(
        default="hybrid",
        description="Chunking strategy to use"
    )

    # For fixed_size strategy
    chunk_size: int = Field(
        default=512,
        gt=0,
        description="Target chunk size in characters"
    )
    chunk_overlap: int = Field(
        default=50,
        ge=0,
        description="Overlap between chunks in characters"
    )

    # For semantic strategy
    respect_paragraphs: bool = Field(
        default=True,
        description="Don't split paragraphs"
    )
    respect_sections: bool = Field(
        default=True,
        description="Keep sections together if possible"
    )
    max_chunk_size: int = Field(
        default=1000,
        gt=0,
        description="Maximum chunk size for semantic chunking"
    )
    min_chunk_size: int = Field(
        default=100,
        gt=0,
        description="Minimum chunk size to avoid tiny chunks"
    )

    # Section detection
    detect_headers: bool = Field(
        default=True,
        description="Detect section headers by font size"
    )
    header_font_threshold: float = Field(
        default=1.2,
        description="Font size multiplier for detecting headers"
    )

    # Rulebook-specific settings
    group_lists: bool = Field(
        default=True,
        description="Group consecutive list items into single chunks"
    )
    attach_headers: bool = Field(
        default=True,
        description="Attach section headers to their following content"
    )
    detect_rules: bool = Field(
        default=True,
        description="Detect numbered rules (e.g., '1.', 'Step 1:', 'Rule:')"
    )
    detect_examples: bool = Field(
        default=True,
        description="Detect example text (e.g., 'Example:', 'For example,')"
    )
    max_list_items: int = Field(
        default=10,
        gt=0,
        description="Maximum list items to group together"
    )

    @field_validator('min_chunk_size')
    @classmethod
    def validate_min_chunk_size(cls, v: int, info) -> int:
        """Ensure min_chunk_size is less than max_chunk_size."""
        if 'max_chunk_size' in info.data and v >= info.data['max_chunk_size']:
            raise ValueError("min_chunk_size must be less than max_chunk_size")
        return v


class OCRConfig(BaseModel):
    """Configuration for OCR (Optical Character Recognition)."""

    enabled: bool = Field(
        default=True,
        description="Enable OCR for image-based pages"
    )
    provider: Literal["tesseract", "claude-vision"] = Field(
        default="tesseract",
        description="OCR provider: 'tesseract' (free, runs locally) or 'claude-vision' (better quality, costs API credits)"
    )
    preprocess: bool = Field(
        default=True,
        description="Apply image preprocessing to improve OCR quality"
    )
    min_text_threshold: int = Field(
        default=50,
        description="Minimum characters to consider a page as having text (below this triggers OCR)"
    )
    zoom: float = Field(
        default=2.0,
        ge=1.0,
        le=4.0,
        description="Zoom factor for page rendering (higher = better quality, slower)"
    )


class ImageConfig(BaseModel):
    """Configuration for image extraction."""

    extract_images: bool = Field(
        default=True,
        description="Whether to extract images"
    )
    output_dir: Path = Field(
        default=Path("output/images"),
        description="Directory to save extracted images"
    )
    image_format: Literal["png", "jpeg"] = Field(
        default="png",
        description="Format for saving images"
    )
    jpeg_quality: int = Field(
        default=95,
        ge=1,
        le=100,
        description="JPEG quality (1-100, only used if format is jpeg)"
    )

    # Size filters
    min_width: int = Field(
        default=50,
        gt=0,
        description="Minimum image width to extract"
    )
    min_height: int = Field(
        default=50,
        gt=0,
        description="Minimum image height to extract"
    )

    # DPI for rendering
    dpi: int = Field(
        default=150,
        gt=0,
        description="DPI for image extraction"
    )

    # Detection flags
    detect_diagrams: bool = Field(
        default=False,
        description="Attempt to classify diagrams"
    )
    detect_decorative: bool = Field(
        default=False,
        description="Attempt to detect decorative images"
    )


class OutputConfig(BaseModel):
    """Configuration for output files."""

    output_dir: Path = Field(
        default=Path("output/processed"),
        description="Directory for processed output files"
    )
    save_json: bool = Field(
        default=True,
        description="Save output as JSON"
    )
    save_pickle: bool = Field(
        default=False,
        description="Save output as pickle file"
    )
    pretty_print: bool = Field(
        default=True,
        description="Pretty print JSON output"
    )

    # Naming
    use_timestamp: bool = Field(
        default=True,
        description="Include timestamp in output filename"
    )


class ProcessingConfig(BaseModel):
    """Main configuration object for the rulebook processor."""

    chunking: ChunkingConfig = Field(
        default_factory=ChunkingConfig,
        description="Text chunking configuration"
    )
    images: ImageConfig = Field(
        default_factory=ImageConfig,
        description="Image extraction configuration"
    )
    ocr: OCRConfig = Field(
        default_factory=OCRConfig,
        description="OCR configuration for image-based pages"
    )
    output: OutputConfig = Field(
        default_factory=OutputConfig,
        description="Output configuration"
    )

    # Processing options
    extract_tables: bool = Field(
        default=True,
        description="Extract table data"
    )
    preserve_formatting: bool = Field(
        default=False,
        description="Preserve text formatting info"
    )

    @classmethod
    def from_yaml(cls, yaml_path: Path) -> "ProcessingConfig":
        """Load configuration from YAML file.

        Args:
            yaml_path: Path to YAML configuration file

        Returns:
            ProcessingConfig object

        Raises:
            FileNotFoundError: If YAML file doesn't exist
            ValueError: If YAML is invalid
        """
        yaml_path = Path(yaml_path)
        if not yaml_path.exists():
            raise FileNotFoundError(f"Config file not found: {yaml_path}")

        with open(yaml_path, 'r') as f:
            config_dict = yaml.safe_load(f)

        return cls(**config_dict)

    def to_yaml(self, yaml_path: Path) -> None:
        """Save configuration to YAML file.

        Args:
            yaml_path: Path where YAML file should be saved
        """
        yaml_path = Path(yaml_path)
        yaml_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert to dict and handle Path objects
        config_dict = self.model_dump()

        # Convert Path objects to strings for YAML serialization
        def convert_paths(obj):
            if isinstance(obj, dict):
                return {k: convert_paths(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_paths(item) for item in obj]
            elif isinstance(obj, Path):
                return str(obj)
            return obj

        config_dict = convert_paths(config_dict)

        with open(yaml_path, 'w') as f:
            yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False)

    @classmethod
    def get_default(cls) -> "ProcessingConfig":
        """Get default configuration.

        Returns:
            ProcessingConfig with default settings
        """
        return cls()

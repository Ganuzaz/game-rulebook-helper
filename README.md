# Rulebook Processor

A Python library for processing board game rulebook PDFs, extracting text, images, and tables into structured data ready for vector database insertion.

## Features

- **Fast PDF Processing**: Built on PyMuPDF (fitz) for efficient PDF reading
- **Smart Text Chunking**: Multiple strategies including hybrid approach optimized for rulebooks
- **Image Extraction**: Save images with detailed metadata (position, dimensions, page number)
- **Table Detection**: Extract structured table data (basic implementation)
- **Flexible Output**: Export to JSON and/or Pickle formats
- **Configurable Pipeline**: YAML-based configuration for all processing options
- **Rich Metadata**: Preserve document structure, font information, and spatial relationships

## Installation

### Prerequisites

- Python 3.9 or higher
- pip

### Install Dependencies

```bash
pip install -e .
```

For development dependencies:

```bash
pip install -e ".[dev]"
```

## Quick Start

### Basic Usage

```python
from pathlib import Path
from rulebook_processor import RulebookProcessor

# Create processor with default configuration
processor = RulebookProcessor()

# Process a PDF and save output
pdf_path = Path("path/to/your/rulebook.pdf")
output_path = processor.process_and_save(pdf_path)

print(f"Processed! Output saved to: {output_path}")
```

### Loading and Analyzing Output

```python
from rulebook_processor.models import ProcessedDocument

# Load processed document
doc = ProcessedDocument.from_json_file("output/processed/rulebook.json")

# Access metadata
print(f"Pages: {doc.metadata.total_pages}")
print(f"Chunks: {len(doc.text_chunks)}")
print(f"Images: {len(doc.images)}")

# Search chunks
setup_chunks = doc.search_chunks("setup")
for chunk in setup_chunks:
    print(f"Page {chunk.page_number}: {chunk.text[:100]}...")
```

### Custom Configuration

```python
from rulebook_processor import RulebookProcessor, ProcessingConfig
from rulebook_processor.config import ChunkingConfig, ImageConfig

config = ProcessingConfig(
    chunking=ChunkingConfig(
        strategy="hybrid",
        max_chunk_size=1000,
        min_chunk_size=100
    ),
    images=ImageConfig(
        image_format="png",
        min_width=100,
        min_height=100
    )
)

processor = RulebookProcessor(config)
```

### Using YAML Configuration

```python
from rulebook_processor import RulebookProcessor, ProcessingConfig

# Load config from YAML file
config = ProcessingConfig.from_yaml("config/default_config.yaml")
processor = RulebookProcessor(config)
```

## Project Structure

```
pyplayground/
├── src/rulebook_processor/
│   ├── models.py           # Pydantic data models
│   ├── pdf_reader.py       # PyMuPDF wrapper
│   ├── text_chunker.py     # Text chunking strategies
│   ├── image_extractor.py  # Image extraction
│   ├── processor.py        # Main orchestrator
│   └── config.py           # Configuration management
├── examples/
│   └── basic_usage.py      # Usage examples
├── tests/                  # Unit tests
├── config/
│   └── default_config.yaml # Default configuration
└── output/
    ├── images/             # Extracted images
    └── processed/          # JSON/Pickle output
```

## Configuration Options

### Chunking Strategies

1. **Hybrid** (Recommended for rulebooks)
   - Respects semantic structure (sections, paragraphs)
   - Enforces size constraints for optimal embeddings
   - Splits intelligently at sentence boundaries

2. **Semantic**
   - Chunks by document structure
   - Detects headers, paragraphs, lists

3. **Fixed Size**
   - Fixed character count with overlap
   - Consistent chunk sizes

4. **Page Based**
   - One chunk per page
   - Simple but less granular

### Default Configuration

See `config/default_config.yaml` for all available options:

```yaml
chunking:
  strategy: hybrid
  max_chunk_size: 1000
  min_chunk_size: 100

images:
  extract_images: true
  image_format: png
  min_width: 50
  min_height: 50

output:
  save_json: true
  save_pickle: false
  use_timestamp: true
```

## Output Format

### JSON Structure

```json
{
  "metadata": {
    "filename": "rulebook.pdf",
    "total_pages": 16,
    "total_text_chunks": 124,
    "total_images": 18,
    "processing_time_seconds": 2.34
  },
  "text_chunks": [
    {
      "chunk_id": "chunk_p0_0_a3f5b7c2",
      "text": "Setup: Each player receives...",
      "page_number": 0,
      "chunk_type": "paragraph",
      "word_count": 45,
      "nearby_images": ["p0_i0_1a2b3c4d"]
    }
  ],
  "images": [
    {
      "image_id": "p0_i0_1a2b3c4d",
      "file_path": "/path/to/img_p0_i0_1a2b3c4d.png",
      "page_number": 0,
      "width": 800,
      "height": 600
    }
  ]
}
```

## Data Models

### ProcessedDocument
- Complete container for all extracted data
- Includes metadata, text chunks, images, and tables

### TextChunk
- Text content with position and metadata
- Chunk type classification (paragraph, header, list)
- Links to nearby images
- Section context

### ImageMetadata
- Image file path and dimensions
- Position on page
- Optional classification (diagram, decorative)

### DocumentMetadata
- PDF-level information
- Processing statistics
- Original PDF metadata (author, title, etc.)

## Examples

See `examples/basic_usage.py` for complete examples:

```bash
python examples/basic_usage.py
```

Examples include:
- Basic processing with defaults
- Custom configuration
- Analyzing output
- Loading from YAML config

## Testing

Run the test suite:

```bash
pytest tests/
```

Run specific tests:

```bash
pytest tests/test_processor.py -v
```

## Development

### Code Formatting

```bash
black src/ tests/
```

### Linting

```bash
ruff check src/ tests/
```

### Type Checking

```bash
mypy src/
```

## Use Cases

This library is designed for:

- **Board Game Rulebooks**: Extract rules, diagrams, and examples
- **Vector Database Preparation**: Generate properly sized chunks for embeddings
- **RAG Applications**: Prepare documents for retrieval-augmented generation
- **Document Analysis**: Structured extraction of PDF content

## Future Extensions

Potential enhancements (not in current scope):

- Vector database integration (ChromaDB, Pinecone, Weaviate)
- Embedding generation (OpenAI, sentence-transformers)
- Advanced table parsing
- OCR for scanned PDFs
- Multi-language support
- CLI tool for batch processing

## Requirements

- PyMuPDF >= 1.23.0
- Pydantic >= 2.0.0
- Pillow >= 10.0.0
- PyYAML >= 6.0

## License

MIT License

## Contributing

Contributions are welcome! Please feel free to submit pull requests or open issues.

## Support

For issues or questions, please open an issue on the GitHub repository.

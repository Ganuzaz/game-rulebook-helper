# Quick Start Guide

## What Was Created

A complete Python project for processing board game rulebook PDFs into structured data ready for vector database insertion.

## Project Status

✓ **Complete and Ready to Use**

All components have been implemented and tested:
- Data models with Pydantic validation
- PDF reading with PyMuPDF
- Smart text chunking with hybrid strategy
- Image extraction with metadata
- Configuration management with YAML support
- Example scripts and documentation

## Getting Started

### 1. Activate Virtual Environment

```bash
source venv/bin/activate
```

### 2. Test with Your PDF

Add a board game rulebook PDF to the `examples/sample_rulebooks/` directory, then:

```python
from pathlib import Path
from rulebook_processor import RulebookProcessor

# Process your PDF
processor = RulebookProcessor()
pdf_path = Path("examples/sample_rulebooks/your_rulebook.pdf")
output_path = processor.process_and_save(pdf_path)

print(f"Done! Output: {output_path}")
```

### 3. Analyze the Output

```python
from rulebook_processor.models import ProcessedDocument

# Load the processed data
doc = ProcessedDocument.from_json_file("output/processed/your_rulebook.json")

# Explore the data
print(f"Pages: {doc.metadata.total_pages}")
print(f"Text chunks: {len(doc.text_chunks)}")
print(f"Images: {len(doc.images)}")

# Search for content
setup_chunks = doc.search_chunks("setup")
for chunk in setup_chunks[:3]:
    print(f"Page {chunk.page_number + 1}: {chunk.text}")
```

## What Gets Extracted

### Text Chunks
- Text content split into optimal sizes for vector embeddings
- Page numbers and positions preserved
- Chunk types (header, paragraph, list item)
- Links to nearby images
- Section context

### Images
- Saved to `output/images/` as PNG files
- Metadata includes:
  - Position on page
  - Dimensions (width x height)
  - Page number
  - Unique ID for linking to text

### Metadata
- Document information (title, author, pages)
- Processing statistics
- Page-by-page text map

## Configuration

Edit `config/default_config.yaml` to customize:

```yaml
chunking:
  strategy: hybrid        # hybrid, semantic, fixed_size, or page_based
  max_chunk_size: 1000   # Maximum characters per chunk
  min_chunk_size: 100    # Minimum characters per chunk

images:
  extract_images: true
  image_format: png      # png or jpeg
  min_width: 50         # Filter out small images
  min_height: 50

output:
  save_json: true       # Save as JSON
  save_pickle: false    # Also save as pickle?
  use_timestamp: true   # Add timestamp to filename
```

## Example Scripts

Run the examples:

```bash
# Verify installation
python examples/verify_installation.py

# See usage examples (edit to uncomment the ones you want)
python examples/basic_usage.py
```

## Project Structure

```
pyplayground/
├── src/rulebook_processor/    # Main package
│   ├── models.py              # Data models
│   ├── pdf_reader.py          # PDF reading
│   ├── text_chunker.py        # Text chunking
│   ├── image_extractor.py     # Image extraction
│   ├── processor.py           # Main orchestrator
│   └── config.py              # Configuration
├── examples/                   # Example scripts
├── config/                     # Configuration files
├── output/                     # Output directory
│   ├── images/                # Extracted images
│   └── processed/             # JSON/Pickle files
├── venv/                      # Virtual environment
└── README.md                  # Full documentation
```

## Next Steps

1. **Test with a Real PDF**: Add a board game rulebook PDF and process it
2. **Customize Settings**: Adjust configuration for your needs
3. **Integrate with Vector DB**: Use the structured output with ChromaDB, Pinecone, etc.
4. **Generate Embeddings**: Add embedding generation for the text chunks
5. **Build RAG Application**: Use the chunked data for retrieval-augmented generation

## Output Format

The processor generates JSON files like this:

```json
{
  "metadata": {
    "filename": "catan_rules.pdf",
    "total_pages": 16,
    "total_text_chunks": 124,
    "total_images": 18
  },
  "text_chunks": [
    {
      "chunk_id": "chunk_p0_0_abc123",
      "text": "Setup: Each player receives 2 settlements...",
      "page_number": 0,
      "chunk_type": "paragraph",
      "nearby_images": ["p0_i0_def456"]
    }
  ],
  "images": [
    {
      "image_id": "p0_i0_def456",
      "file_path": "/path/to/output/images/img_p0_i0_def456.png",
      "page_number": 0,
      "width": 800,
      "height": 600
    }
  ]
}
```

## Why Hybrid Chunking?

The hybrid strategy (default) is optimized for board game rulebooks:

- **Respects Structure**: Keeps sections, headers, and paragraphs together
- **Enforces Limits**: Ensures chunks are sized for vector embeddings (100-1000 chars)
- **Smart Splitting**: Breaks large sections at sentence boundaries
- **Preserves Context**: Links chunks to section headers and nearby images

## Tips for Best Results

1. **Use High-Quality PDFs**: Text-based PDFs work better than scanned images
2. **Adjust Chunk Sizes**: Tune `max_chunk_size` based on your embedding model
3. **Filter Images**: Set `min_width` and `min_height` to skip decorative images
4. **Experiment with Strategies**: Try different chunking strategies for your use case
5. **Check the Output**: Review the JSON to ensure quality before vector DB insertion

## Need Help?

- Read the full documentation in `README.md`
- Check examples in `examples/basic_usage.py`
- Review the plan file: `~/.claude/plans/cosmic-whistling-origami.md`

## Deactivate Virtual Environment

When you're done:

```bash
deactivate
```

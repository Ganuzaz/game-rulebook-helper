"""Basic usage examples for the rulebook processor."""

from pathlib import Path
import sys

# Add src to path for running directly
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from rulebook_processor import RulebookProcessor, ProcessingConfig
from rulebook_processor.config import ChunkingConfig, ImageConfig, OutputConfig
from rulebook_processor.models import ProcessedDocument


def basic_example():
    """Simple usage example with default configuration."""
    print("=" * 60)
    print("Example 1: Basic Usage with Default Configuration")
    print("=" * 60)

    # Use default configuration
    processor = RulebookProcessor()

    # Process a PDF (replace with your PDF path)
    pdf_path = Path("examples/sample_rulebooks/your_rulebook.pdf")

    if not pdf_path.exists():
        print(f"\nNote: Sample PDF not found at {pdf_path}")
        print("Please add a PDF file to test the processor.\n")
        return

    # Process and save
    output_path = processor.process_and_save(pdf_path)
    print(f"\n✓ Processing complete! Output saved to: {output_path}\n")


def custom_config_example():
    """Example with custom configuration."""
    print("=" * 60)
    print("Example 2: Custom Configuration")
    print("=" * 60)

    # Create custom configuration
    config = ProcessingConfig(
        chunking=ChunkingConfig(
            strategy="hybrid",
            chunk_size=512,
            chunk_overlap=50,
            respect_paragraphs=True,
            max_chunk_size=1000,
            min_chunk_size=100
        ),
        images=ImageConfig(
            extract_images=True,
            output_dir=Path("output/images"),
            image_format="png",
            min_width=100,
            min_height=100,
            dpi=150
        ),
        output=OutputConfig(
            output_dir=Path("output/processed"),
            save_json=True,
            save_pickle=True,
            use_timestamp=True
        ),
        extract_tables=True
    )

    processor = RulebookProcessor(config)

    # Process PDF
    pdf_path = Path("examples/sample_rulebooks/your_rulebook.pdf")

    if not pdf_path.exists():
        print(f"\nNote: Sample PDF not found at {pdf_path}")
        print("Please add a PDF file to test the processor.\n")
        return

    output_path = processor.process_and_save(pdf_path)
    print(f"\n✓ Processing complete! Output saved to: {output_path}\n")


def analyze_output_example():
    """Example of loading and analyzing processed output."""
    print("=" * 60)
    print("Example 3: Analyzing Processed Output")
    print("=" * 60)

    # Find the most recent JSON output
    output_dir = Path("output/processed")

    if not output_dir.exists():
        print(f"\nNote: Output directory not found at {output_dir}")
        print("Please run basic_example() or custom_config_example() first.\n")
        return

    json_files = list(output_dir.glob("*.json"))

    if not json_files:
        print(f"\nNote: No JSON files found in {output_dir}")
        print("Please run basic_example() or custom_config_example() first.\n")
        return

    # Load the most recent file
    latest_file = max(json_files, key=lambda p: p.stat().st_mtime)
    print(f"\nLoading: {latest_file}")

    doc = ProcessedDocument.from_json_file(latest_file)

    # Analyze content
    print(f"\n{'='*60}")
    print("Document Statistics")
    print(f"{'='*60}")
    print(f"Filename:        {doc.metadata.filename}")
    print(f"Pages:           {doc.metadata.total_pages}")
    print(f"Text Chunks:     {doc.metadata.total_text_chunks}")
    print(f"Images:          {doc.metadata.total_images}")
    print(f"Tables:          {doc.metadata.total_tables}")
    print(f"Total Words:     {doc.metadata.total_words}")
    print(f"Processing Time: {doc.metadata.processing_time_seconds:.2f}s")

    # Examine first few chunks
    print(f"\n{'='*60}")
    print("First 3 Text Chunks")
    print(f"{'='*60}")
    for i, chunk in enumerate(doc.text_chunks[:3], 1):
        print(f"\n{i}. [{chunk.chunk_type.value}] Page {chunk.page_number + 1}")
        print(f"   {chunk.text[:150]}..." if len(chunk.text) > 150 else f"   {chunk.text}")

    # Examine images
    if doc.images:
        print(f"\n{'='*60}")
        print("Extracted Images")
        print(f"{'='*60}")
        for i, img in enumerate(doc.images[:5], 1):
            print(f"{i}. {img.image_id}")
            print(f"   Size: {img.width}x{img.height} pixels")
            print(f"   Page: {img.page_number + 1}")
            print(f"   Path: {img.file_path}")

    # Search for specific content
    search_term = "setup"
    print(f"\n{'='*60}")
    print(f"Chunks Mentioning '{search_term}'")
    print(f"{'='*60}")
    matching_chunks = doc.search_chunks(search_term)
    print(f"Found {len(matching_chunks)} matching chunks\n")

    for i, chunk in enumerate(matching_chunks[:3], 1):
        print(f"{i}. Page {chunk.page_number + 1}")
        print(f"   {chunk.text[:120]}..." if len(chunk.text) > 120 else f"   {chunk.text}")
        print()


def yaml_config_example():
    """Example using YAML configuration file."""
    print("=" * 60)
    print("Example 4: Loading Configuration from YAML")
    print("=" * 60)

    config_path = Path("config/default_config.yaml")

    if not config_path.exists():
        print(f"\nNote: Config file not found at {config_path}")
        return

    # Load configuration from YAML
    config = ProcessingConfig.from_yaml(config_path)
    print(f"\n✓ Loaded configuration from {config_path}")

    # Create processor with loaded config
    processor = RulebookProcessor(config)

    # Process PDF
    pdf_path = Path("examples/sample_rulebooks/your_rulebook.pdf")

    if not pdf_path.exists():
        print(f"\nNote: Sample PDF not found at {pdf_path}")
        print("Please add a PDF file to test the processor.\n")
        return

    output_path = processor.process_and_save(pdf_path)
    print(f"\n✓ Processing complete! Output saved to: {output_path}\n")


if __name__ == "__main__":
    print("\nRulebook Processor - Usage Examples")
    print("=" * 60)

    # Run examples
    # Uncomment the examples you want to run:

    # basic_example()
    # custom_config_example()
    analyze_output_example()
    # yaml_config_example()

    print("\nDone!")

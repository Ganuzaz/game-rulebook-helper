"""Verification script to test the installation."""

import sys
from pathlib import Path

# Add src to path for running directly
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def verify_imports():
    """Verify all modules can be imported."""
    print("Testing imports...")

    try:
        from rulebook_processor import RulebookProcessor, ProcessedDocument, ProcessingConfig
        print("✓ Main exports imported successfully")

        from rulebook_processor.models import TextChunk, ImageMetadata, ChunkType
        print("✓ Data models imported successfully")

        from rulebook_processor.pdf_reader import PDFReader
        print("✓ PDF reader imported successfully")

        from rulebook_processor.text_chunker import TextChunker
        print("✓ Text chunker imported successfully")

        from rulebook_processor.image_extractor import ImageExtractor
        print("✓ Image extractor imported successfully")

        from rulebook_processor.config import ChunkingConfig, ImageConfig, OutputConfig
        print("✓ Config classes imported successfully")

        return True

    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False


def verify_configuration():
    """Verify configuration can be created."""
    print("\nTesting configuration...")

    try:
        from rulebook_processor import ProcessingConfig
        from rulebook_processor.config import ChunkingConfig, ImageConfig

        # Test default config
        config = ProcessingConfig()
        print("✓ Default configuration created")

        # Test custom config
        config = ProcessingConfig(
            chunking=ChunkingConfig(strategy="hybrid"),
            images=ImageConfig(image_format="png")
        )
        print("✓ Custom configuration created")

        # Test YAML config (if file exists)
        yaml_path = Path("config/default_config.yaml")
        if yaml_path.exists():
            config = ProcessingConfig.from_yaml(yaml_path)
            print("✓ YAML configuration loaded")

        return True

    except Exception as e:
        print(f"✗ Configuration error: {e}")
        return False


def verify_processor():
    """Verify processor can be instantiated."""
    print("\nTesting processor...")

    try:
        from rulebook_processor import RulebookProcessor

        processor = RulebookProcessor()
        print("✓ Processor created with default config")

        from rulebook_processor import ProcessingConfig
        config = ProcessingConfig()
        processor = RulebookProcessor(config)
        print("✓ Processor created with custom config")

        return True

    except Exception as e:
        print(f"✗ Processor error: {e}")
        return False


def main():
    """Run all verification tests."""
    print("=" * 60)
    print("Rulebook Processor - Installation Verification")
    print("=" * 60)

    results = []

    results.append(("Imports", verify_imports()))
    results.append(("Configuration", verify_configuration()))
    results.append(("Processor", verify_processor()))

    print("\n" + "=" * 60)
    print("Verification Summary")
    print("=" * 60)

    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{name:20s} {status}")
        if not passed:
            all_passed = False

    print("=" * 60)

    if all_passed:
        print("\n✓ All verifications passed!")
        print("\nYou can now use the processor:")
        print("  1. Add a PDF to examples/sample_rulebooks/")
        print("  2. Run: python examples/basic_usage.py")
        print("  3. Check output/ directory for results")
    else:
        print("\n✗ Some verifications failed. Please check the errors above.")

    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

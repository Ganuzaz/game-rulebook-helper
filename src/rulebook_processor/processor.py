"""Main processor for board game rulebook PDFs."""

from pathlib import Path
from typing import Optional
from datetime import datetime
import time

from .pdf_reader import PDFReader
from .text_chunker import TextChunker
from .image_extractor import ImageExtractor
from .models import ProcessedDocument, TextChunk, ImageMetadata
from .config import ProcessingConfig


class RulebookProcessor:
    """Main processor for board game rulebook PDFs."""

    def __init__(self, config: Optional[ProcessingConfig] = None):
        """Initialize the rulebook processor.

        Args:
            config: ProcessingConfig object. If None, uses default configuration.
        """
        self.config = config or ProcessingConfig()
        self.text_chunker = TextChunker(self.config.chunking)
        self.image_extractor = ImageExtractor(self.config.images)

    def process(self, pdf_path: Path) -> ProcessedDocument:
        """Process a PDF file and extract structured data.

        This is the main processing pipeline that:
        1. Extracts document metadata
        2. Processes each page for text blocks and images
        3. Chunks text using configured strategy
        4. Links images to nearby text chunks
        5. Returns structured ProcessedDocument

        Args:
            pdf_path: Path to the PDF file to process

        Returns:
            ProcessedDocument with all extracted data

        Raises:
            FileNotFoundError: If PDF file doesn't exist
        """
        pdf_path = Path(pdf_path)
        start_time = time.time()

        print(f"Processing: {pdf_path.name}")

        with PDFReader(pdf_path, ocr_config=self.config.ocr) as reader:
            # Extract metadata
            print("  Extracting metadata...")
            metadata = reader.get_metadata()

            # Process each page
            print(f"  Processing {metadata.total_pages} pages...")
            all_page_blocks = []
            all_images = []
            all_tables = []
            page_text_map = {}

            for page_num in range(metadata.total_pages):
                print(f"    Page {page_num + 1}/{metadata.total_pages}", end='\r')

                # Get page
                page = reader.get_page(page_num)

                # Extract text blocks
                blocks = reader.get_page_blocks(page_num)
                all_page_blocks.append({
                    'page_num': page_num,
                    'blocks': blocks
                })

                # Store raw page text
                page_text_map[page_num] = reader.get_page_text(page_num)

                # Extract images
                images = self.image_extractor.extract_images_from_page(
                    page=page,
                    page_num=page_num,
                    doc=reader.doc
                )
                all_images.extend(images)

                # Extract tables (if configured)
                if self.config.extract_tables:
                    tables = reader.get_tables(page_num)
                    all_tables.extend(tables)

            print()  # New line after page processing

            # Chunk text
            print("  Chunking text...")
            text_chunks = self.text_chunker.chunk_document(all_page_blocks)

            # Link nearby images to chunks
            print("  Linking images to text chunks...")
            self._link_images_to_chunks(text_chunks, all_images)

            # Capture OCR results for logging
            ocr_results = reader.get_ocr_results()

            # Update metadata with stats
            processing_time = time.time() - start_time
            metadata.total_text_chunks = len(text_chunks)
            metadata.total_images = len(all_images)
            metadata.total_tables = len(all_tables)
            metadata.total_words = sum(chunk.word_count for chunk in text_chunks)
            metadata.processing_time_seconds = processing_time

            # Create processed document
            processed_doc = ProcessedDocument(
                metadata=metadata,
                text_chunks=text_chunks,
                images=all_images,
                tables=all_tables,
                page_text_map=page_text_map,
                ocr_results=self._serialize_ocr_results(ocr_results),
            )

            print(f"  Complete! ({processing_time:.2f}s)")
            print(f"    - {len(text_chunks)} text chunks")
            print(f"    - {len(all_images)} images")
            print(f"    - {len(all_tables)} tables")

            return processed_doc

    def process_and_save(
        self,
        pdf_path: Path,
        output_name: Optional[str] = None
    ) -> Path:
        """Process PDF and save output to configured format(s).

        Args:
            pdf_path: Path to the PDF file
            output_name: Optional custom output filename (without extension).
                        If None, uses the PDF filename.

        Returns:
            Path to the primary saved output file (JSON if enabled, else pickle)

        Raises:
            FileNotFoundError: If PDF file doesn't exist
            ValueError: If neither JSON nor pickle output is enabled
        """
        # Process document
        processed_doc = self.process(pdf_path)

        # Determine output filename
        if output_name is None:
            output_name = Path(pdf_path).stem

        if self.config.output.use_timestamp:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_name = f"{output_name}_{timestamp}"

        # Ensure output directory exists
        self.config.output.output_dir.mkdir(parents=True, exist_ok=True)

        # Save in configured formats
        output_paths = []

        if self.config.output.save_json:
            json_path = self.config.output.output_dir / f"{output_name}.json"
            processed_doc.to_json_file(json_path)
            output_paths.append(json_path)
            print(f"  Saved JSON: {json_path}")

        if self.config.output.save_pickle:
            pickle_path = self.config.output.output_dir / f"{output_name}.pkl"
            processed_doc.to_pickle_file(pickle_path)
            output_paths.append(pickle_path)
            print(f"  Saved Pickle: {pickle_path}")

        if not output_paths:
            raise ValueError(
                "No output format enabled. Enable save_json or save_pickle in config."
            )

        return output_paths[0]

    @staticmethod
    def _serialize_ocr_results(ocr_results: dict) -> dict:
        """Serialize OCR results for storage.

        Converts OCRResult dataclass instances to dictionaries.

        Args:
            ocr_results: Dict mapping page numbers to OCR results

        Returns:
            Serializable dict
        """
        from dataclasses import asdict, is_dataclass

        serialized = {}
        for page_num, result in ocr_results.items():
            if is_dataclass(result) and not isinstance(result, type):
                serialized[page_num] = asdict(result)
            elif isinstance(result, dict):
                serialized[page_num] = result
            else:
                serialized[page_num] = {"text": str(result)}
        return serialized

    @staticmethod
    def _link_images_to_chunks(
        text_chunks: list[TextChunk],
        images: list[ImageMetadata]
    ) -> None:
        """Link images to nearby text chunks on the same page.

        Modifies text_chunks in place by populating the nearby_images field.

        Args:
            text_chunks: List of TextChunk objects to update
            images: List of ImageMetadata objects
        """
        # Group images by page
        images_by_page = {}
        for img in images:
            if img.page_number not in images_by_page:
                images_by_page[img.page_number] = []
            images_by_page[img.page_number].append(img)

        # For each chunk, find images on the same page
        for chunk in text_chunks:
            page_images = images_by_page.get(chunk.page_number, [])
            chunk.nearby_images = [img.image_id for img in page_images]

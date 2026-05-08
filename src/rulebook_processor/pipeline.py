"""End-to-end ingestion pipeline for rulebooks."""

import hashlib
import shutil
from pathlib import Path
from typing import Callable
from uuid import UUID

from sqlalchemy.orm import Session

from .ai.embeddings import EmbeddingProvider
from .database.models import RulebookType
from .database.repository import (
    ChunkRepository,
    GameRepository,
    PageImageRepository,
    RulebookRepository,
)
from .processor import RulebookProcessor
from .config import ProcessingConfig, OCRConfig


class IngestionPipeline:
    """Pipeline for ingesting rulebook PDFs into the database.

    This pipeline handles:
    1. Creating or finding the game
    2. Checking for duplicate uploads
    3. Processing the PDF to extract text and images
    4. Storing chunks in the database
    5. Generating and storing embeddings
    6. Storing page images
    """

    def __init__(
        self,
        session: Session,
        embedding_provider: EmbeddingProvider,
        config: ProcessingConfig | None = None,
        ocr_config: OCRConfig | None = None,
        images_dir: Path | str = "output/page_images",
        pdfs_dir: Path | str = "output/pdfs",
    ):
        """Initialize the ingestion pipeline.

        Args:
            session: SQLAlchemy database session
            embedding_provider: Provider for generating embeddings
            config: PDF processing configuration
            ocr_config: OCR configuration (provider, preprocessing, etc.)
            images_dir: Directory to store page images
            pdfs_dir: Directory to store original PDFs
        """
        self.session = session
        self.embedding_provider = embedding_provider
        self.config = config or ProcessingConfig.get_default()

        # Merge OCR config into ProcessingConfig if provided separately
        if ocr_config:
            self.config.ocr = ocr_config

        self.images_dir = Path(images_dir)
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.pdfs_dir = Path(pdfs_dir)
        self.pdfs_dir.mkdir(parents=True, exist_ok=True)

        # Initialize repositories
        self.game_repo = GameRepository(session)
        self.rulebook_repo = RulebookRepository(session)
        self.chunk_repo = ChunkRepository(session)
        self.page_image_repo = PageImageRepository(session)

        # Initialize processor with merged config
        self.processor = RulebookProcessor(self.config)

    async def ingest(
        self,
        pdf_path: Path | str,
        game_name: str,
        rulebook_name: str,
        rulebook_type: RulebookType = RulebookType.BASE,
        game_description: str | None = None,
        skip_pages: list[int] | None = None,
        on_progress: Callable[[str, float], None] | None = None,
    ) -> dict:
        """Ingest a rulebook PDF into the database.

        Args:
            pdf_path: Path to the PDF file
            game_name: Name of the game
            rulebook_name: Name for this rulebook
            rulebook_type: Type of rulebook (base, expansion, errata, faq)
            game_description: Optional description for new games
            skip_pages: List of page numbers to skip (1-indexed)
            on_progress: Optional callback for progress updates (message, percentage)

        Returns:
            Dict with ingestion results and any warnings

        Raises:
            FileNotFoundError: If PDF file doesn't exist
            ValueError: If duplicate is detected (returns existing rulebook info)
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        result = {
            "success": False,
            "game_id": None,
            "rulebook_id": None,
            "chunks_created": 0,
            "pages_processed": 0,
            "embeddings_generated": 0,
            "warnings": [],
            "duplicate": None,
        }

        # Step 1: Compute file hash for duplicate detection
        self._report_progress(on_progress, "Computing file hash...", 0.05)
        file_hash = self._compute_file_hash(pdf_path)

        # Step 2: Get or create game
        self._report_progress(on_progress, "Setting up game...", 0.10)
        game = self.game_repo.get_by_name(game_name)
        if game is None:
            game = self.game_repo.create(name=game_name, description=game_description)
        result["game_id"] = str(game.id)

        # Step 3: Check for duplicates
        existing = self.rulebook_repo.check_duplicate(game.id, file_hash)
        if existing:
            result["duplicate"] = {
                "rulebook_id": str(existing.id),
                "rulebook_name": existing.name,
                "uploaded_at": existing.uploaded_at.isoformat(),
            }
            result["warnings"].append(
                f"Duplicate detected: This file was already uploaded as '{existing.name}'"
            )
            return result

        # Step 4: Create rulebook record
        self._report_progress(on_progress, "Creating rulebook record...", 0.15)
        rulebook = self.rulebook_repo.create(
            game_id=game.id,
            name=rulebook_name,
            filename=pdf_path.name,
            rulebook_type=rulebook_type,
            file_hash=file_hash,
        )
        result["rulebook_id"] = str(rulebook.id)

        # Step 4.5: Save PDF to permanent storage
        self._report_progress(on_progress, "Saving PDF...", 0.17)
        try:
            saved_pdf_path = self._save_pdf(pdf_path, rulebook.id)
            rulebook.pdf_path = str(saved_pdf_path)
            self.session.commit()
        except Exception as e:
            result["warnings"].append(f"PDF storage error: {str(e)}")

        # Step 5: Process PDF
        self._report_progress(on_progress, "Processing PDF...", 0.20)
        try:
            processed_doc = self.processor.process(pdf_path)
        except Exception as e:
            result["warnings"].append(f"PDF processing error: {str(e)}")
            self.rulebook_repo.delete(rulebook.id)
            return result

        result["pages_processed"] = processed_doc.metadata.total_pages

        # Convert skip_pages to a set for efficient lookup (1-indexed from UI)
        skip_pages_set = set(skip_pages) if skip_pages else set()
        if skip_pages_set:
            result["pages_skipped"] = len(skip_pages_set)

        # Step 6: Store chunks (filtering out skipped pages)
        self._report_progress(on_progress, "Storing text chunks...", 0.40)
        chunk_data = []
        for chunk in processed_doc.text_chunks:
            # chunk.page_number is 0-indexed, skip_pages is 1-indexed
            if (chunk.page_number + 1) in skip_pages_set:
                continue  # Skip this chunk
            chunk_data.append({
                "rulebook_id": rulebook.id,
                "page_number": chunk.page_number,
                "text": chunk.text,
                "chunk_type": chunk.chunk_type.value if chunk.chunk_type else None,
                "section_title": chunk.section_title,
                "position": {
                    "x0": chunk.position.x0 if chunk.position else None,
                    "y0": chunk.position.y0 if chunk.position else None,
                    "x1": chunk.position.x1 if chunk.position else None,
                    "y1": chunk.position.y1 if chunk.position else None,
                } if chunk.position else None,
            })

        chunks = self.chunk_repo.create_bulk(chunk_data)
        result["chunks_created"] = len(chunks)

        # Step 7: Generate and store embeddings
        self._report_progress(on_progress, "Generating embeddings...", 0.60)
        try:
            texts = [c.text for c in chunks]
            embeddings = await self.embedding_provider.embed_texts(texts)

            updates = [(c.id, emb) for c, emb in zip(chunks, embeddings)]
            result["embeddings_generated"] = self.chunk_repo.update_embeddings_bulk(updates)
        except Exception as e:
            result["warnings"].append(f"Embedding generation error: {str(e)}")

        # Step 8: Render and store page images
        self._report_progress(on_progress, "Rendering page images...", 0.80)
        try:
            page_images_data = await self._render_page_images(
                pdf_path, rulebook.id, processed_doc.metadata.total_pages,
                skip_pages=skip_pages_set
            )
            self.page_image_repo.create_bulk(page_images_data)
        except Exception as e:
            result["warnings"].append(f"Page image rendering error: {str(e)}")

        # Step 9: Mark rulebook as processed
        self._report_progress(on_progress, "Finalizing...", 0.95)
        self.rulebook_repo.mark_processed(
            rulebook.id,
            total_pages=processed_doc.metadata.total_pages,
        )

        self._report_progress(on_progress, "Complete!", 1.0)
        result["success"] = True
        return result

    async def _render_page_images(
        self,
        pdf_path: Path,
        rulebook_id: UUID,
        total_pages: int,
        skip_pages: set[int] | None = None,
    ) -> list[dict]:
        """Render each page of the PDF as an image.

        Args:
            pdf_path: Path to the PDF
            rulebook_id: ID of the rulebook
            total_pages: Total number of pages
            skip_pages: Set of page numbers to skip (1-indexed)

        Returns:
            List of page image data dicts
        """
        import fitz  # PyMuPDF

        skip_pages = skip_pages or set()
        page_images_data = []
        rulebook_images_dir = self.images_dir / str(rulebook_id)
        rulebook_images_dir.mkdir(parents=True, exist_ok=True)

        doc = fitz.open(pdf_path)
        try:
            for page_num in range(total_pages):
                # Skip pages if requested (page_num is 0-indexed, skip_pages is 1-indexed)
                if (page_num + 1) in skip_pages:
                    continue

                page = doc[page_num]

                # Render page to image at 150 DPI
                zoom = 150 / 72  # 72 is default DPI
                mat = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat)

                # Save image
                image_filename = f"page_{page_num + 1:04d}.png"
                image_path = rulebook_images_dir / image_filename

                pix.save(str(image_path))

                page_images_data.append({
                    "rulebook_id": rulebook_id,
                    "page_number": page_num + 1,  # 1-indexed
                    "image_path": str(image_path),
                    "width": pix.width,
                    "height": pix.height,
                })
        finally:
            doc.close()

        return page_images_data

    def _compute_file_hash(self, file_path: Path) -> str:
        """Compute SHA256 hash of a file."""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    def _save_pdf(self, source_path: Path, rulebook_id: UUID) -> Path:
        """Save PDF to permanent storage.

        Args:
            source_path: Path to the source PDF file
            rulebook_id: ID of the rulebook

        Returns:
            Path to the saved PDF
        """
        dest_path = self.pdfs_dir / f"{rulebook_id}.pdf"
        shutil.copy2(source_path, dest_path)
        return dest_path

    def _report_progress(
        self,
        callback: Callable[[str, float], None] | None,
        message: str,
        percentage: float,
    ) -> None:
        """Report progress if callback is provided."""
        if callback:
            callback(message, percentage)

    def check_duplicate(
        self,
        pdf_path: Path | str,
        game_id: UUID | None = None,
    ) -> dict | None:
        """Check if a PDF has already been uploaded.

        Args:
            pdf_path: Path to the PDF file
            game_id: Optional game ID to check within

        Returns:
            Dict with duplicate info if found, None otherwise
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            return None

        file_hash = self._compute_file_hash(pdf_path)

        if game_id:
            existing = self.rulebook_repo.check_duplicate(game_id, file_hash)
            if existing:
                return {
                    "rulebook_id": str(existing.id),
                    "rulebook_name": existing.name,
                    "game_id": str(existing.game_id),
                    "uploaded_at": existing.uploaded_at.isoformat(),
                }
        else:
            duplicates = self.rulebook_repo.find_duplicates_across_games(file_hash)
            if duplicates:
                return {
                    "duplicates": [
                        {
                            "rulebook_id": str(d.id),
                            "rulebook_name": d.name,
                            "game_id": str(d.game_id),
                            "uploaded_at": d.uploaded_at.isoformat(),
                        }
                        for d in duplicates
                    ]
                }

        return None

    async def reprocess_embeddings(
        self,
        rulebook_id: UUID,
        batch_size: int = 50,
        on_progress: Callable[[str, float], None] | None = None,
    ) -> int:
        """Regenerate embeddings for all chunks in a rulebook.

        Args:
            rulebook_id: ID of the rulebook to reprocess
            batch_size: Number of chunks to process at once
            on_progress: Optional progress callback

        Returns:
            Number of embeddings updated
        """
        chunks = self.chunk_repo.get_by_rulebook(rulebook_id)
        total = len(chunks)
        updated = 0

        for i in range(0, total, batch_size):
            batch = chunks[i : i + batch_size]
            texts = [c.text for c in batch]

            embeddings = await self.embedding_provider.embed_texts(texts)
            updates = [(c.id, emb) for c, emb in zip(batch, embeddings)]

            updated += self.chunk_repo.update_embeddings_bulk(updates)

            if on_progress:
                progress = min((i + batch_size) / total, 1.0)
                on_progress(f"Processing batch {i // batch_size + 1}...", progress)

        return updated

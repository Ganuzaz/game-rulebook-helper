"""Repository classes for database operations."""

import hashlib
from pathlib import Path
from typing import Sequence
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from .models import Chunk, Game, PageImage, Rulebook, RulebookType, OCRLog


class GameRepository:
    """Repository for Game operations."""

    def __init__(self, session: Session):
        self.session = session

    def create(self, name: str, description: str | None = None) -> Game:
        """Create a new game."""
        game = Game(name=name, description=description)
        self.session.add(game)
        self.session.flush()
        return game

    def get_by_id(self, game_id: UUID) -> Game | None:
        """Get a game by ID."""
        return self.session.get(Game, game_id)

    def get_by_name(self, name: str) -> Game | None:
        """Get a game by name."""
        stmt = select(Game).where(Game.name == name)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_all(self) -> Sequence[Game]:
        """Get all games."""
        stmt = select(Game).order_by(Game.name)
        return self.session.execute(stmt).scalars().all()

    def update(
        self,
        game_id: UUID,
        name: str | None = None,
        description: str | None = None,
    ) -> Game | None:
        """Update a game."""
        game = self.get_by_id(game_id)
        if game is None:
            return None

        if name is not None:
            game.name = name
        if description is not None:
            game.description = description

        self.session.flush()
        return game

    def delete(self, game_id: UUID) -> bool:
        """Delete a game and all associated data."""
        game = self.get_by_id(game_id)
        if game is None:
            return False

        self.session.delete(game)
        self.session.flush()
        return True

    def search(self, query: str) -> Sequence[Game]:
        """Search games by name."""
        stmt = select(Game).where(Game.name.ilike(f"%{query}%")).order_by(Game.name)
        return self.session.execute(stmt).scalars().all()


class RulebookRepository:
    """Repository for Rulebook operations."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        game_id: UUID,
        name: str,
        filename: str,
        rulebook_type: RulebookType = RulebookType.BASE,
        file_hash: str | None = None,
        total_pages: int | None = None,
    ) -> Rulebook:
        """Create a new rulebook."""
        rulebook = Rulebook(
            game_id=game_id,
            name=name,
            filename=filename,
            rulebook_type=rulebook_type,
            file_hash=file_hash,
            total_pages=total_pages,
        )
        self.session.add(rulebook)
        self.session.flush()
        return rulebook

    def get_by_id(self, rulebook_id: UUID) -> Rulebook | None:
        """Get a rulebook by ID."""
        return self.session.get(Rulebook, rulebook_id)

    def get_by_game(self, game_id: UUID, active_only: bool = True) -> Sequence[Rulebook]:
        """Get all rulebooks for a game."""
        stmt = select(Rulebook).where(Rulebook.game_id == game_id)
        if active_only:
            stmt = stmt.where(Rulebook.is_active == True)
        stmt = stmt.order_by(Rulebook.rulebook_type, Rulebook.uploaded_at.desc())
        return self.session.execute(stmt).scalars().all()

    def get_by_hash(self, file_hash: str) -> Sequence[Rulebook]:
        """Get all rulebooks with a specific file hash (for duplicate detection)."""
        stmt = select(Rulebook).where(
            Rulebook.file_hash == file_hash,
            Rulebook.is_active == True,
        )
        return self.session.execute(stmt).scalars().all()

    def check_duplicate(
        self,
        game_id: UUID,
        file_hash: str,
    ) -> Rulebook | None:
        """Check if a duplicate rulebook exists for this game."""
        stmt = select(Rulebook).where(
            Rulebook.game_id == game_id,
            Rulebook.file_hash == file_hash,
            Rulebook.is_active == True,
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def find_duplicates_across_games(self, file_hash: str) -> Sequence[Rulebook]:
        """Find all rulebooks with the same hash across all games."""
        stmt = (
            select(Rulebook)
            .where(Rulebook.file_hash == file_hash, Rulebook.is_active == True)
            .order_by(Rulebook.uploaded_at)
        )
        return self.session.execute(stmt).scalars().all()

    def mark_processed(self, rulebook_id: UUID, total_pages: int | None = None) -> bool:
        """Mark a rulebook as processed."""
        rulebook = self.get_by_id(rulebook_id)
        if rulebook is None:
            return False

        rulebook.processed = True
        if total_pages is not None:
            rulebook.total_pages = total_pages

        self.session.flush()
        return True

    def deactivate(self, rulebook_id: UUID) -> bool:
        """Soft delete a rulebook."""
        rulebook = self.get_by_id(rulebook_id)
        if rulebook is None:
            return False

        rulebook.is_active = False
        self.session.flush()
        return True

    def delete(self, rulebook_id: UUID) -> bool:
        """Hard delete a rulebook and all associated data."""
        rulebook = self.get_by_id(rulebook_id)
        if rulebook is None:
            return False

        self.session.delete(rulebook)
        self.session.flush()
        return True

    def get_unprocessed(self) -> Sequence[Rulebook]:
        """Get all unprocessed rulebooks."""
        stmt = select(Rulebook).where(
            Rulebook.processed == False,
            Rulebook.is_active == True,
        )
        return self.session.execute(stmt).scalars().all()

    @staticmethod
    def compute_file_hash(file_path: Path | str) -> str:
        """Compute SHA256 hash of a file."""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()


class ChunkRepository:
    """Repository for Chunk operations."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        rulebook_id: UUID,
        page_number: int,
        text: str,
        chunk_type: str | None = None,
        section_title: str | None = None,
        embedding: list[float] | None = None,
        position: dict | None = None,
    ) -> Chunk:
        """Create a new chunk."""
        chunk = Chunk(
            rulebook_id=rulebook_id,
            page_number=page_number,
            text=text,
            chunk_type=chunk_type,
            section_title=section_title,
            embedding=embedding,
            position=position,
        )
        self.session.add(chunk)
        self.session.flush()
        return chunk

    def create_bulk(self, chunks: list[dict]) -> list[Chunk]:
        """Create multiple chunks at once."""
        chunk_objects = [Chunk(**chunk_data) for chunk_data in chunks]
        self.session.add_all(chunk_objects)
        self.session.flush()
        return chunk_objects

    def get_by_id(self, chunk_id: UUID) -> Chunk | None:
        """Get a chunk by ID."""
        return self.session.get(Chunk, chunk_id)

    def get_by_rulebook(self, rulebook_id: UUID) -> Sequence[Chunk]:
        """Get all chunks for a rulebook."""
        stmt = (
            select(Chunk)
            .where(Chunk.rulebook_id == rulebook_id)
            .order_by(Chunk.page_number, Chunk.created_at)
        )
        return self.session.execute(stmt).scalars().all()

    def get_by_page(self, rulebook_id: UUID, page_number: int) -> Sequence[Chunk]:
        """Get all chunks for a specific page."""
        stmt = (
            select(Chunk)
            .where(
                Chunk.rulebook_id == rulebook_id,
                Chunk.page_number == page_number,
            )
            .order_by(Chunk.created_at)
        )
        return self.session.execute(stmt).scalars().all()

    def get_by_game(self, game_id: UUID) -> Sequence[Chunk]:
        """Get all chunks for all active rulebooks of a game."""
        stmt = (
            select(Chunk)
            .join(Rulebook)
            .where(
                Rulebook.game_id == game_id,
                Rulebook.is_active == True,
                Rulebook.processed == True,
            )
            .order_by(Chunk.rulebook_id, Chunk.page_number)
        )
        return self.session.execute(stmt).scalars().all()

    def update_embedding(self, chunk_id: UUID, embedding: list[float]) -> bool:
        """Update the embedding for a chunk."""
        chunk = self.get_by_id(chunk_id)
        if chunk is None:
            return False

        chunk.embedding = embedding
        self.session.flush()
        return True

    def update_embeddings_bulk(self, updates: list[tuple[UUID, list[float]]]) -> int:
        """Update embeddings for multiple chunks."""
        count = 0
        for chunk_id, embedding in updates:
            if self.update_embedding(chunk_id, embedding):
                count += 1
        return count

    def delete_by_rulebook(self, rulebook_id: UUID) -> int:
        """Delete all chunks for a rulebook."""
        stmt = select(Chunk).where(Chunk.rulebook_id == rulebook_id)
        chunks = self.session.execute(stmt).scalars().all()
        count = len(chunks)
        for chunk in chunks:
            self.session.delete(chunk)
        self.session.flush()
        return count

    def delete_by_rulebook_and_page(self, rulebook_id: UUID, page_number: int) -> int:
        """Delete all chunks for a specific page of a rulebook.

        Args:
            rulebook_id: ID of the rulebook
            page_number: Page number (1-indexed)

        Returns:
            Number of chunks deleted
        """
        stmt = select(Chunk).where(
            Chunk.rulebook_id == rulebook_id,
            Chunk.page_number == page_number,
        )
        chunks = self.session.execute(stmt).scalars().all()
        count = len(chunks)
        for chunk in chunks:
            self.session.delete(chunk)
        self.session.flush()
        return count

    def count_by_rulebook(self, rulebook_id: UUID) -> int:
        """Count chunks for a rulebook."""
        stmt = select(func.count(Chunk.id)).where(Chunk.rulebook_id == rulebook_id)
        return self.session.execute(stmt).scalar_one()

    def get_chunks_without_embeddings(
        self,
        rulebook_id: UUID | None = None,
        limit: int = 100,
    ) -> Sequence[Chunk]:
        """Get chunks that don't have embeddings yet."""
        stmt = select(Chunk).where(Chunk.embedding.is_(None))
        if rulebook_id:
            stmt = stmt.where(Chunk.rulebook_id == rulebook_id)
        stmt = stmt.limit(limit)
        return self.session.execute(stmt).scalars().all()


class PageImageRepository:
    """Repository for PageImage operations."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        rulebook_id: UUID,
        page_number: int,
        image_path: str,
        width: int | None = None,
        height: int | None = None,
    ) -> PageImage:
        """Create a new page image record."""
        page_image = PageImage(
            rulebook_id=rulebook_id,
            page_number=page_number,
            image_path=image_path,
            width=width,
            height=height,
        )
        self.session.add(page_image)
        self.session.flush()
        return page_image

    def create_bulk(self, page_images: list[dict]) -> list[PageImage]:
        """Create multiple page images at once."""
        image_objects = [PageImage(**img_data) for img_data in page_images]
        self.session.add_all(image_objects)
        self.session.flush()
        return image_objects

    def get_by_id(self, image_id: UUID) -> PageImage | None:
        """Get a page image by ID."""
        return self.session.get(PageImage, image_id)

    def get_by_rulebook(self, rulebook_id: UUID) -> Sequence[PageImage]:
        """Get all page images for a rulebook."""
        stmt = (
            select(PageImage)
            .where(PageImage.rulebook_id == rulebook_id)
            .order_by(PageImage.page_number)
        )
        return self.session.execute(stmt).scalars().all()

    def get_by_page(self, rulebook_id: UUID, page_number: int) -> PageImage | None:
        """Get the page image for a specific page."""
        stmt = select(PageImage).where(
            PageImage.rulebook_id == rulebook_id,
            PageImage.page_number == page_number,
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def delete_by_rulebook(self, rulebook_id: UUID) -> int:
        """Delete all page images for a rulebook."""
        stmt = select(PageImage).where(PageImage.rulebook_id == rulebook_id)
        images = self.session.execute(stmt).scalars().all()
        count = len(images)
        for image in images:
            self.session.delete(image)
        self.session.flush()
        return count

    def delete_by_rulebook_and_page(self, rulebook_id: UUID, page_number: int) -> int:
        """Delete the page image for a specific page of a rulebook.

        Args:
            rulebook_id: ID of the rulebook
            page_number: Page number (1-indexed)

        Returns:
            Number of images deleted (0 or 1)
        """
        stmt = select(PageImage).where(
            PageImage.rulebook_id == rulebook_id,
            PageImage.page_number == page_number,
        )
        images = self.session.execute(stmt).scalars().all()
        count = len(images)
        for image in images:
            self.session.delete(image)
        self.session.flush()
        return count


class OCRLogRepository:
    """Repository for OCRLog operations."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        rulebook_id: UUID,
        page_number: int,
        provider: str,
        model: str | None = None,
        prompt: str | None = None,
        image_size_bytes: int | None = None,
        extracted_text: str | None = None,
        raw_response: dict | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        cost_estimate: float | None = None,
        processing_time_ms: int | None = None,
        success: bool = True,
        error_message: str | None = None,
    ) -> OCRLog:
        """Create a new OCR log entry."""
        ocr_log = OCRLog(
            rulebook_id=rulebook_id,
            page_number=page_number,
            provider=provider,
            model=model,
            prompt=prompt,
            image_size_bytes=image_size_bytes,
            extracted_text=extracted_text,
            raw_response=raw_response,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_estimate=cost_estimate,
            processing_time_ms=processing_time_ms,
            success=success,
            error_message=error_message,
        )
        self.session.add(ocr_log)
        self.session.flush()
        return ocr_log

    def get_by_id(self, log_id: UUID) -> OCRLog | None:
        """Get an OCR log by ID."""
        return self.session.get(OCRLog, log_id)

    def get_by_rulebook(self, rulebook_id: UUID) -> Sequence[OCRLog]:
        """Get all OCR logs for a rulebook."""
        stmt = (
            select(OCRLog)
            .where(OCRLog.rulebook_id == rulebook_id)
            .order_by(OCRLog.page_number, OCRLog.created_at.desc())
        )
        return self.session.execute(stmt).scalars().all()

    def get_by_page(self, rulebook_id: UUID, page_number: int) -> Sequence[OCRLog]:
        """Get all OCR logs for a specific page (may have multiple attempts)."""
        stmt = (
            select(OCRLog)
            .where(
                OCRLog.rulebook_id == rulebook_id,
                OCRLog.page_number == page_number,
            )
            .order_by(OCRLog.created_at.desc())
        )
        return self.session.execute(stmt).scalars().all()

    def get_latest_by_page(self, rulebook_id: UUID, page_number: int) -> OCRLog | None:
        """Get the most recent OCR log for a specific page."""
        stmt = (
            select(OCRLog)
            .where(
                OCRLog.rulebook_id == rulebook_id,
                OCRLog.page_number == page_number,
            )
            .order_by(OCRLog.created_at.desc())
            .limit(1)
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def delete_by_rulebook(self, rulebook_id: UUID) -> int:
        """Delete all OCR logs for a rulebook."""
        stmt = select(OCRLog).where(OCRLog.rulebook_id == rulebook_id)
        logs = self.session.execute(stmt).scalars().all()
        count = len(logs)
        for log in logs:
            self.session.delete(log)
        self.session.flush()
        return count

    def get_total_cost(self, rulebook_id: UUID) -> float:
        """Get total estimated cost for a rulebook's OCR processing."""
        stmt = select(func.sum(OCRLog.cost_estimate)).where(
            OCRLog.rulebook_id == rulebook_id,
            OCRLog.cost_estimate.isnot(None),
        )
        result = self.session.execute(stmt).scalar_one_or_none()
        return result or 0.0

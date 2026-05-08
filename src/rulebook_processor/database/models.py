"""SQLAlchemy models for the rulebook assistant database."""

import enum
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""

    pass


class RulebookType(enum.Enum):
    """Types of rulebooks that can be uploaded."""

    BASE = "base"
    EXPANSION = "expansion"
    ERRATA = "errata"
    FAQ = "faq"


class Game(Base):
    """Represents a board game in the library."""

    __tablename__ = "games"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    logo_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    bgg_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # BoardGameGeek ID
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    # Relationships
    rulebooks: Mapped[list["Rulebook"]] = relationship(
        "Rulebook",
        back_populates="game",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Game(id={self.id}, name='{self.name}')>"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "name": self.name,
            "description": self.description,
            "logo_path": self.logo_path,
            "bgg_id": self.bgg_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "rulebook_count": len(self.rulebooks) if self.rulebooks else 0,
        }


class Rulebook(Base):
    """Represents a rulebook PDF for a game."""

    __tablename__ = "rulebooks"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    game_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("games.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    rulebook_type: Mapped[RulebookType] = mapped_column(
        Enum(
            RulebookType,
            values_callable=lambda x: [e.value for e in x],
            native_enum=False,  # Use VARCHAR for more robust handling
        ),
        default=RulebookType.BASE,
        nullable=False,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    total_pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )
    processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    game: Mapped["Game"] = relationship("Game", back_populates="rulebooks")
    chunks: Mapped[list["Chunk"]] = relationship(
        "Chunk",
        back_populates="rulebook",
        cascade="all, delete-orphan",
    )
    page_images: Mapped[list["PageImage"]] = relationship(
        "PageImage",
        back_populates="rulebook",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Rulebook(id={self.id}, name='{self.name}', type={self.rulebook_type.value})>"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "game_id": str(self.game_id),
            "name": self.name,
            "rulebook_type": self.rulebook_type.value,
            "filename": self.filename,
            "file_hash": self.file_hash,
            "total_pages": self.total_pages,
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
            "processed": self.processed,
            "is_active": self.is_active,
            "chunk_count": len(self.chunks) if self.chunks else 0,
        }


class Chunk(Base):
    """Represents a text chunk from a rulebook with its embedding."""

    __tablename__ = "chunks"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    rulebook_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("rulebooks.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    section_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # 384 dimensions for local embeddings (all-MiniLM-L6-v2)
    # Use 1536 for OpenAI embeddings
    embedding: Mapped[list[float] | None] = mapped_column(Vector(384), nullable=True)
    position: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    # Relationships
    rulebook: Mapped["Rulebook"] = relationship("Rulebook", back_populates="chunks")

    def __repr__(self) -> str:
        text_preview = self.text[:50] + "..." if len(self.text) > 50 else self.text
        return f"<Chunk(id={self.id}, page={self.page_number}, text='{text_preview}')>"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary (excludes embedding for brevity)."""
        return {
            "id": str(self.id),
            "rulebook_id": str(self.rulebook_id),
            "page_number": self.page_number,
            "text": self.text,
            "chunk_type": self.chunk_type,
            "section_title": self.section_title,
            "position": self.position,
            "has_embedding": self.embedding is not None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PageImage(Base):
    """Represents a rendered page image from a rulebook."""

    __tablename__ = "page_images"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    rulebook_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("rulebooks.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    # Relationships
    rulebook: Mapped["Rulebook"] = relationship("Rulebook", back_populates="page_images")

    def __repr__(self) -> str:
        return f"<PageImage(id={self.id}, page={self.page_number}, path='{self.image_path}')>"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "rulebook_id": str(self.rulebook_id),
            "page_number": self.page_number,
            "image_path": self.image_path,
            "width": self.width,
            "height": self.height,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class OCRLog(Base):
    """Stores raw OCR request/response data for debugging and analysis."""

    __tablename__ = "ocr_logs"

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    rulebook_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("rulebooks.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # 'tesseract', 'claude-vision'
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)  # e.g., 'claude-sonnet-4-20250514'

    # Request data
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Response data
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_response: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)  # Full API response

    # Metadata
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_estimate: Mapped[float | None] = mapped_column(nullable=True)  # Estimated cost in USD
    processing_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    # Relationships
    rulebook: Mapped["Rulebook"] = relationship("Rulebook")

    def __repr__(self) -> str:
        return f"<OCRLog(id={self.id}, page={self.page_number}, provider='{self.provider}')>"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "rulebook_id": str(self.rulebook_id),
            "page_number": self.page_number,
            "provider": self.provider,
            "model": self.model,
            "prompt": self.prompt,
            "image_size_bytes": self.image_size_bytes,
            "extracted_text": self.extracted_text,
            "raw_response": self.raw_response,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost_estimate": self.cost_estimate,
            "processing_time_ms": self.processing_time_ms,
            "success": self.success,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

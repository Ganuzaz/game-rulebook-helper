"""Vector similarity search using pgvector."""

import asyncio
from dataclasses import dataclass
from typing import Optional, Sequence
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..ai.base import ContextChunk
from ..database.models import Chunk, PageImage, Rulebook, Game


@dataclass
class SearchResult:
    """Result from a vector similarity search."""

    chunk_id: UUID
    rulebook_id: UUID
    rulebook_name: str
    rulebook_type: str
    game_name: str
    page_number: int
    text: str
    section_title: str | None
    similarity_score: float
    page_image_path: str | None = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON output."""
        return {
            "chunk_id": str(self.chunk_id),
            "rulebook_id": str(self.rulebook_id),
            "rulebook": self.rulebook_name,
            "rulebook_type": self.rulebook_type,
            "game": self.game_name,
            "page_number": self.page_number,
            "text": self.text,
            "section_title": self.section_title,
            "similarity": round(self.similarity_score, 4),
            "chunk_type": "text",  # For compatibility
            "page_image_path": self.page_image_path,
        }


class VectorSearch:
    """Vector similarity search using pgvector."""

    def __init__(
        self,
        session: Session,
        embedding_provider=None,
    ):
        """Initialize the vector search.

        Args:
            session: SQLAlchemy session
            embedding_provider: Provider for generating embeddings (optional, will create default)
        """
        self.session = session
        self._embedding_provider = embedding_provider

    @property
    def embedding_provider(self):
        """Lazy-load embedding provider."""
        if self._embedding_provider is None:
            from ..ai.embeddings import get_embedding_provider
            self._embedding_provider = get_embedding_provider("fastembed")
        return self._embedding_provider

    def search(
        self,
        query: str,
        game_id: Optional[UUID] = None,
        limit: int = 5,
        threshold: float = 0.5,
    ) -> list[dict]:
        """Synchronous search for CLI usage.

        Args:
            query: Search query text
            game_id: Optional game ID to filter by
            limit: Maximum number of results
            threshold: Minimum similarity score (0-1)

        Returns:
            List of result dictionaries
        """
        # Run async search in sync context
        results = asyncio.run(
            self._search_async(query, game_id, limit, threshold)
        )
        return [r.to_dict() for r in results]

    async def _search_async(
        self,
        query: str,
        game_id: Optional[UUID],
        limit: int,
        threshold: float,
    ) -> list[SearchResult]:
        """Internal async search implementation."""
        # Generate embedding for the query
        query_embedding = await self.embedding_provider.embed_text(query)

        # Build query based on whether game_id is specified
        if game_id:
            sql = text("""
                SELECT
                    c.id as chunk_id,
                    c.rulebook_id,
                    r.name as rulebook_name,
                    r.rulebook_type,
                    g.name as game_name,
                    c.page_number,
                    c.text,
                    c.section_title,
                    1 - (c.embedding <=> CAST(:query_embedding AS vector)) as similarity_score,
                    pi.image_path as page_image_path
                FROM chunks c
                JOIN rulebooks r ON c.rulebook_id = r.id
                JOIN games g ON r.game_id = g.id
                LEFT JOIN page_images pi ON
                    pi.rulebook_id = c.rulebook_id AND
                    pi.page_number = c.page_number
                WHERE r.game_id = :game_id
                  AND r.is_active = true
                  AND r.processed = true
                  AND c.embedding IS NOT NULL
                  AND 1 - (c.embedding <=> CAST(:query_embedding AS vector)) >= :threshold
                ORDER BY c.embedding <=> CAST(:query_embedding AS vector)
                LIMIT :limit
            """)
            params = {
                "query_embedding": str(query_embedding),
                "game_id": str(game_id),
                "threshold": threshold,
                "limit": limit,
            }
        else:
            # Search across all games
            sql = text("""
                SELECT
                    c.id as chunk_id,
                    c.rulebook_id,
                    r.name as rulebook_name,
                    r.rulebook_type,
                    g.name as game_name,
                    c.page_number,
                    c.text,
                    c.section_title,
                    1 - (c.embedding <=> CAST(:query_embedding AS vector)) as similarity_score,
                    pi.image_path as page_image_path
                FROM chunks c
                JOIN rulebooks r ON c.rulebook_id = r.id
                JOIN games g ON r.game_id = g.id
                LEFT JOIN page_images pi ON
                    pi.rulebook_id = c.rulebook_id AND
                    pi.page_number = c.page_number
                WHERE r.is_active = true
                  AND r.processed = true
                  AND c.embedding IS NOT NULL
                  AND 1 - (c.embedding <=> CAST(:query_embedding AS vector)) >= :threshold
                ORDER BY c.embedding <=> CAST(:query_embedding AS vector)
                LIMIT :limit
            """)
            params = {
                "query_embedding": str(query_embedding),
                "threshold": threshold,
                "limit": limit,
            }

        result = self.session.execute(sql, params)

        search_results = []
        for row in result:
            search_results.append(
                SearchResult(
                    chunk_id=row.chunk_id,
                    rulebook_id=row.rulebook_id,
                    rulebook_name=row.rulebook_name,
                    rulebook_type=row.rulebook_type,
                    game_name=row.game_name,
                    page_number=row.page_number,
                    text=row.text,
                    section_title=row.section_title,
                    similarity_score=row.similarity_score,
                    page_image_path=row.page_image_path,
                )
            )

        return search_results

    async def search_by_game(
        self,
        query: str,
        game_id: UUID,
        top_k: int = 5,
        similarity_threshold: float = 0.5,
    ) -> list[SearchResult]:
        """Search for similar chunks in a game's rulebooks.

        Args:
            query: Search query text
            game_id: ID of the game to search in
            top_k: Maximum number of results to return
            similarity_threshold: Minimum similarity score (0-1)

        Returns:
            List of SearchResult objects sorted by similarity
        """
        return await self._search_async(query, game_id, top_k, similarity_threshold)

    async def search_by_rulebook(
        self,
        query: str,
        rulebook_id: UUID,
        top_k: int = 5,
        similarity_threshold: float = 0.5,
    ) -> list[SearchResult]:
        """Search for similar chunks in a specific rulebook.

        Args:
            query: Search query text
            rulebook_id: ID of the rulebook to search in
            top_k: Maximum number of results
            similarity_threshold: Minimum similarity score

        Returns:
            List of SearchResult objects
        """
        query_embedding = await self.embedding_provider.embed_text(query)

        sql = text("""
            SELECT
                c.id as chunk_id,
                c.rulebook_id,
                r.name as rulebook_name,
                r.rulebook_type,
                g.name as game_name,
                c.page_number,
                c.text,
                c.section_title,
                1 - (c.embedding <=> :query_embedding::vector) as similarity_score,
                pi.image_path as page_image_path
            FROM chunks c
            JOIN rulebooks r ON c.rulebook_id = r.id
            JOIN games g ON r.game_id = g.id
            LEFT JOIN page_images pi ON
                pi.rulebook_id = c.rulebook_id AND
                pi.page_number = c.page_number
            WHERE c.rulebook_id = :rulebook_id
              AND c.embedding IS NOT NULL
              AND 1 - (c.embedding <=> :query_embedding::vector) >= :threshold
            ORDER BY c.embedding <=> :query_embedding::vector
            LIMIT :top_k
        """)

        result = self.session.execute(
            sql,
            {
                "query_embedding": str(query_embedding),
                "rulebook_id": str(rulebook_id),
                "threshold": similarity_threshold,
                "top_k": top_k,
            },
        )

        return [
            SearchResult(
                chunk_id=row.chunk_id,
                rulebook_id=row.rulebook_id,
                rulebook_name=row.rulebook_name,
                rulebook_type=row.rulebook_type,
                game_name=row.game_name,
                page_number=row.page_number,
                text=row.text,
                section_title=row.section_title,
                similarity_score=row.similarity_score,
                page_image_path=row.page_image_path,
            )
            for row in result
        ]

    def results_to_context(self, results: list[SearchResult]) -> list[ContextChunk]:
        """Convert search results to context chunks for AI.

        Args:
            results: List of search results

        Returns:
            List of ContextChunk objects for AI provider
        """
        return [
            ContextChunk(
                text=r.text,
                rulebook_name=r.rulebook_name,
                rulebook_type=r.rulebook_type,
                page_number=r.page_number,
                section_title=r.section_title,
                chunk_id=str(r.chunk_id),
                similarity_score=r.similarity_score,
            )
            for r in results
        ]

    def get_page_images_for_results(
        self,
        results: list[SearchResult],
    ) -> dict[tuple[UUID, int], str]:
        """Get page image paths for search results.

        Args:
            results: List of search results

        Returns:
            Dict mapping (rulebook_id, page_number) to image path
        """
        page_images = {}
        for r in results:
            if r.page_image_path:
                key = (r.rulebook_id, r.page_number)
                if key not in page_images:
                    page_images[key] = r.page_image_path
        return page_images

    def get_unique_pages(
        self,
        results: list[SearchResult],
    ) -> list[tuple[str, str, int, str | None]]:
        """Get unique pages from search results.

        Args:
            results: List of search results

        Returns:
            List of (rulebook_name, rulebook_type, page_number, image_path) tuples
        """
        seen = set()
        pages = []
        for r in results:
            key = (r.rulebook_id, r.page_number)
            if key not in seen:
                seen.add(key)
                pages.append(
                    (r.rulebook_name, r.rulebook_type, r.page_number, r.page_image_path)
                )
        return pages

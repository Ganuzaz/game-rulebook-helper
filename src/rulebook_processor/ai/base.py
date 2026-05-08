"""Abstract base class for AI providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SourceReference:
    """Reference to a source in a rulebook."""

    rulebook_name: str
    rulebook_type: str
    page_number: int
    section_title: str | None = None
    text_snippet: str | None = None
    chunk_id: str | None = None


@dataclass
class AIResponse:
    """Response from an AI provider."""

    answer: str
    sources: list[SourceReference] = field(default_factory=list)
    confidence: float | None = None
    raw_response: dict[str, Any] | None = None


@dataclass
class ContextChunk:
    """A chunk of context provided to the AI."""

    text: str
    rulebook_name: str
    rulebook_type: str
    page_number: int
    section_title: str | None = None
    chunk_id: str | None = None
    similarity_score: float | None = None


class AIProvider(ABC):
    """Abstract base class for AI providers.

    This allows swapping between different AI providers (Anthropic, OpenAI, Ollama)
    without changing the application code.
    """

    @abstractmethod
    async def generate_response(
        self,
        query: str,
        context: list[ContextChunk],
        game_name: str | None = None,
        system_prompt: str | None = None,
    ) -> AIResponse:
        """Generate a response to a query given relevant context.

        Args:
            query: The user's question about game rules
            context: List of relevant text chunks from the rulebook(s)
            game_name: Name of the game being queried
            system_prompt: Optional custom system prompt

        Returns:
            AIResponse with the answer and source references
        """
        pass

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if the AI provider is available and configured."""
        pass

    def get_default_system_prompt(self, game_name: str | None = None) -> str:
        """Get the default system prompt for rule queries.

        Args:
            game_name: Optional game name to include in the prompt

        Returns:
            The system prompt string
        """
        game_context = f" for {game_name}" if game_name else ""

        return f"""You are a helpful board game rules assistant{game_context}. Your role is to answer questions about game rules accurately and clearly.

When answering questions:
1. Base your answers ONLY on the provided rulebook excerpts
2. If the answer is found in the rules, cite the specific page and section
3. If multiple rulebooks are relevant (base rules, errata, FAQ), prioritize in this order: FAQ > Errata > Base Rules (newer clarifications take precedence)
4. If the rules don't clearly address the question, say so and provide the most relevant rule that might apply
5. Be concise but complete
6. If there's ambiguity in the rules, acknowledge it and explain the most common interpretation

Format your response as follows:
- Start with a direct answer to the question
- Follow with the relevant rule citation(s)
- If applicable, add any helpful context or common interpretations

Remember: Only answer based on the provided context. Do not make up rules or guess."""

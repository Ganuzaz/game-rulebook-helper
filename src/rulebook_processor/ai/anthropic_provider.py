"""Anthropic Claude AI provider implementation."""

import os
from typing import Any

import anthropic

from .base import AIProvider, AIResponse, ContextChunk, SourceReference


class AnthropicProvider(AIProvider):
    """AI provider using Anthropic's Claude models."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "claude-sonnet-4-20250514",
        max_tokens: int = 2048,
    ):
        """Initialize the Anthropic provider.

        Args:
            api_key: Anthropic API key (default: from ANTHROPIC_API_KEY env var)
            model: Model to use (default: claude-sonnet-4-20250514)
            max_tokens: Maximum tokens in response
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.model = model
        self.max_tokens = max_tokens

        if self.api_key:
            self.client = anthropic.Anthropic(api_key=self.api_key)
        else:
            self.client = None

    async def is_available(self) -> bool:
        """Check if the Anthropic API is available."""
        if not self.client:
            return False

        try:
            # Simple test to verify API key works
            # We don't actually make a request, just check if client is configured
            return True
        except Exception:
            return False

    async def generate_response(
        self,
        query: str,
        context: list[ContextChunk],
        game_name: str | None = None,
        system_prompt: str | None = None,
    ) -> AIResponse:
        """Generate a response using Claude.

        Args:
            query: The user's question
            context: Relevant rulebook chunks
            game_name: Name of the game
            system_prompt: Custom system prompt (optional)

        Returns:
            AIResponse with answer and sources
        """
        if not self.client:
            raise ValueError("Anthropic API key not configured")

        # Build the system prompt
        if system_prompt is None:
            system_prompt = self.get_default_system_prompt(game_name)

        # Format context for the prompt
        context_text = self._format_context(context)

        # Build the user message
        user_message = f"""Here are the relevant excerpts from the rulebook(s):

{context_text}

---

User Question: {query}

Please answer the question based on the rulebook excerpts provided above. Include page references for your answer."""

        # Make the API call
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_message}
            ],
        )

        # Extract the response text
        answer = response.content[0].text

        # Build source references from context
        sources = self._extract_sources(context)

        return AIResponse(
            answer=answer,
            sources=sources,
            raw_response=self._response_to_dict(response),
        )

    def _format_context(self, context: list[ContextChunk]) -> str:
        """Format context chunks for the prompt."""
        if not context:
            return "No relevant rulebook excerpts found."

        formatted_parts = []
        for i, chunk in enumerate(context, 1):
            header = f"[{chunk.rulebook_name}"
            if chunk.rulebook_type and chunk.rulebook_type != "base":
                header += f" ({chunk.rulebook_type.upper()})"
            header += f", Page {chunk.page_number}"
            if chunk.section_title:
                header += f", Section: {chunk.section_title}"
            header += "]"

            formatted_parts.append(f"{header}\n{chunk.text}")

        return "\n\n---\n\n".join(formatted_parts)

    def _extract_sources(self, context: list[ContextChunk]) -> list[SourceReference]:
        """Extract source references from context chunks."""
        sources = []
        seen = set()  # Avoid duplicate sources

        for chunk in context:
            key = (chunk.rulebook_name, chunk.page_number)
            if key not in seen:
                seen.add(key)
                sources.append(
                    SourceReference(
                        rulebook_name=chunk.rulebook_name,
                        rulebook_type=chunk.rulebook_type,
                        page_number=chunk.page_number,
                        section_title=chunk.section_title,
                        text_snippet=chunk.text[:200] if chunk.text else None,
                        chunk_id=chunk.chunk_id,
                    )
                )

        return sources

    def _response_to_dict(self, response: Any) -> dict[str, Any]:
        """Convert Anthropic response to dictionary."""
        return {
            "id": response.id,
            "model": response.model,
            "type": response.type,
            "role": response.role,
            "stop_reason": response.stop_reason,
            "usage": {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            },
        }


def get_anthropic_provider(
    api_key: str | None = None,
    model: str = "claude-sonnet-4-20250514",
) -> AnthropicProvider:
    """Factory function to create an Anthropic provider.

    Args:
        api_key: Optional API key (uses env var if not provided)
        model: Model to use

    Returns:
        Configured AnthropicProvider instance
    """
    return AnthropicProvider(api_key=api_key, model=model)

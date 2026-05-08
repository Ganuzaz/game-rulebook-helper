"""Claude Vision OCR provider for high-quality text extraction."""

import base64
import os
import time
from dataclasses import dataclass
from typing import Optional, Any

import anthropic

from .base import OCRProvider


@dataclass
class OCRResult:
    """Result from OCR processing with metadata."""
    text: str
    success: bool
    provider: str
    model: str | None = None
    prompt: str | None = None
    image_size_bytes: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_estimate: float | None = None
    processing_time_ms: int | None = None
    raw_response: dict[str, Any] | None = None
    error_message: str | None = None


class ClaudeVisionOCR(OCRProvider):
    """OCR provider using Claude's vision capabilities.

    This provides much higher quality text extraction than traditional OCR,
    especially for:
    - Complex layouts (multi-column, tables)
    - Stylized text and fonts
    - Mixed content (text + diagrams)
    - Board game rulebooks with special formatting
    """

    EXTRACTION_PROMPT = """Extract ALL text from this image exactly as it appears.

Instructions:
- Preserve the original structure and formatting as much as possible
- Include headers, bullet points, numbered lists
- Preserve paragraph breaks
- For tables, format them clearly with columns aligned
- Include any captions or labels
- Skip decorative elements, logos, and pure images
- If text is unclear, make your best attempt and mark uncertain parts with [?]

Output the extracted text only, no commentary."""

    # Pricing per 1M tokens (as of 2024)
    PRICING = {
        "claude-sonnet-4-20250514": {"input": 3.0, "output": 15.0},
        "claude-3-5-sonnet-20241022": {"input": 3.0, "output": 15.0},
        "claude-3-haiku-20240307": {"input": 0.25, "output": 1.25},
    }

    def __init__(self, api_key: Optional[str] = None, model: str = "claude-sonnet-4-20250514"):
        """Initialize Claude Vision OCR.

        Args:
            api_key: Anthropic API key (defaults to ANTHROPIC_API_KEY env var)
            model: Claude model to use (default: claude-sonnet-4-20250514 for speed/cost balance)
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Anthropic API key required. Set ANTHROPIC_API_KEY environment variable."
            )
        self.model = model
        self.client = anthropic.Anthropic(api_key=self.api_key)

    @property
    def name(self) -> str:
        return "claude-vision"

    def _calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Calculate estimated cost based on token usage."""
        pricing = self.PRICING.get(self.model, {"input": 3.0, "output": 15.0})
        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]
        return input_cost + output_cost

    async def extract_text(self, image_bytes: bytes) -> str:
        """Extract text from image using Claude Vision (async)."""
        # Claude's Python SDK doesn't have native async, so we use sync
        return self.extract_text_sync(image_bytes)

    def extract_text_sync(self, image_bytes: bytes) -> str:
        """Extract text from image using Claude Vision."""
        result = self.extract_text_with_metadata(image_bytes)
        return result.text

    def extract_text_with_metadata(self, image_bytes: bytes) -> OCRResult:
        """Extract text from image with full metadata for logging.

        Returns:
            OCRResult with text, token usage, cost estimate, and raw response
        """
        start_time = time.time()

        try:
            # Encode image to base64
            image_base64 = base64.standard_b64encode(image_bytes).decode("utf-8")

            # Determine media type (assume PNG for simplicity, Claude handles both)
            media_type = "image/png"
            if image_bytes[:3] == b'\xff\xd8\xff':
                media_type = "image/jpeg"

            # Call Claude with vision
            message = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": media_type,
                                    "data": image_base64,
                                },
                            },
                            {
                                "type": "text",
                                "text": self.EXTRACTION_PROMPT,
                            },
                        ],
                    }
                ],
            )

            processing_time_ms = int((time.time() - start_time) * 1000)

            # Extract text from response
            extracted_text = ""
            if message.content and len(message.content) > 0:
                extracted_text = message.content[0].text

            # Get token usage
            input_tokens = message.usage.input_tokens if message.usage else None
            output_tokens = message.usage.output_tokens if message.usage else None

            # Calculate cost
            cost_estimate = None
            if input_tokens and output_tokens:
                cost_estimate = self._calculate_cost(input_tokens, output_tokens)

            # Build raw response for logging
            raw_response = {
                "id": message.id,
                "model": message.model,
                "type": message.type,
                "role": message.role,
                "stop_reason": message.stop_reason,
                "usage": {
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                } if message.usage else None,
                "content": [
                    {"type": c.type, "text": c.text if hasattr(c, 'text') else None}
                    for c in message.content
                ] if message.content else None,
            }

            return OCRResult(
                text=extracted_text,
                success=True,
                provider=self.name,
                model=self.model,
                prompt=self.EXTRACTION_PROMPT,
                image_size_bytes=len(image_bytes),
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_estimate=cost_estimate,
                processing_time_ms=processing_time_ms,
                raw_response=raw_response,
                error_message=None,
            )

        except Exception as e:
            processing_time_ms = int((time.time() - start_time) * 1000)
            error_msg = str(e)
            print(f"Claude Vision OCR error: {error_msg}")

            return OCRResult(
                text="",
                success=False,
                provider=self.name,
                model=self.model,
                prompt=self.EXTRACTION_PROMPT,
                image_size_bytes=len(image_bytes),
                input_tokens=None,
                output_tokens=None,
                cost_estimate=None,
                processing_time_ms=processing_time_ms,
                raw_response=None,
                error_message=error_msg,
            )

    def extract_text_with_structure(self, image_bytes: bytes) -> dict:
        """Extract text with additional structure information.

        Returns a dict with:
        - text: The extracted text
        - sections: Detected section headers
        - has_table: Whether tables were detected
        - confidence: Extraction confidence
        """
        try:
            image_base64 = base64.standard_b64encode(image_bytes).decode("utf-8")

            media_type = "image/png"
            if image_bytes[:3] == b'\xff\xd8\xff':
                media_type = "image/jpeg"

            structured_prompt = """Analyze this rulebook page and extract the text with structure.

Return a JSON object with:
{
    "text": "The full extracted text with formatting preserved",
    "sections": ["List of section headers found"],
    "has_table": true/false,
    "has_numbered_rules": true/false,
    "has_bullet_list": true/false
}

Extract ALL text accurately. For tables, format as aligned columns."""

            message = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": media_type,
                                    "data": image_base64,
                                },
                            },
                            {
                                "type": "text",
                                "text": structured_prompt,
                            },
                        ],
                    }
                ],
            )

            if message.content and len(message.content) > 0:
                import json
                try:
                    # Try to parse as JSON
                    response_text = message.content[0].text
                    # Handle markdown code blocks
                    if "```json" in response_text:
                        response_text = response_text.split("```json")[1].split("```")[0]
                    elif "```" in response_text:
                        response_text = response_text.split("```")[1].split("```")[0]
                    return json.loads(response_text)
                except json.JSONDecodeError:
                    # Fall back to plain text
                    return {
                        "text": message.content[0].text,
                        "sections": [],
                        "has_table": False,
                        "has_numbered_rules": False,
                        "has_bullet_list": False,
                    }

            return {"text": "", "sections": [], "has_table": False}

        except Exception as e:
            print(f"Claude Vision structured extraction error: {e}")
            return {"text": "", "sections": [], "has_table": False}

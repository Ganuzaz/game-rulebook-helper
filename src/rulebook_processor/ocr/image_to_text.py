"""Convert images to text representations (ASCII art and descriptions)."""

import io
from typing import Optional


def image_to_ascii(
    image_bytes: bytes,
    width: int = 80,
    charset: str = "simple",
) -> str:
    """Convert an image to ASCII art.

    Args:
        image_bytes: Raw image bytes
        width: Width of ASCII output in characters
        charset: Character set to use ("simple", "detailed", or "blocks")

    Returns:
        ASCII art representation of the image
    """
    try:
        from PIL import Image

        # Character sets from dark to light
        CHARSETS = {
            "simple": " .:-=+*#%@",
            "detailed": " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
            "blocks": " ░▒▓█",
        }

        chars = CHARSETS.get(charset, CHARSETS["simple"])

        img = Image.open(io.BytesIO(image_bytes))

        # Convert to grayscale
        img = img.convert("L")

        # Calculate height to maintain aspect ratio
        # ASCII characters are taller than wide, so we adjust
        aspect_ratio = img.height / img.width
        height = int(width * aspect_ratio * 0.5)  # 0.5 for character aspect ratio

        # Resize image
        img = img.resize((width, height), Image.Resampling.LANCZOS)

        # Convert pixels to ASCII
        pixels = list(img.getdata())
        ascii_lines = []

        for y in range(height):
            line = ""
            for x in range(width):
                pixel = pixels[y * width + x]
                # Map pixel value (0-255) to character index
                char_idx = int(pixel / 256 * len(chars))
                char_idx = min(char_idx, len(chars) - 1)
                line += chars[char_idx]
            ascii_lines.append(line)

        return "\n".join(ascii_lines)

    except Exception as e:
        return f"[ASCII conversion error: {e}]"


def describe_image_with_ai(
    image_bytes: bytes,
    context: str = "board game rulebook",
) -> str:
    """Describe an image using Claude Vision.

    Args:
        image_bytes: Raw image bytes
        context: Context about where the image is from

    Returns:
        Text description of the image
    """
    import base64
    import os

    try:
        import anthropic

        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            return "[Image description unavailable - no API key]"

        client = anthropic.Anthropic(api_key=api_key)

        # Encode image
        image_base64 = base64.standard_b64encode(image_bytes).decode("utf-8")

        # Detect media type
        media_type = "image/png"
        if image_bytes[:3] == b'\xff\xd8\xff':
            media_type = "image/jpeg"

        prompt = f"""This image is from a {context}. Describe what it shows in a way that would help someone understand the game rules or mechanics being illustrated.

Focus on:
- What game elements are shown (pieces, cards, board sections, etc.)
- Any positions, movements, or relationships being demonstrated
- Numbers, symbols, or text visible in the image
- The purpose of this diagram (setup, example play, component reference, etc.)

Be concise but thorough. If this appears to be decorative art rather than instructional, note that briefly."""

        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=500,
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
                            "text": prompt,
                        },
                    ],
                }
            ],
        )

        if message.content and len(message.content) > 0:
            return message.content[0].text

        return "[No description generated]"

    except Exception as e:
        return f"[Image description error: {e}]"


def image_to_text_representation(
    image_bytes: bytes,
    include_ascii: bool = True,
    include_description: bool = False,
    ascii_width: int = 60,
    context: str = "board game rulebook",
) -> str:
    """Convert an image to a text representation.

    Args:
        image_bytes: Raw image bytes
        include_ascii: Include ASCII art representation
        include_description: Include AI description (requires API key)
        ascii_width: Width of ASCII art
        context: Context for AI description

    Returns:
        Text representation of the image
    """
    parts = []

    if include_ascii:
        ascii_art = image_to_ascii(image_bytes, width=ascii_width, charset="simple")
        parts.append(f"[IMAGE ASCII ART]\n{ascii_art}\n[/IMAGE]")

    if include_description:
        description = describe_image_with_ai(image_bytes, context=context)
        parts.append(f"[IMAGE DESCRIPTION]\n{description}\n[/IMAGE DESCRIPTION]")

    if not parts:
        return "[IMAGE]"

    return "\n\n".join(parts)

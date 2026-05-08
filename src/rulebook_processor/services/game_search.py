"""Game search service for fetching game images."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlparse

import httpx


@dataclass
class GameSearchResult:
    """Result from a game search."""

    name: str
    thumbnail_url: Optional[str]
    image_url: Optional[str]
    source: str = "url"  # 'url', 'upload', 'search'

    def __str__(self) -> str:
        return self.name


class GameSearchService:
    """Service for fetching and storing game images.

    Supports:
    - Direct URL input
    - File upload
    - Web image search (via DuckDuckGo)
    """

    LOGO_DIR = Path("output/game_logos")
    DDG_SEARCH_URL = "https://duckduckgo.com/"

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    }

    def __init__(self):
        """Initialize the search service."""
        self.LOGO_DIR.mkdir(parents=True, exist_ok=True)

    async def search_images(self, query: str, limit: int = 8) -> list[dict]:
        """Search for game images using DuckDuckGo.

        Args:
            query: Search query (e.g., "Catan board game logo")
            limit: Maximum number of results

        Returns:
            List of dicts with 'url' and 'thumbnail' keys
        """
        if not query or len(query) < 2:
            return []

        try:
            # Use DuckDuckGo instant answers for images
            search_query = f"{query} board game box"
            async with httpx.AsyncClient(timeout=10.0, headers=self.HEADERS) as client:
                # Get vqd token first
                response = await client.get(
                    self.DDG_SEARCH_URL,
                    params={"q": search_query},
                )

                # Extract vqd token from response
                vqd_match = re.search(r'vqd="([^"]+)"', response.text)
                if not vqd_match:
                    vqd_match = re.search(r"vqd=([^&]+)", response.text)

                if not vqd_match:
                    return []

                vqd = vqd_match.group(1)

                # Search images
                img_response = await client.get(
                    "https://duckduckgo.com/i.js",
                    params={
                        "l": "us-en",
                        "o": "json",
                        "q": search_query,
                        "vqd": vqd,
                        "f": ",,,,,",
                        "p": "1",
                    },
                )

                if img_response.status_code == 200:
                    data = img_response.json()
                    results = []
                    for item in data.get("results", [])[:limit]:
                        results.append({
                            "url": item.get("image"),
                            "thumbnail": item.get("thumbnail"),
                            "title": item.get("title", ""),
                        })
                    return results

        except Exception as e:
            print(f"Image search error: {e}")

        return []

    async def download_logo(
        self,
        image_url: str,
        game_name: str,
    ) -> Optional[str]:
        """Download a game logo/image and save it locally.

        Args:
            image_url: URL of the image to download
            game_name: Name of the game (for filename)

        Returns:
            Path to the saved image, or None if failed
        """
        if not image_url:
            return None

        try:
            async with httpx.AsyncClient(
                timeout=30.0, follow_redirects=True, headers=self.HEADERS
            ) as client:
                response = await client.get(image_url)
                response.raise_for_status()

                # Determine file extension from content-type or URL
                content_type = response.headers.get("content-type", "")
                if "png" in content_type or image_url.lower().endswith(".png"):
                    ext = "png"
                elif "gif" in content_type or image_url.lower().endswith(".gif"):
                    ext = "gif"
                elif "webp" in content_type or image_url.lower().endswith(".webp"):
                    ext = "webp"
                else:
                    ext = "jpg"

                # Create safe filename
                safe_name = re.sub(r"[^\w\-]", "_", game_name.lower())
                filename = f"{safe_name}.{ext}"
                filepath = self.LOGO_DIR / filename

                # Save image
                with open(filepath, "wb") as f:
                    f.write(response.content)

                return str(filepath)

        except Exception as e:
            print(f"Logo download error: {e}")
            return None

    async def download_from_url(self, url: str, game_name: str) -> Optional[str]:
        """Download an image from a direct URL.

        Args:
            url: Direct URL to the image
            game_name: Name of the game

        Returns:
            Path to saved image or None
        """
        # Validate URL
        try:
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                return None
        except Exception:
            return None

        return await self.download_logo(url, game_name)

    def save_uploaded_logo(self, file_bytes: bytes, game_name: str, extension: str = "png") -> Optional[str]:
        """Save an uploaded logo file.

        Args:
            file_bytes: Raw file bytes
            game_name: Name of the game
            extension: File extension

        Returns:
            Path to saved image or None
        """
        try:
            safe_name = re.sub(r"[^\w\-]", "_", game_name.lower())
            filename = f"{safe_name}.{extension}"
            filepath = self.LOGO_DIR / filename

            with open(filepath, "wb") as f:
                f.write(file_bytes)

            return str(filepath)
        except Exception as e:
            print(f"Save upload error: {e}")
            return None

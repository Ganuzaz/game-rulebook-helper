"""Image extraction functionality from PDF pages."""

import fitz
from pathlib import Path
from typing import List, Optional
from PIL import Image
import io
from datetime import datetime
import hashlib

from .models import ImageMetadata, Position
from .config import ImageConfig


class ImageExtractor:
    """Handles image extraction from PDFs."""

    def __init__(self, config: ImageConfig):
        """Initialize image extractor.

        Args:
            config: ImageConfig object with extraction settings
        """
        self.config = config
        self.image_counter = 0

        # Ensure output directory exists
        self.config.output_dir.mkdir(parents=True, exist_ok=True)

    def extract_images_from_page(
        self,
        page: fitz.Page,
        page_num: int,
        doc: fitz.Document
    ) -> List[ImageMetadata]:
        """Extract all images from a page.

        Args:
            page: PyMuPDF Page object
            page_num: Page number (0-indexed)
            doc: PyMuPDF Document object

        Returns:
            List of ImageMetadata objects for extracted images
        """
        if not self.config.extract_images:
            return []

        images_metadata = []
        image_list = page.get_images(full=True)

        for img_index, img_info in enumerate(image_list):
            try:
                metadata = self._extract_single_image(
                    doc=doc,
                    page=page,
                    page_num=page_num,
                    img_info=img_info,
                    img_index=img_index
                )
                if metadata:
                    images_metadata.append(metadata)
            except Exception as e:
                print(f"Warning: Error extracting image {img_index} from page {page_num}: {e}")
                continue

        return images_metadata

    def _extract_single_image(
        self,
        doc: fitz.Document,
        page: fitz.Page,
        page_num: int,
        img_info: tuple,
        img_index: int
    ) -> Optional[ImageMetadata]:
        """Extract a single image and return its metadata.

        Args:
            doc: PyMuPDF Document object
            page: PyMuPDF Page object
            page_num: Page number (0-indexed)
            img_info: Image info tuple from PyMuPDF
            img_index: Index of image on page

        Returns:
            ImageMetadata object or None if image doesn't meet criteria
        """
        xref = img_info[0]

        # Extract base image from PDF
        base_image = doc.extract_image(xref)
        image_bytes = base_image["image"]
        image_ext = base_image["ext"]

        # Load image to check dimensions
        pil_image = Image.open(io.BytesIO(image_bytes))
        width, height = pil_image.size

        # Apply size filters
        if width < self.config.min_width or height < self.config.min_height:
            return None

        # Get image position on page
        img_rects = page.get_image_rects(xref)
        if not img_rects:
            # Default position if not found
            position = Position(x0=0, y0=0, x1=width, y1=height)
        else:
            rect = img_rects[0]  # Use first occurrence
            position = Position(x0=rect.x0, y0=rect.y0, x1=rect.x1, y1=rect.y1)

        # Generate unique image ID
        image_id = self._generate_image_id(page_num, img_index, image_bytes)

        # Determine output format
        output_format = self.config.image_format
        if output_format == "jpeg":
            ext = "jpg"
        else:
            ext = "png"

        # Save image
        filename = f"img_{image_id}.{ext}"
        file_path = self.config.output_dir / filename

        # Convert and save with desired format
        if output_format == "jpeg":
            # Convert to RGB if necessary (JPEG doesn't support transparency)
            if pil_image.mode in ('RGBA', 'LA', 'P'):
                rgb_image = Image.new('RGB', pil_image.size, (255, 255, 255))
                if pil_image.mode == 'RGBA':
                    rgb_image.paste(pil_image, mask=pil_image.split()[-1])
                else:
                    rgb_image.paste(pil_image)
                pil_image = rgb_image
            pil_image.save(file_path, 'JPEG', quality=self.config.jpeg_quality)
        else:
            pil_image.save(file_path, 'PNG')

        # Get file size
        size_bytes = file_path.stat().st_size

        # Create metadata
        metadata = ImageMetadata(
            image_id=image_id,
            file_path=str(file_path.absolute()),
            page_number=page_num,
            position=position,
            width=width,
            height=height,
            format=output_format.upper(),
            size_bytes=size_bytes,
            extraction_timestamp=datetime.utcnow()
        )

        # Optional: Add semantic classification
        if self.config.detect_diagrams:
            metadata.is_diagram = self._is_diagram(pil_image)

        if self.config.detect_decorative:
            metadata.is_decorative = self._is_decorative(pil_image, width, height)

        return metadata

    @staticmethod
    def _generate_image_id(page_num: int, img_index: int, image_bytes: bytes) -> str:
        """Generate unique image ID.

        Args:
            page_num: Page number
            img_index: Image index on page
            image_bytes: Image binary data

        Returns:
            Unique image identifier string
        """
        # Hash image content for uniqueness
        img_hash = hashlib.md5(image_bytes).hexdigest()[:8]
        return f"p{page_num}_i{img_index}_{img_hash}"

    @staticmethod
    def _is_diagram(pil_image: Image.Image) -> bool:
        """Heuristic to detect if image is a diagram.

        This is a simple heuristic based on color complexity.
        Can be enhanced with ML models.

        Args:
            pil_image: PIL Image object

        Returns:
            True if image appears to be a diagram
        """
        try:
            # Convert to palette mode and check unique colors
            # Diagrams often have limited color palettes
            palette_img = pil_image.convert('P', palette=Image.ADAPTIVE, colors=16)
            colors = palette_img.getcolors()
            if colors:
                return len(colors) < 50  # Arbitrary threshold
            return False
        except Exception:
            return False

    @staticmethod
    def _is_decorative(pil_image: Image.Image, width: int, height: int) -> bool:
        """Heuristic to detect decorative images (icons, bullets, etc.).

        Args:
            pil_image: PIL Image object
            width: Image width
            height: Image height

        Returns:
            True if image appears to be decorative
        """
        # Decorative images are typically very small
        return width < 100 and height < 100

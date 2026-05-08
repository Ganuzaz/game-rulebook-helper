"""Image preprocessing for better OCR results."""

import io
from typing import Optional, Tuple

import fitz


def preprocess_for_ocr(
    image_bytes: bytes,
    target_dpi: int = 300,
    grayscale: bool = True,
    increase_contrast: bool = True,
    denoise: bool = True,
) -> bytes:
    """Preprocess an image for better OCR results.

    Args:
        image_bytes: Raw image bytes
        target_dpi: Target DPI (higher = better OCR, slower)
        grayscale: Convert to grayscale
        increase_contrast: Increase contrast for better text visibility
        denoise: Apply denoising

    Returns:
        Preprocessed image bytes (PNG format)
    """
    try:
        # Load image with PIL for preprocessing
        from PIL import Image, ImageEnhance, ImageFilter

        img = Image.open(io.BytesIO(image_bytes))

        # Convert to RGB if needed (handles RGBA, P mode, etc.)
        if img.mode not in ('RGB', 'L'):
            img = img.convert('RGB')

        # Upscale if image is low resolution
        width, height = img.size
        min_dimension = min(width, height)
        if min_dimension < 1000:
            scale = 1500 / min_dimension
            new_size = (int(width * scale), int(height * scale))
            img = img.resize(new_size, Image.Resampling.LANCZOS)

        # Convert to grayscale
        if grayscale:
            img = img.convert('L')

        # Increase contrast
        if increase_contrast:
            enhancer = ImageEnhance.Contrast(img)
            img = enhancer.enhance(1.5)  # 1.5x contrast

            # Also increase sharpness
            enhancer = ImageEnhance.Sharpness(img)
            img = enhancer.enhance(1.3)

        # Denoise (slight blur then sharpen to reduce noise)
        if denoise:
            # Median filter removes salt-and-pepper noise
            img = img.filter(ImageFilter.MedianFilter(size=3))

        # Convert back to bytes
        output = io.BytesIO()
        img.save(output, format='PNG', dpi=(target_dpi, target_dpi))
        return output.getvalue()

    except ImportError:
        print("PIL not available, returning original image")
        return image_bytes
    except Exception as e:
        print(f"Preprocessing error: {e}")
        return image_bytes


def preprocess_page_for_ocr(
    page: "fitz.Page",
    zoom: float = 2.0,
    grayscale: bool = True,
    increase_contrast: bool = True,
) -> bytes:
    """Preprocess a PDF page for OCR.

    Args:
        page: PyMuPDF page object
        zoom: Zoom factor (2.0 = 144 DPI from 72 DPI base)
        grayscale: Convert to grayscale
        increase_contrast: Increase contrast

    Returns:
        Preprocessed image bytes
    """
    # Render page at higher resolution
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, alpha=False)

    # Get raw image bytes
    image_bytes = pix.tobytes("png")

    # Apply preprocessing
    return preprocess_for_ocr(
        image_bytes,
        target_dpi=int(72 * zoom),
        grayscale=grayscale,
        increase_contrast=increase_contrast,
        denoise=True,
    )


def adaptive_threshold(image_bytes: bytes) -> bytes:
    """Apply adaptive thresholding for very low quality scans.

    This converts the image to pure black and white using adaptive
    thresholding, which works better for uneven lighting.

    Args:
        image_bytes: Input image bytes

    Returns:
        Thresholded image bytes
    """
    try:
        from PIL import Image
        import io

        img = Image.open(io.BytesIO(image_bytes))

        # Convert to grayscale
        if img.mode != 'L':
            img = img.convert('L')

        # Apply simple threshold (PIL doesn't have adaptive, but this works OK)
        # For better results, use OpenCV's adaptiveThreshold
        threshold = 128
        img = img.point(lambda x: 255 if x > threshold else 0, mode='1')

        # Convert back to grayscale for OCR
        img = img.convert('L')

        output = io.BytesIO()
        img.save(output, format='PNG')
        return output.getvalue()

    except Exception as e:
        print(f"Threshold error: {e}")
        return image_bytes


def extract_dual_color_text(image_bytes: bytes) -> Tuple[bytes, bytes]:
    """Extract both black-on-white and white-on-black text regions.

    Many rulebooks have mixed text colors (black text on light backgrounds
    AND white text on dark backgrounds like sidebars). This function
    creates two versions of the image:
    1. Normal - for black text on light backgrounds
    2. Inverted - for white text on dark backgrounds

    Args:
        image_bytes: Input image bytes

    Returns:
        Tuple of (normal_image_bytes, inverted_image_bytes)
    """
    try:
        from PIL import Image, ImageOps, ImageEnhance
        import io

        img = Image.open(io.BytesIO(image_bytes))

        # Convert to grayscale
        if img.mode != 'L':
            img = img.convert('L')

        # Enhance contrast for both versions
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.5)

        # Normal version (black text on white)
        normal = img.copy()
        normal_output = io.BytesIO()
        normal.save(normal_output, format='PNG')

        # Inverted version (for white text on dark backgrounds)
        inverted = ImageOps.invert(img)
        inverted_output = io.BytesIO()
        inverted.save(inverted_output, format='PNG')

        return normal_output.getvalue(), inverted_output.getvalue()

    except Exception as e:
        print(f"Dual color extraction error: {e}")
        return image_bytes, image_bytes


def create_combined_ocr_image(image_bytes: bytes) -> bytes:
    """Create a single image optimized for OCR with both text colors.

    This function enhances contrast and handles mixed text colors.
    NOTE: Output is RGB because PyMuPDF OCR doesn't work well with grayscale.

    Args:
        image_bytes: Input image bytes

    Returns:
        Processed image bytes optimized for OCR (RGB format)
    """
    try:
        from PIL import Image, ImageEnhance, ImageFilter
        import io

        img = Image.open(io.BytesIO(image_bytes))

        # Convert to RGB if needed
        if img.mode != 'RGB':
            img = img.convert('RGB')

        # Enhance contrast
        enhancer = ImageEnhance.Contrast(img)
        result = enhancer.enhance(1.4)

        # Sharpen for cleaner text edges
        result = result.filter(ImageFilter.SHARPEN)

        output = io.BytesIO()
        result.save(output, format='PNG')
        return output.getvalue()

    except Exception as e:
        print(f"Combined OCR image error: {e}")
        return image_bytes


def preprocess_rulebook_page(
    image_bytes: bytes,
    handle_dual_colors: bool = True,
    high_contrast: bool = True,
) -> bytes:
    """Comprehensive preprocessing for rulebook pages.

    This is the recommended preprocessing for board game rulebooks which
    often have:
    - Mixed text colors (black and white)
    - Complex layouts
    - Decorative backgrounds

    NOTE: Output is RGB format because PyMuPDF OCR requires RGB images.

    Args:
        image_bytes: Input image bytes
        handle_dual_colors: Handle both black and white text
        high_contrast: Apply high contrast enhancement

    Returns:
        Preprocessed image bytes (RGB format)
    """
    try:
        from PIL import Image, ImageEnhance, ImageFilter
        import io

        img = Image.open(io.BytesIO(image_bytes))

        # Convert to RGB (required for PyMuPDF OCR)
        if img.mode != 'RGB':
            img = img.convert('RGB')

        # Only upscale very small images (below 800px)
        # Most PDF renders at 2x zoom are already large enough
        width, height = img.size
        if min(width, height) < 800:
            scale = 1000 / min(width, height)
            new_size = (int(width * scale), int(height * scale))
            img = img.resize(new_size, Image.Resampling.LANCZOS)

        if handle_dual_colors:
            # Use the combined approach - enhances contrast
            output = io.BytesIO()
            img.save(output, format='PNG')
            return create_combined_ocr_image(output.getvalue())
        else:
            # Simple high contrast processing
            if high_contrast:
                enhancer = ImageEnhance.Contrast(img)
                img = enhancer.enhance(1.5)

                enhancer = ImageEnhance.Sharpness(img)
                img = enhancer.enhance(1.3)

            output = io.BytesIO()
            img.save(output, format='PNG')
            return output.getvalue()

    except Exception as e:
        print(f"Rulebook preprocessing error: {e}")
        return image_bytes

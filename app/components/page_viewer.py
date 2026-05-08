"""Page image viewer component."""

import streamlit as st
from pathlib import Path


def render_page_viewer(page_images: list[dict], max_images: int = 3):
    """Render page images from rulebooks.

    Args:
        page_images: List of dicts with 'path', 'rulebook_name', 'page_number'
        max_images: Maximum number of images to show initially
    """
    if not page_images:
        return

    st.markdown("**📄 Referenced Pages:**")

    # Limit initial display
    show_images = page_images[:max_images]
    remaining = len(page_images) - max_images

    # Create columns for images
    cols = st.columns(min(len(show_images), 3))

    for idx, img_data in enumerate(show_images):
        with cols[idx % 3]:
            render_single_page(img_data)

    # Show more button
    if remaining > 0:
        if st.button(f"Show {remaining} more page(s)"):
            for img_data in page_images[max_images:]:
                render_single_page(img_data)


def render_single_page(img_data: dict):
    """Render a single page image.

    Args:
        img_data: Dict with 'path', 'rulebook_name', 'page_number'
    """
    path = Path(img_data["path"])
    rulebook_name = img_data.get("rulebook_name", "Unknown")
    page_number = img_data.get("page_number", "?")

    if path.exists():
        st.image(
            str(path),
            caption=f"{rulebook_name} - Page {page_number}",
            use_container_width=True,
        )
    else:
        st.warning(f"Image not found: {rulebook_name} Page {page_number}")


def render_page_carousel(page_images: list[dict]):
    """Render page images in a carousel-like view.

    Args:
        page_images: List of dicts with 'path', 'rulebook_name', 'page_number'
    """
    if not page_images:
        return

    if len(page_images) == 1:
        render_single_page(page_images[0])
        return

    # Create navigation
    if "page_viewer_index" not in st.session_state:
        st.session_state.page_viewer_index = 0

    current_idx = st.session_state.page_viewer_index

    # Navigation buttons
    col1, col2, col3 = st.columns([1, 3, 1])

    with col1:
        if st.button("◀️ Prev", disabled=current_idx == 0):
            st.session_state.page_viewer_index = max(0, current_idx - 1)
            st.rerun()

    with col2:
        st.write(f"Page {current_idx + 1} of {len(page_images)}")

    with col3:
        if st.button("Next ▶️", disabled=current_idx >= len(page_images) - 1):
            st.session_state.page_viewer_index = min(len(page_images) - 1, current_idx + 1)
            st.rerun()

    # Display current image
    render_single_page(page_images[current_idx])


def render_page_grid(page_images: list[dict], columns: int = 2):
    """Render page images in a grid layout.

    Args:
        page_images: List of dicts with 'path', 'rulebook_name', 'page_number'
        columns: Number of columns in the grid
    """
    if not page_images:
        return

    cols = st.columns(columns)

    for idx, img_data in enumerate(page_images):
        with cols[idx % columns]:
            render_single_page(img_data)

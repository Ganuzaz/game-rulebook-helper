"""OCR Comparison Component - Side-by-side view of page image and extracted chunks."""

import streamlit as st
from pathlib import Path
from uuid import UUID
import json


def render_ocr_comparison(
    rulebook_id: UUID,
    page_images,
    chunk_repo,
    page_image_repo,
    ocr_log_repo=None,
    key_prefix: str = "ocr_compare",
):
    """Render a side-by-side comparison of page images and OCR'd chunks.

    Args:
        rulebook_id: ID of the rulebook
        page_images: List of PageImage objects
        chunk_repo: ChunkRepository instance
        page_image_repo: PageImageRepository instance
        ocr_log_repo: OCRLogRepository instance (optional)
        key_prefix: Prefix for session state keys
    """
    if not page_images:
        st.info("No page images available for comparison")
        return

    st.subheader("🔍 OCR Comparison")
    st.caption("Compare the original page with extracted text chunks")

    # Page selector
    total_pages = len(page_images)

    col1, col2, col3 = st.columns([1, 3, 1])

    # Initialize current page in session state
    page_key = f"{key_prefix}_current_page"
    if page_key not in st.session_state:
        st.session_state[page_key] = 1

    current_page = st.session_state[page_key]

    with col1:
        if st.button("◀ Previous", disabled=current_page <= 1, key=f"{key_prefix}_prev"):
            st.session_state[page_key] = current_page - 1
            st.rerun()

    with col2:
        # Page number input
        new_page = st.number_input(
            "Page",
            min_value=1,
            max_value=total_pages,
            value=current_page,
            key=f"{key_prefix}_page_input",
            label_visibility="collapsed",
        )
        if new_page != current_page:
            st.session_state[page_key] = new_page
            st.rerun()

        st.caption(f"Page {current_page} of {total_pages}")

    with col3:
        if st.button("Next ▶", disabled=current_page >= total_pages, key=f"{key_prefix}_next"):
            st.session_state[page_key] = current_page + 1
            st.rerun()

    st.divider()

    # Get page image and chunks for current page
    page_image = None
    for img in page_images:
        if img.page_number == current_page:
            page_image = img
            break

    chunks = chunk_repo.get_by_page(rulebook_id, current_page)

    # Side-by-side layout
    col_image, col_text = st.columns([1, 1])

    with col_image:
        st.markdown("**📄 Original Page**")

        if page_image and Path(page_image.image_path).exists():
            st.image(
                str(page_image.image_path),
                use_container_width=True,
                caption=f"Page {current_page}",
            )
        else:
            st.warning(f"Page image not found for page {current_page}")

    with col_text:
        st.markdown(f"**📝 Extracted Text** ({len(chunks)} chunks)")

        if chunks:
            for i, chunk in enumerate(chunks):
                chunk_type = chunk.chunk_type or "text"
                section = f" - {chunk.section_title}" if chunk.section_title else ""

                with st.expander(
                    f"Chunk {i + 1}: {chunk_type}{section}",
                    expanded=(i == 0),  # Expand first chunk
                ):
                    st.text(chunk.text)

                    # Chunk stats
                    col1, col2 = st.columns(2)
                    with col1:
                        st.caption(f"📏 {len(chunk.text)} chars")
                    with col2:
                        has_embedding = "✓" if chunk.embedding is not None else "✗"
                        st.caption(f"🧠 Embedding: {has_embedding}")
        else:
            st.info("No chunks extracted for this page")
            st.caption("This could mean:")
            st.caption("• Page was skipped during processing")
            st.caption("• Page is a cover/blank page")
            st.caption("• OCR failed to extract text")

        # Show OCR log if available
        if ocr_log_repo:
            ocr_log = ocr_log_repo.get_latest_by_page(rulebook_id, current_page)
            if ocr_log:
                st.divider()
                st.markdown("**🔮 OCR Log**")

                # Summary metrics
                cols = st.columns(4)
                with cols[0]:
                    st.metric("Provider", ocr_log.provider)
                with cols[1]:
                    if ocr_log.processing_time_ms:
                        st.metric("Time", f"{ocr_log.processing_time_ms}ms")
                with cols[2]:
                    if ocr_log.input_tokens:
                        st.metric("Tokens In", ocr_log.input_tokens)
                with cols[3]:
                    if ocr_log.cost_estimate:
                        st.metric("Cost", f"${ocr_log.cost_estimate:.4f}")

                # Status
                if ocr_log.success:
                    st.success("✓ OCR Successful")
                else:
                    st.error(f"✗ OCR Failed: {ocr_log.error_message}")

                # Raw response details
                with st.expander("📋 OCR Details", expanded=False):
                    if ocr_log.model:
                        st.caption(f"**Model:** {ocr_log.model}")
                    if ocr_log.image_size_bytes:
                        st.caption(f"**Image Size:** {ocr_log.image_size_bytes:,} bytes")
                    if ocr_log.output_tokens:
                        st.caption(f"**Output Tokens:** {ocr_log.output_tokens}")
                    st.caption(f"**Logged:** {ocr_log.created_at.strftime('%Y-%m-%d %H:%M:%S')}")

                    # Prompt used
                    if ocr_log.prompt:
                        st.markdown("**Prompt:**")
                        st.code(ocr_log.prompt, language=None)

                    # Raw API response
                    if ocr_log.raw_response:
                        st.markdown("**Raw API Response:**")
                        st.json(ocr_log.raw_response)


def render_full_page_comparison(
    rulebook_id: UUID,
    chunk_repo,
    page_image_repo,
    ocr_log_repo=None,
    key_prefix: str = "full_compare",
):
    """Render a full-page comparison view with navigation.

    This is a standalone component that fetches its own data.

    Args:
        rulebook_id: ID of the rulebook
        chunk_repo: ChunkRepository instance
        page_image_repo: PageImageRepository instance
        ocr_log_repo: OCRLogRepository instance (optional)
        key_prefix: Prefix for session state keys
    """
    page_images = page_image_repo.get_by_rulebook(rulebook_id)

    render_ocr_comparison(
        rulebook_id=rulebook_id,
        page_images=page_images,
        chunk_repo=chunk_repo,
        page_image_repo=page_image_repo,
        ocr_log_repo=ocr_log_repo,
        key_prefix=key_prefix,
    )


def render_comparison_grid(
    rulebook_id: UUID,
    page_images,
    chunk_repo,
    key_prefix: str = "compare_grid",
):
    """Render a grid view showing all pages with chunk counts.

    Useful for quickly identifying pages with OCR issues.

    Args:
        rulebook_id: ID of the rulebook
        page_images: List of PageImage objects
        chunk_repo: ChunkRepository instance
        key_prefix: Prefix for session state keys
    """
    if not page_images:
        st.info("No page images available")
        return

    st.subheader("📊 OCR Coverage Overview")
    st.caption("Pages with fewer chunks may need re-OCR")

    # Get chunk counts per page
    all_chunks = chunk_repo.get_by_rulebook(rulebook_id)
    chunks_per_page = {}
    for chunk in all_chunks:
        page = chunk.page_number
        chunks_per_page[page] = chunks_per_page.get(page, 0) + 1

    # Calculate average
    if chunks_per_page:
        avg_chunks = sum(chunks_per_page.values()) / len(chunks_per_page)
    else:
        avg_chunks = 0

    # Grid display
    cols_per_row = 6

    for row_start in range(0, len(page_images), cols_per_row):
        cols = st.columns(cols_per_row)

        for i, col in enumerate(cols):
            idx = row_start + i
            if idx >= len(page_images):
                break

            img = page_images[idx]
            page_num = img.page_number
            chunk_count = chunks_per_page.get(page_num, 0)

            with col:
                # Determine status color
                if chunk_count == 0:
                    status = "🔴"  # No chunks - needs attention
                elif chunk_count < avg_chunks * 0.5:
                    status = "🟡"  # Below average
                else:
                    status = "🟢"  # Good

                # Show thumbnail
                img_path = Path(img.image_path)
                if img_path.exists():
                    st.image(str(img_path), use_container_width=True)
                else:
                    st.warning("No image")

                st.caption(f"{status} Pg {page_num}: {chunk_count} chunks")

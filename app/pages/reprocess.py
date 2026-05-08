"""Reprocess page with visual page selection."""

import asyncio
import os
import tempfile
import streamlit as st
from pathlib import Path
from uuid import UUID

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


def get_db_session():
    """Get database session."""
    try:
        from src.rulebook_processor.database import get_db_session
        return get_db_session()
    except Exception as e:
        st.error(f"Database connection failed: {e}")
        return None


def render():
    """Render the reprocess page."""
    # Check if we have a rulebook to reprocess
    rulebook_id = st.session_state.get("reprocess_rulebook_id")

    if not rulebook_id:
        st.warning("No rulebook selected for reprocessing.")
        if st.button("← Back to Manage"):
            st.session_state.current_page = "manage"
            st.rerun()
        return

    session = get_db_session()
    if not session:
        return

    try:
        from src.rulebook_processor.database import (
            RulebookRepository, GameRepository, PageImageRepository
        )

        rulebook_repo = RulebookRepository(session)
        game_repo = GameRepository(session)
        page_image_repo = PageImageRepository(session)

        rulebook = rulebook_repo.get_by_id(UUID(rulebook_id))
        if not rulebook:
            st.error("Rulebook not found")
            return

        game = game_repo.get_by_id(rulebook.game_id)

        # Header
        col1, col2 = st.columns([3, 1])
        with col1:
            st.title(f"🔄 Reprocess: {rulebook.name}")
            st.caption(f"Game: {game.name if game else 'Unknown'}")
        with col2:
            if st.button("← Back", use_container_width=True):
                # Clear reprocess state
                st.session_state.pop("reprocess_rulebook_id", None)
                st.session_state.pop("reprocess_skip_pages", None)
                st.session_state.viewing_rulebook = rulebook_id
                st.session_state.current_page = "manage"
                st.rerun()

        st.divider()

        # Check PDF availability
        has_saved_pdf = rulebook.pdf_path and Path(rulebook.pdf_path).exists()

        if not has_saved_pdf:
            st.warning("⚠️ No saved PDF found. Please upload the PDF file.")
            uploaded_file = st.file_uploader(
                "Upload PDF",
                type=["pdf"],
                key="reprocess_upload",
            )
            if uploaded_file:
                # Save temporarily and generate previews
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    tmp.write(uploaded_file.getvalue())
                    st.session_state.reprocess_temp_pdf = tmp.name
                st.rerun()
            return

        # Get or generate page previews
        pdf_path = Path(rulebook.pdf_path)
        page_images = page_image_repo.get_by_rulebook(rulebook.id)

        # If no page images exist, we need to render them temporarily
        if not page_images:
            page_images = generate_temp_previews(pdf_path, rulebook.id)

        if not page_images:
            st.error("Could not load page previews")
            return

        # Initialize skip pages state
        if "reprocess_skip_pages" not in st.session_state:
            st.session_state.reprocess_skip_pages = set()

        # Processing Options - in main content area
        st.subheader("⚙️ Processing Options")

        col1, col2, col3 = st.columns([2, 1, 1])

        with col1:
            # OCR Method
            ocr_method = st.radio(
                "OCR Method (for image-based pages)",
                options=["tesseract", "claude-vision"],
                format_func=lambda x: "🆓 Tesseract (Free, Local)" if x == "tesseract" else "🔮 Claude Vision (Better Quality)",
                horizontal=True,
                key="reprocess_ocr_method",
            )

        with col2:
            if ocr_method == "claude-vision":
                has_key = bool(os.getenv("ANTHROPIC_API_KEY"))
                if has_key:
                    st.success("✓ API Key found")
                else:
                    st.error("✗ Set ANTHROPIC_API_KEY")

        with col3:
            # Skip summary
            skip_count = len(st.session_state.reprocess_skip_pages)
            total_pages = len(page_images)
            pages_to_process = total_pages - skip_count
            st.metric("Pages to Process", f"{pages_to_process}/{total_pages}")

        # Cost estimate
        if ocr_method == "claude-vision" and pages_to_process > 0:
            estimated_cost = pages_to_process * 0.01
            st.caption(f"💰 Estimated cost: ~${estimated_cost:.2f}")

        st.divider()

        # Quick actions row
        col1, col2, col3, col4, col5 = st.columns([1, 1, 1, 1, 2])

        with col1:
            if st.button("Skip First Page", use_container_width=True):
                st.session_state.reprocess_skip_pages.add(1)
                st.rerun()
        with col2:
            if st.button("Skip Last Page", use_container_width=True):
                st.session_state.reprocess_skip_pages.add(total_pages)
                st.rerun()
        with col3:
            if st.button("Clear All Skips", use_container_width=True):
                st.session_state.reprocess_skip_pages = set()
                st.rerun()
        with col4:
            pass  # Spacer

        with col5:
            # Process button - prominent
            can_process = True
            if ocr_method == "claude-vision" and not os.getenv("ANTHROPIC_API_KEY"):
                can_process = False

            if st.button(
                "🚀 Start Reprocessing",
                type="primary",
                disabled=not can_process,
                use_container_width=True,
            ):
                run_reprocess(
                    rulebook=rulebook,
                    session=session,
                    pdf_path=pdf_path,
                    ocr_method=ocr_method,
                    skip_pages=list(st.session_state.reprocess_skip_pages),
                )

        if not can_process:
            st.warning("⚠️ Claude Vision requires ANTHROPIC_API_KEY environment variable")

        st.divider()

        # Main content - Page grid
        st.subheader("📄 Click pages to skip/include")
        st.caption("Skipped pages are shown with reduced opacity and ❌. Click to toggle.")

        # Page grid with thumbnails
        render_page_grid(page_images, st.session_state.reprocess_skip_pages)

    finally:
        session.close()


def render_page_grid(page_images, skip_pages: set):
    """Render a grid of page thumbnails with skip toggles."""
    cols_per_row = 4

    for row_start in range(0, len(page_images), cols_per_row):
        cols = st.columns(cols_per_row)

        for i, col in enumerate(cols):
            idx = row_start + i
            if idx >= len(page_images):
                break

            img = page_images[idx]
            page_num = img.page_number if hasattr(img, 'page_number') else idx + 1
            is_skipped = page_num in skip_pages

            with col:
                # Container for the page
                with st.container():
                    # Image path
                    img_path = Path(img.image_path) if hasattr(img, 'image_path') else img.get('path')

                    if img_path and img_path.exists():
                        # Show image with visual indicator if skipped
                        if is_skipped:
                            st.markdown(
                                f"""<div style="border: 3px solid #ff4b4b; border-radius: 5px; padding: 2px; opacity: 0.5;">
                                    <img src="data:image/png;base64,{get_image_base64(img_path)}" style="width: 100%;">
                                </div>""",
                                unsafe_allow_html=True,
                            )
                            label = f"❌ Page {page_num} (skipped)"
                        else:
                            st.image(str(img_path), use_container_width=True)
                            label = f"✓ Page {page_num}"

                        # Toggle button
                        button_type = "secondary" if is_skipped else "primary"
                        if st.button(
                            label,
                            key=f"toggle_page_{page_num}",
                            type=button_type,
                            use_container_width=True,
                        ):
                            if is_skipped:
                                skip_pages.discard(page_num)
                            else:
                                skip_pages.add(page_num)
                            st.rerun()
                    else:
                        st.warning(f"Page {page_num} - Image not found")


def get_image_base64(image_path: Path) -> str:
    """Convert image to base64 for inline HTML."""
    import base64
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def generate_temp_previews(pdf_path: Path, rulebook_id) -> list:
    """Generate temporary page previews from PDF."""
    import fitz

    previews = []
    preview_dir = Path("output/temp_previews") / str(rulebook_id)
    preview_dir.mkdir(parents=True, exist_ok=True)

    try:
        doc = fitz.open(str(pdf_path))
        for page_num in range(len(doc)):
            page = doc[page_num]
            # Lower resolution for previews
            zoom = 100 / 72
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)

            image_path = preview_dir / f"page_{page_num + 1:04d}.png"
            pix.save(str(image_path))

            previews.append({
                'page_number': page_num + 1,
                'path': image_path,
            })
        doc.close()
    except Exception as e:
        st.error(f"Error generating previews: {e}")
        return []

    # Convert to objects with attributes for consistent access
    class PagePreview:
        def __init__(self, data):
            self.page_number = data['page_number']
            self.image_path = data['path']

    return [PagePreview(p) for p in previews]


def run_reprocess(rulebook, session, pdf_path: Path, ocr_method: str, skip_pages: list):
    """Run the reprocessing with progress display.

    Only reprocesses pages that are NOT in skip_pages.
    Chunks for skipped pages are retained.
    """
    from src.rulebook_processor.database import ChunkRepository, PageImageRepository, OCRLogRepository
    from src.rulebook_processor.processor import RulebookProcessor
    from src.rulebook_processor.ai.embeddings import get_embedding_provider
    from src.rulebook_processor.config import ProcessingConfig, OCRConfig
    import fitz

    progress_bar = st.progress(0)
    status_text = st.empty()

    skip_pages_set = set(skip_pages)

    try:
        # Step 1: Delete chunks/images ONLY for pages that will be reprocessed
        status_text.text("Preparing pages for reprocessing...")
        progress_bar.progress(0.1)

        chunk_repo = ChunkRepository(session)
        page_image_repo = PageImageRepository(session)

        # Get total pages from PDF
        doc = fitz.open(pdf_path)
        total_pages = len(doc)
        doc.close()

        # Delete only chunks for pages we're reprocessing (not skipped)
        pages_to_reprocess = [p for p in range(1, total_pages + 1) if p not in skip_pages_set]

        for page_num in pages_to_reprocess:
            chunk_repo.delete_by_rulebook_and_page(rulebook.id, page_num)
            page_image_repo.delete_by_rulebook_and_page(rulebook.id, page_num)

        # Step 2: Configure and process
        status_text.text("Processing PDF...")
        progress_bar.progress(0.2)

        ocr_config = OCRConfig(
            enabled=True,
            provider=ocr_method,
            preprocess=True,
            zoom=2.0,
        )

        config = ProcessingConfig.get_default()
        config.ocr = ocr_config

        processor = RulebookProcessor(config)
        processed_doc = processor.process(pdf_path)

        # Step 2.5: Store OCR logs for pages that were OCR'd
        status_text.text("Storing OCR logs...")
        progress_bar.progress(0.4)

        ocr_log_repo = OCRLogRepository(session)
        ocr_results = processed_doc.ocr_results

        for page_num, result in ocr_results.items():
            page_1indexed = page_num + 1 if page_num < 100 else page_num  # Handle both 0-indexed and 1-indexed
            if page_1indexed in skip_pages_set:
                continue  # Don't log OCR for skipped pages

            # Extract data from result (could be dict or OCRResult-like)
            if isinstance(result, dict):
                ocr_log_repo.create(
                    rulebook_id=rulebook.id,
                    page_number=page_1indexed,
                    provider=result.get("provider", ocr_method),
                    model=result.get("model"),
                    prompt=result.get("prompt"),
                    image_size_bytes=result.get("image_size_bytes"),
                    extracted_text=result.get("text"),
                    raw_response=result.get("raw_response"),
                    input_tokens=result.get("input_tokens"),
                    output_tokens=result.get("output_tokens"),
                    cost_estimate=result.get("cost_estimate"),
                    processing_time_ms=result.get("processing_time_ms"),
                    success=result.get("success", True),
                    error_message=result.get("error_message"),
                )

        # Step 3: Store chunks ONLY for pages being reprocessed (not skipped)
        status_text.text("Storing chunks...")
        progress_bar.progress(0.5)

        chunk_data = []
        for chunk in processed_doc.text_chunks:
            page_num_1indexed = chunk.page_number + 1
            # Only store chunks for pages we're reprocessing
            if page_num_1indexed in skip_pages_set:
                continue  # Skip - these pages retain their existing chunks
            chunk_data.append({
                "rulebook_id": rulebook.id,
                "page_number": chunk.page_number + 1,
                "text": chunk.text,
                "chunk_type": chunk.chunk_type.value if chunk.chunk_type else None,
                "section_title": chunk.section_title,
                "position": {
                    "x0": chunk.position.x0 if chunk.position else None,
                    "y0": chunk.position.y0 if chunk.position else None,
                    "x1": chunk.position.x1 if chunk.position else None,
                    "y1": chunk.position.y1 if chunk.position else None,
                } if chunk.position else None,
            })

        chunks = chunk_repo.create_bulk(chunk_data)

        # Step 4: Generate embeddings
        status_text.text("Generating embeddings...")
        progress_bar.progress(0.7)

        try:
            embedding_provider = get_embedding_provider("local")
            texts = [c.text for c in chunks]
            embeddings = asyncio.run(embedding_provider.embed_texts(texts))
            updates = [(c.id, emb) for c, emb in zip(chunks, embeddings)]
            chunk_repo.update_embeddings_bulk(updates)
        except Exception as e:
            st.warning(f"Embedding warning: {e}")

        # Step 5: Render page images
        status_text.text("Rendering page images...")
        progress_bar.progress(0.85)

        images_dir = Path("output/page_images") / str(rulebook.id)
        images_dir.mkdir(parents=True, exist_ok=True)

        doc = fitz.open(pdf_path)
        for page_num in range(len(doc)):
            if (page_num + 1) in skip_pages_set:
                continue

            page = doc[page_num]
            zoom = 150 / 72
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)

            image_path = images_dir / f"page_{page_num + 1:04d}.png"
            pix.save(str(image_path))

            page_image_repo.create(
                rulebook_id=rulebook.id,
                page_number=page_num + 1,
                image_path=str(image_path),
                width=pix.width,
                height=pix.height,
            )
        doc.close()

        # Step 6: Update rulebook
        rulebook.total_pages = processed_doc.metadata.total_pages
        rulebook.processed = True
        session.commit()

        progress_bar.progress(1.0)
        status_text.text("Complete!")

        # Success message
        pages_skipped = len(skip_pages_set)
        msg = f"✅ Reprocessed! {len(chunks)} chunks from {processed_doc.metadata.total_pages} pages"
        if pages_skipped:
            msg += f" ({pages_skipped} skipped)"
        st.success(msg)
        st.balloons()

        # Clear state and redirect
        if st.button("← Back to Rulebook"):
            st.session_state.pop("reprocess_rulebook_id", None)
            st.session_state.pop("reprocess_skip_pages", None)
            st.session_state.viewing_rulebook = str(rulebook.id)
            st.session_state.current_page = "manage"
            st.rerun()

    except Exception as e:
        progress_bar.progress(0)
        status_text.text("")
        st.error(f"Error: {e}")
        raise e

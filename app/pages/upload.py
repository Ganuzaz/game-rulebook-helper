"""Upload page for adding new rulebooks."""

import asyncio
import tempfile
import streamlit as st
from pathlib import Path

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
    """Render the upload page."""
    st.title("📤 Upload Rulebook")

    # Game selection
    st.subheader("1. Select or Create Game")

    game_option = st.radio(
        "Game option",
        options=["Add New Game", "Select Existing Game"],
        horizontal=True,
        label_visibility="collapsed",
    )

    game_id = None
    game_name = None

    if game_option == "Add New Game":
        col1, col2 = st.columns([2, 1])
        with col1:
            new_game_name = st.text_input(
                "Game Name",
                placeholder="e.g., Catan, Ticket to Ride",
            )
        with col2:
            game_description = st.text_input(
                "Description (optional)",
                placeholder="Brief description",
            )

        if new_game_name:
            game_name = new_game_name

    else:
        session = get_db_session()
        if session:
            try:
                from src.rulebook_processor.database import GameRepository
                repo = GameRepository(session)
                games = repo.get_all()

                if games:
                    game_options = {g.name: str(g.id) for g in games}
                    selected_name = st.selectbox(
                        "Select Game",
                        options=list(game_options.keys()),
                        placeholder="Choose a game...",
                    )
                    if selected_name:
                        game_id = game_options[selected_name]
                        game_name = selected_name
                else:
                    st.info("No games found. Create a new game above.")
            finally:
                session.close()

    st.divider()

    # Rulebook details
    st.subheader("2. Rulebook Details")

    col1, col2 = st.columns(2)
    with col1:
        rulebook_name = st.text_input(
            "Rulebook Name",
            placeholder="e.g., Base Rules, Seafarers Expansion",
        )
    with col2:
        rulebook_type = st.selectbox(
            "Rulebook Type",
            options=["Base Rules", "Expansion", "Errata", "FAQ"],
            index=0,
        )

    # Map display name to enum value
    type_map = {
        "Base Rules": "base",
        "Expansion": "expansion",
        "Errata": "errata",
        "FAQ": "faq",
    }

    st.divider()

    # File upload
    st.subheader("3. Upload PDF")

    uploaded_file = st.file_uploader(
        "Choose a PDF file",
        type=["pdf"],
        help="Upload a rulebook PDF file (max 200MB)",
    )

    # Initialize processing options in session state
    if "skip_pages" not in st.session_state:
        st.session_state.skip_pages = set()
    if "pdf_page_count" not in st.session_state:
        st.session_state.pdf_page_count = 0

    if uploaded_file:
        st.success(f"📄 {uploaded_file.name} ({uploaded_file.size / 1024 / 1024:.1f} MB)")

        # Get page count from PDF
        import fitz
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded_file.getvalue())
            tmp_path = Path(tmp.name)

        try:
            doc = fitz.open(str(tmp_path))
            page_count = len(doc)
            st.session_state.pdf_page_count = page_count
            doc.close()
        finally:
            tmp_path.unlink(missing_ok=True)

        st.info(f"📖 {page_count} pages detected")

    st.divider()

    # Processing Options
    st.subheader("4. Processing Options")

    # OCR Method
    col1, col2 = st.columns([2, 1])
    with col1:
        ocr_method = st.radio(
            "OCR Method (for image-based pages)",
            options=["tesseract", "claude-vision"],
            format_func=lambda x: "🆓 Tesseract (Free, Local)" if x == "tesseract" else "🔮 Claude Vision (Better Quality)",
            horizontal=True,
        )
    with col2:
        if ocr_method == "claude-vision":
            import os
            has_key = bool(os.getenv("ANTHROPIC_API_KEY"))
            if has_key:
                st.success("✓ API Key found")
            else:
                st.error("✗ Set ANTHROPIC_API_KEY")

    # Cost estimate for Claude Vision
    if ocr_method == "claude-vision" and st.session_state.pdf_page_count > 0:
        pages_to_process = st.session_state.pdf_page_count - len(st.session_state.skip_pages)
        # Rough estimate: ~$0.01 per page for vision OCR
        estimated_cost = pages_to_process * 0.01
        st.caption(f"💰 Estimated cost: ~${estimated_cost:.2f} for {pages_to_process} pages")

    # Page Skip Selector
    if uploaded_file and st.session_state.pdf_page_count > 0:
        with st.expander("📄 Select Pages to Skip (click to toggle)", expanded=False):
            st.caption("Skip cover pages, blank pages, or pages you don't need indexed")

            page_count = st.session_state.pdf_page_count

            # Quick actions
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                if st.button("Skip First Page"):
                    st.session_state.skip_pages.add(1)
                    st.rerun()
            with col2:
                if st.button("Skip Last Page"):
                    st.session_state.skip_pages.add(page_count)
                    st.rerun()
            with col3:
                if st.button("Clear All Skips"):
                    st.session_state.skip_pages = set()
                    st.rerun()
            with col4:
                skip_count = len(st.session_state.skip_pages)
                st.metric("Skipping", f"{skip_count} pages")

            # Page grid
            cols_per_row = 10
            for row_start in range(1, page_count + 1, cols_per_row):
                cols = st.columns(cols_per_row)
                for i, col in enumerate(cols):
                    page_num = row_start + i
                    if page_num > page_count:
                        break
                    with col:
                        is_skipped = page_num in st.session_state.skip_pages
                        label = f"~~{page_num}~~" if is_skipped else str(page_num)
                        if st.button(
                            label,
                            key=f"page_{page_num}",
                            type="secondary" if is_skipped else "primary",
                            use_container_width=True,
                        ):
                            if is_skipped:
                                st.session_state.skip_pages.discard(page_num)
                            else:
                                st.session_state.skip_pages.add(page_num)
                            st.rerun()

    st.divider()

    # Upload button
    can_upload = (
        (game_name or game_id) and
        rulebook_name and
        uploaded_file
    )

    # Check API key for Claude Vision
    if ocr_method == "claude-vision":
        import os
        if not os.getenv("ANTHROPIC_API_KEY"):
            can_upload = False
            st.warning("⚠️ Claude Vision requires ANTHROPIC_API_KEY environment variable")

    if st.button(
        "📤 Upload & Process",
        disabled=not can_upload,
        type="primary",
        use_container_width=True,
    ):
        if not can_upload:
            st.error("Please fill in all required fields")
            return

        # Save uploaded file to temp location
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded_file.getvalue())
            tmp_path = Path(tmp.name)

        # Progress tracking
        progress_bar = st.progress(0)
        status_text = st.empty()

        def on_progress(message: str, percentage: float):
            progress_bar.progress(percentage)
            status_text.text(message)

        # Run ingestion
        try:
            result = asyncio.run(
                ingest_rulebook(
                    pdf_path=tmp_path,
                    game_name=game_name,
                    game_id=game_id,
                    rulebook_name=rulebook_name,
                    rulebook_type=type_map[rulebook_type],
                    ocr_method=ocr_method,
                    skip_pages=list(st.session_state.skip_pages),
                    on_progress=on_progress,
                )
            )

            if result["success"]:
                st.success("✅ Rulebook uploaded and processed successfully!")
                st.balloons()

                # Show stats
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Pages", result["pages_processed"])
                with col2:
                    st.metric("Chunks", result["chunks_created"])
                with col3:
                    st.metric("Embeddings", result["embeddings_generated"])

            elif result.get("duplicate"):
                dup = result["duplicate"]
                st.warning(
                    f"⚠️ Duplicate detected: This file was already uploaded as "
                    f"'{dup['rulebook_name']}' on {dup['uploaded_at'][:10]}"
                )
                st.info("Go to the Manage page to handle duplicates")

            else:
                st.error("❌ Upload failed")
                for warning in result.get("warnings", []):
                    st.warning(warning)

        except Exception as e:
            st.error(f"Error: {str(e)}")

        finally:
            # Clean up temp file
            tmp_path.unlink(missing_ok=True)


async def ingest_rulebook(
    pdf_path: Path,
    game_name: str | None,
    game_id: str | None,
    rulebook_name: str,
    rulebook_type: str,
    ocr_method: str = "tesseract",
    skip_pages: list[int] | None = None,
    on_progress=None,
) -> dict:
    """Ingest a rulebook PDF.

    Args:
        pdf_path: Path to the PDF file
        game_name: Name of the game (for new games)
        game_id: ID of existing game
        rulebook_name: Name for the rulebook
        rulebook_type: Type of rulebook
        ocr_method: OCR method to use ('tesseract' or 'claude-vision')
        skip_pages: List of page numbers to skip (1-indexed)
        on_progress: Progress callback

    Returns:
        Ingestion result dict
    """
    from uuid import UUID

    session = get_db_session()
    if not session:
        return {"success": False, "warnings": ["Database connection failed"]}

    try:
        from src.rulebook_processor.database.models import RulebookType
        from src.rulebook_processor.database import GameRepository
        from src.rulebook_processor.ai.embeddings import get_embedding_provider
        from src.rulebook_processor.pipeline import IngestionPipeline
        from src.rulebook_processor.config import OCRConfig

        # If game_id provided, get the game name
        if game_id and not game_name:
            repo = GameRepository(session)
            game = repo.get_by_id(UUID(game_id))
            if game:
                game_name = game.name
            else:
                return {"success": False, "warnings": ["Game not found"]}

        # Configure OCR based on selected method
        ocr_config = OCRConfig(
            enabled=True,
            provider=ocr_method,
            preprocess=True,
            zoom=2.0,
        )

        # Initialize pipeline with local embeddings (free, no API key needed)
        embedding_provider = get_embedding_provider("local")
        pipeline = IngestionPipeline(
            session=session,
            embedding_provider=embedding_provider,
            ocr_config=ocr_config,
        )

        # Map string to enum
        type_enum = RulebookType(rulebook_type)

        # Run ingestion
        result = await pipeline.ingest(
            pdf_path=pdf_path,
            game_name=game_name,
            rulebook_name=rulebook_name,
            rulebook_type=type_enum,
            skip_pages=skip_pages or [],
            on_progress=on_progress,
        )

        session.commit()
        return result

    except Exception as e:
        session.rollback()
        return {"success": False, "warnings": [str(e)]}

    finally:
        session.close()

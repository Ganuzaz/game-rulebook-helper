"""Manage page for CRUD operations on games and rulebooks."""

import streamlit as st
from pathlib import Path
from uuid import UUID
from datetime import datetime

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
    """Render the manage page."""
    st.title("📚 Manage Rulebooks")

    # Check if we're viewing a specific rulebook
    if st.session_state.get("viewing_rulebook"):
        render_rulebook_detail(st.session_state.viewing_rulebook)
        return

    # Check if we're editing a rulebook
    if st.session_state.get("editing_rulebook"):
        render_rulebook_edit(st.session_state.editing_rulebook)
        return

    # Check if we're editing a game
    if st.session_state.get("editing_game"):
        render_game_edit(st.session_state.editing_game)
        return

    # Main list view
    render_list_view()


def render_list_view():
    """Render the main list view of games and rulebooks."""
    # Action buttons
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if st.button("➕ Add Game", use_container_width=True):
            st.session_state.adding_game = True
            st.rerun()
    with col2:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()

    # Add game form
    if st.session_state.get("adding_game"):
        render_add_game_form()

    st.divider()

    # Filters
    col1, col2 = st.columns([1, 2])
    with col1:
        filter_game = st.selectbox(
            "Filter by Game",
            options=["All Games"] + get_game_names(),
            index=0,
        )
    with col2:
        search_query = st.text_input(
            "Search",
            placeholder="Search rulebooks...",
        )

    st.divider()

    # Get data
    session = get_db_session()
    if not session:
        st.error("Could not connect to database")
        return

    try:
        from src.rulebook_processor.database import GameRepository, RulebookRepository

        game_repo = GameRepository(session)
        rulebook_repo = RulebookRepository(session)

        games = game_repo.get_all()

        if not games:
            st.info("No games found. Click 'Add Game' to create one, or upload a rulebook to get started!")
            return

        # Filter games
        if filter_game != "All Games":
            games = [g for g in games if g.name == filter_game]

        # Display games and their rulebooks
        for game in games:
            rulebooks = rulebook_repo.get_by_game(game.id, active_only=False)

            # Apply search filter
            if search_query:
                rulebooks = [
                    r for r in rulebooks
                    if search_query.lower() in r.name.lower()
                ]

            if not rulebooks and search_query:
                continue

            # Check for duplicates
            duplicates = find_duplicates(rulebooks)

            # Game card
            with st.container():
                # Game header with optional logo
                if game.logo_path and Path(game.logo_path).exists():
                    col_logo, col1, col2, col3 = st.columns([0.5, 3.5, 1, 1])
                    with col_logo:
                        st.image(game.logo_path, width=60)
                else:
                    col1, col2, col3 = st.columns([4, 1, 1])

                with col1:
                    st.subheader(f"🎲 {game.name}")
                    if game.description:
                        st.caption(game.description)
                with col2:
                    if st.button("✏️ Edit", key=f"edit_game_{game.id}"):
                        st.session_state.editing_game = str(game.id)
                        st.rerun()
                with col3:
                    if st.button("🗑️ Delete", key=f"delete_game_{game.id}"):
                        st.session_state[f"confirm_delete_game_{game.id}"] = True

                # Confirm delete game
                if st.session_state.get(f"confirm_delete_game_{game.id}"):
                    st.warning(f"⚠️ Are you sure you want to delete '{game.name}' and ALL its rulebooks?")
                    col1, col2, col3 = st.columns([1, 1, 2])
                    with col1:
                        if st.button("Yes, Delete", key=f"confirm_yes_{game.id}", type="primary"):
                            game_repo.delete(game.id)
                            session.commit()
                            st.session_state.pop(f"confirm_delete_game_{game.id}", None)
                            st.success(f"Deleted game: {game.name}")
                            st.rerun()
                    with col2:
                        if st.button("Cancel", key=f"confirm_no_{game.id}"):
                            st.session_state.pop(f"confirm_delete_game_{game.id}", None)
                            st.rerun()

                # Rulebooks table
                if not rulebooks:
                    st.info("No rulebooks uploaded for this game")
                else:
                    for rulebook in rulebooks:
                        render_rulebook_row(
                            rulebook,
                            session,
                            is_duplicate=rulebook.id in duplicates,
                            duplicate_of=duplicates.get(rulebook.id),
                        )

                st.divider()

    finally:
        session.close()


def render_add_game_form():
    """Render the form to add a new game."""
    import asyncio
    from app.components.logo_search import render_logo_search, download_and_save_logo

    st.subheader("Add New Game")

    # Game name input (outside form for logo search to work)
    game_name = st.text_input("Game Name *", placeholder="e.g., Catan", key="new_game_name")
    game_description = st.text_area("Description", placeholder="Brief description of the game", key="new_game_desc")

    # Logo search section
    st.divider()
    selected_logo = render_logo_search(game_name, key_prefix="new_game_logo")
    st.divider()

    # Action buttons
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Create Game", type="primary", disabled=not game_name):
            session = get_db_session()
            if session:
                try:
                    from src.rulebook_processor.database import GameRepository
                    repo = GameRepository(session)

                    # Check if game exists
                    existing = repo.get_by_name(game_name)
                    if existing:
                        st.error(f"Game '{game_name}' already exists!")
                    else:
                        # Save logo if selected
                        logo_path = None
                        if selected_logo:
                            with st.spinner("Saving logo..."):
                                logo_path = asyncio.run(
                                    download_and_save_logo(selected_logo, game_name)
                                )

                        # Create game with logo
                        game = repo.create(name=game_name, description=game_description or None)
                        if logo_path:
                            game.logo_path = logo_path
                        session.commit()

                        # Clear session state
                        st.session_state.adding_game = False
                        for key in list(st.session_state.keys()):
                            if key.startswith("new_game_logo"):
                                del st.session_state[key]

                        st.success(f"Created game: {game_name}")
                        st.rerun()
                finally:
                    session.close()

    with col2:
        if st.button("Cancel"):
            st.session_state.adding_game = False
            # Clear logo search state
            for key in list(st.session_state.keys()):
                if key.startswith("new_game_logo"):
                    del st.session_state[key]
            st.rerun()


def render_rulebook_row(rulebook, session, is_duplicate: bool, duplicate_of: str | None):
    """Render a row for a rulebook in the list."""
    # Type emoji
    type_emoji = {
        "base": "📗",
        "expansion": "📘",
        "errata": "📙",
        "faq": "📕",
    }.get(rulebook.rulebook_type.value, "📄")

    # Status
    if not rulebook.is_active:
        status = "🚫 Deleted"
        status_color = "red"
    elif not rulebook.processed:
        status = "⏳ Processing"
        status_color = "orange"
    else:
        status = "✓ Ready"
        status_color = "green"

    # Row layout
    col1, col2, col3, col4, col5 = st.columns([3, 1, 1, 1, 1])

    with col1:
        if not rulebook.is_active:
            st.markdown(f"~~{type_emoji} {rulebook.name}~~")
        else:
            st.markdown(f"{type_emoji} **{rulebook.name}**")
        st.caption(
            f"{rulebook.rulebook_type.value.upper()} • "
            f"{rulebook.total_pages or '?'} pages • "
            f"{rulebook.uploaded_at.strftime('%Y-%m-%d')}"
        )

    with col2:
        st.markdown(f":{status_color}[{status}]")

    with col3:
        if rulebook.is_active:
            if st.button("👁️", key=f"view_{rulebook.id}", help="View details"):
                st.session_state.viewing_rulebook = str(rulebook.id)
                st.rerun()

    with col4:
        if rulebook.is_active:
            if st.button("✏️", key=f"edit_{rulebook.id}", help="Edit"):
                st.session_state.editing_rulebook = str(rulebook.id)
                st.rerun()

    with col5:
        if rulebook.is_active:
            if st.button("🗑️", key=f"delete_{rulebook.id}", help="Delete"):
                st.session_state[f"confirm_delete_rb_{rulebook.id}"] = True

    # Confirm delete
    if st.session_state.get(f"confirm_delete_rb_{rulebook.id}"):
        st.warning(f"Delete '{rulebook.name}'?")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Yes", key=f"confirm_del_yes_{rulebook.id}"):
                from src.rulebook_processor.database import RulebookRepository
                repo = RulebookRepository(session)
                repo.deactivate(rulebook.id)
                session.commit()
                st.session_state.pop(f"confirm_delete_rb_{rulebook.id}", None)
                st.success(f"Deleted: {rulebook.name}")
                st.rerun()
        with col2:
            if st.button("No", key=f"confirm_del_no_{rulebook.id}"):
                st.session_state.pop(f"confirm_delete_rb_{rulebook.id}", None)
                st.rerun()

    # Duplicate warning
    if is_duplicate and rulebook.is_active:
        st.warning(f"⚠️ Duplicate of: {duplicate_of}")
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("Keep Both", key=f"keep_{rulebook.id}"):
                st.info("Both versions kept")
        with col2:
            if st.button("Replace Original", key=f"replace_{rulebook.id}"):
                from src.rulebook_processor.database import RulebookRepository
                repo = RulebookRepository(session)
                # Find original
                originals = [r for r in repo.get_by_game(rulebook.game_id)
                            if r.name == duplicate_of and r.id != rulebook.id]
                for orig in originals:
                    repo.deactivate(orig.id)
                session.commit()
                st.success("Replaced original")
                st.rerun()
        with col3:
            if st.button("Delete This", key=f"del_dup_{rulebook.id}"):
                from src.rulebook_processor.database import RulebookRepository
                repo = RulebookRepository(session)
                repo.deactivate(rulebook.id)
                session.commit()
                st.success("Deleted duplicate")
                st.rerun()


def render_rulebook_detail(rulebook_id: str):
    """Render detailed view of a rulebook."""
    # Back button
    if st.button("← Back to List"):
        st.session_state.viewing_rulebook = None
        st.rerun()

    session = get_db_session()
    if not session:
        return

    try:
        from src.rulebook_processor.database import (
            RulebookRepository, ChunkRepository, PageImageRepository, GameRepository
        )

        rulebook_repo = RulebookRepository(session)
        chunk_repo = ChunkRepository(session)
        page_image_repo = PageImageRepository(session)
        game_repo = GameRepository(session)

        rulebook = rulebook_repo.get_by_id(UUID(rulebook_id))
        if not rulebook:
            st.error("Rulebook not found")
            return

        game = game_repo.get_by_id(rulebook.game_id)

        # Header
        type_emoji = {
            "base": "📗", "expansion": "📘", "errata": "📙", "faq": "📕",
        }.get(rulebook.rulebook_type.value, "📄")

        st.title(f"{type_emoji} {rulebook.name}")
        st.caption(f"Game: {game.name if game else 'Unknown'}")

        # Stats
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Pages", rulebook.total_pages or "N/A")
        with col2:
            chunk_count = chunk_repo.count_by_rulebook(rulebook.id)
            st.metric("Chunks", chunk_count)
        with col3:
            status = "Ready" if rulebook.processed else "Processing"
            st.metric("Status", status)
        with col4:
            st.metric("Type", rulebook.rulebook_type.value.upper())

        st.divider()

        # Reprocess button - redirects to dedicated page with visual selection
        col1, col2, col3 = st.columns([1, 1, 2])
        with col1:
            if st.button("🔄 Reprocess", help="Re-chunk the PDF with visual page selection"):
                st.session_state.reprocess_rulebook_id = str(rulebook.id)
                st.session_state.reprocess_skip_pages = set()
                st.session_state.current_page = "reprocess"
                st.rerun()

        st.divider()

        # Tabs for different views
        tab1, tab2, tab3, tab4 = st.tabs(["📄 Pages", "📝 Chunks", "🔍 OCR Compare", "ℹ️ Info"])

        with tab1:
            render_page_gallery(rulebook.id, page_image_repo)

        with tab2:
            render_chunks_view(rulebook.id, chunk_repo)

        with tab3:
            render_ocr_comparison_tab(rulebook.id, chunk_repo, page_image_repo, session)

        with tab4:
            render_rulebook_info(rulebook)

    finally:
        session.close()


def render_page_gallery(rulebook_id: UUID, page_image_repo):
    """Render a gallery of page images."""
    page_images = page_image_repo.get_by_rulebook(rulebook_id)

    if not page_images:
        st.info("No page images available")
        return

    # Pagination
    pages_per_view = 6
    total_pages = len(page_images)
    total_views = (total_pages + pages_per_view - 1) // pages_per_view

    if "page_gallery_view" not in st.session_state:
        st.session_state.page_gallery_view = 0

    current_view = st.session_state.page_gallery_view

    # Navigation
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if st.button("◀ Previous", disabled=current_view == 0):
            st.session_state.page_gallery_view = max(0, current_view - 1)
            st.rerun()
    with col2:
        st.write(f"Pages {current_view * pages_per_view + 1}-{min((current_view + 1) * pages_per_view, total_pages)} of {total_pages}")
    with col3:
        if st.button("Next ▶", disabled=current_view >= total_views - 1):
            st.session_state.page_gallery_view = min(total_views - 1, current_view + 1)
            st.rerun()

    # Display pages in grid
    start_idx = current_view * pages_per_view
    end_idx = min(start_idx + pages_per_view, total_pages)
    current_images = page_images[start_idx:end_idx]

    cols = st.columns(3)
    for idx, img in enumerate(current_images):
        with cols[idx % 3]:
            path = Path(img.image_path)
            if path.exists():
                st.image(str(path), caption=f"Page {img.page_number}", use_container_width=True)
            else:
                st.warning(f"Page {img.page_number} - Image not found")


def render_chunks_view(rulebook_id: UUID, chunk_repo):
    """Render a view of text chunks with pagination."""
    chunks = chunk_repo.get_by_rulebook(rulebook_id)

    if not chunks:
        st.info("No chunks available")
        return

    # Filter by page
    col1, col2 = st.columns([1, 1])
    with col1:
        page_numbers = sorted(set(c.page_number for c in chunks))
        selected_page = st.selectbox(
            "Filter by Page",
            options=["All Pages"] + [f"Page {p}" for p in page_numbers],
            key="chunk_page_filter",
        )

    if selected_page != "All Pages":
        page_num = int(selected_page.replace("Page ", ""))
        chunks = [c for c in chunks if c.page_number == page_num]

    # Pagination settings
    chunks_per_page = 10
    total_chunks = len(chunks)
    total_pages = (total_chunks + chunks_per_page - 1) // chunks_per_page

    # Initialize pagination state
    state_key = f"chunks_page_{rulebook_id}"
    if state_key not in st.session_state:
        st.session_state[state_key] = 0

    current_page = st.session_state[state_key]

    # Ensure current page is valid
    if current_page >= total_pages:
        current_page = max(0, total_pages - 1)
        st.session_state[state_key] = current_page

    # Pagination controls
    st.write(f"**{total_chunks} chunks total**")

    if total_pages > 1:
        col1, col2, col3, col4, col5 = st.columns([1, 1, 2, 1, 1])

        with col1:
            if st.button("⏮ First", disabled=current_page == 0, key="chunks_first"):
                st.session_state[state_key] = 0
                st.rerun()

        with col2:
            if st.button("◀ Prev", disabled=current_page == 0, key="chunks_prev"):
                st.session_state[state_key] = max(0, current_page - 1)
                st.rerun()

        with col3:
            start_idx = current_page * chunks_per_page + 1
            end_idx = min((current_page + 1) * chunks_per_page, total_chunks)
            st.write(f"Showing {start_idx}-{end_idx} of {total_chunks}")

        with col4:
            if st.button("Next ▶", disabled=current_page >= total_pages - 1, key="chunks_next"):
                st.session_state[state_key] = min(total_pages - 1, current_page + 1)
                st.rerun()

        with col5:
            if st.button("Last ⏭", disabled=current_page >= total_pages - 1, key="chunks_last"):
                st.session_state[state_key] = total_pages - 1
                st.rerun()

    # Get current page of chunks
    start_idx = current_page * chunks_per_page
    end_idx = start_idx + chunks_per_page
    current_chunks = chunks[start_idx:end_idx]

    # Display chunks
    for i, chunk in enumerate(current_chunks):
        chunk_num = start_idx + i + 1
        with st.expander(f"#{chunk_num} - Page {chunk.page_number} - {chunk.chunk_type or 'Unknown'}", expanded=False):
            st.text(chunk.text)
            if chunk.section_title:
                st.caption(f"Section: {chunk.section_title}")
            col1, col2 = st.columns(2)
            with col1:
                st.caption(f"Has embedding: {'Yes' if chunk.embedding is not None else 'No'}")
            with col2:
                st.caption(f"Length: {len(chunk.text)} chars")


def render_rulebook_info(rulebook):
    """Render detailed info about a rulebook."""
    st.subheader("Details")

    # Check PDF storage status
    pdf_status = "Not saved"
    if rulebook.pdf_path:
        if Path(rulebook.pdf_path).exists():
            pdf_status = f"✓ Saved ({Path(rulebook.pdf_path).name})"
        else:
            pdf_status = "⚠️ File missing"

    info_data = {
        "ID": str(rulebook.id),
        "Filename": rulebook.filename,
        "PDF Storage": pdf_status,
        "File Hash": rulebook.file_hash or "N/A",
        "Uploaded": rulebook.uploaded_at.strftime("%Y-%m-%d %H:%M:%S"),
        "Processed": "Yes" if rulebook.processed else "No",
        "Active": "Yes" if rulebook.is_active else "No (Deleted)",
    }

    for key, value in info_data.items():
        col1, col2 = st.columns([1, 3])
        with col1:
            st.write(f"**{key}:**")
        with col2:
            st.write(value)


def render_ocr_comparison_tab(rulebook_id: UUID, chunk_repo, page_image_repo, session):
    """Render the OCR comparison tab."""
    from app.components.ocr_comparison import render_ocr_comparison
    from src.rulebook_processor.database import OCRLogRepository

    page_images = page_image_repo.get_by_rulebook(rulebook_id)
    ocr_log_repo = OCRLogRepository(session)

    render_ocr_comparison(
        rulebook_id=rulebook_id,
        page_images=page_images,
        chunk_repo=chunk_repo,
        page_image_repo=page_image_repo,
        ocr_log_repo=ocr_log_repo,
        key_prefix=f"ocr_compare_{rulebook_id}",
    )


def render_rulebook_edit(rulebook_id: str):
    """Render edit form for a rulebook."""
    # Back button
    if st.button("← Cancel"):
        st.session_state.editing_rulebook = None
        st.rerun()

    session = get_db_session()
    if not session:
        return

    try:
        from src.rulebook_processor.database import RulebookRepository, GameRepository
        from src.rulebook_processor.database.models import RulebookType

        rulebook_repo = RulebookRepository(session)
        game_repo = GameRepository(session)

        rulebook = rulebook_repo.get_by_id(UUID(rulebook_id))
        if not rulebook:
            st.error("Rulebook not found")
            return

        game = game_repo.get_by_id(rulebook.game_id)

        st.title(f"✏️ Edit Rulebook")

        with st.form("edit_rulebook_form"):
            # Name
            new_name = st.text_input("Rulebook Name", value=rulebook.name)

            # Type
            type_options = ["base", "expansion", "errata", "faq"]
            current_type_idx = type_options.index(rulebook.rulebook_type.value)
            new_type = st.selectbox(
                "Rulebook Type",
                options=["Base Rules", "Expansion", "Errata", "FAQ"],
                index=current_type_idx,
            )
            type_map = {"Base Rules": "base", "Expansion": "expansion", "Errata": "errata", "FAQ": "faq"}

            # Game (move to different game)
            games = game_repo.get_all()
            game_names = [g.name for g in games]
            current_game_idx = game_names.index(game.name) if game else 0
            new_game = st.selectbox(
                "Game",
                options=game_names,
                index=current_game_idx,
            )

            col1, col2 = st.columns(2)
            with col1:
                submitted = st.form_submit_button("Save Changes", type="primary")
            with col2:
                if st.form_submit_button("Cancel"):
                    st.session_state.editing_rulebook = None
                    st.rerun()

            if submitted:
                # Find new game ID
                new_game_obj = game_repo.get_by_name(new_game)

                # Update rulebook
                rulebook.name = new_name
                rulebook.rulebook_type = RulebookType(type_map[new_type])
                if new_game_obj:
                    rulebook.game_id = new_game_obj.id

                session.commit()
                st.session_state.editing_rulebook = None
                st.success("Rulebook updated!")
                st.rerun()

    finally:
        session.close()


def render_game_edit(game_id: str):
    """Render edit form for a game."""
    # Back button
    if st.button("← Cancel"):
        st.session_state.editing_game = None
        st.rerun()

    session = get_db_session()
    if not session:
        return

    try:
        from src.rulebook_processor.database import GameRepository

        game_repo = GameRepository(session)
        game = game_repo.get_by_id(UUID(game_id))

        if not game:
            st.error("Game not found")
            return

        st.title(f"✏️ Edit Game")

        with st.form("edit_game_form"):
            new_name = st.text_input("Game Name", value=game.name)
            new_description = st.text_area("Description", value=game.description or "")

            col1, col2 = st.columns(2)
            with col1:
                submitted = st.form_submit_button("Save Changes", type="primary")
            with col2:
                if st.form_submit_button("Cancel"):
                    st.session_state.editing_game = None
                    st.rerun()

            if submitted:
                # Check for duplicate name
                existing = game_repo.get_by_name(new_name)
                if existing and existing.id != game.id:
                    st.error(f"Game '{new_name}' already exists!")
                else:
                    game.name = new_name
                    game.description = new_description or None
                    session.commit()
                    st.session_state.editing_game = None
                    st.success("Game updated!")
                    st.rerun()

    finally:
        session.close()


def render_reprocess_form(rulebook, session):
    """Render the reprocess form for a rulebook."""
    import asyncio
    import tempfile
    import fitz
    from pathlib import Path
    import os

    st.subheader("🔄 Reprocess Rulebook")

    # Check if we have a saved PDF
    has_saved_pdf = rulebook.pdf_path and Path(rulebook.pdf_path).exists()

    if has_saved_pdf:
        st.success(f"✓ PDF saved: {Path(rulebook.pdf_path).name}")
    else:
        st.warning("No saved PDF found. Upload the PDF to reprocess it.")

    # Only show file uploader if no saved PDF
    uploaded_file = None
    if not has_saved_pdf:
        uploaded_file = st.file_uploader(
            "Upload PDF",
            type=["pdf"],
            key=f"reprocess_{rulebook.id}",
        )

    # Get page count for the skip selector
    page_count = 0
    pdf_path_for_preview = None

    if has_saved_pdf:
        pdf_path_for_preview = Path(rulebook.pdf_path)
    elif uploaded_file:
        # Save temporarily to get page count
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded_file.getvalue())
            pdf_path_for_preview = Path(tmp.name)

    if pdf_path_for_preview and pdf_path_for_preview.exists():
        try:
            doc = fitz.open(str(pdf_path_for_preview))
            page_count = len(doc)
            doc.close()
        except Exception:
            pass

    st.divider()

    # Processing Options
    st.markdown("**Processing Options**")

    # OCR Method
    col1, col2 = st.columns([2, 1])
    with col1:
        ocr_method = st.radio(
            "OCR Method (for image-based pages)",
            options=["tesseract", "claude-vision"],
            format_func=lambda x: "🆓 Tesseract (Free, Local)" if x == "tesseract" else "🔮 Claude Vision (Better Quality)",
            horizontal=True,
            key=f"reprocess_ocr_{rulebook.id}",
        )
    with col2:
        if ocr_method == "claude-vision":
            has_key = bool(os.getenv("ANTHROPIC_API_KEY"))
            if has_key:
                st.success("✓ API Key found")
            else:
                st.error("✗ Set ANTHROPIC_API_KEY")

    # Initialize skip_pages in session state
    skip_key = f"reprocess_skip_pages_{rulebook.id}"
    if skip_key not in st.session_state:
        st.session_state[skip_key] = set()

    # Cost estimate for Claude Vision
    if ocr_method == "claude-vision" and page_count > 0:
        pages_to_process = page_count - len(st.session_state[skip_key])
        estimated_cost = pages_to_process * 0.01
        st.caption(f"💰 Estimated cost: ~${estimated_cost:.2f} for {pages_to_process} pages")

    # Page Skip Selector
    if page_count > 0:
        with st.expander("📄 Select Pages to Skip (click to toggle)", expanded=False):
            st.caption("Skip cover pages, blank pages, or pages you don't need indexed")

            # Quick actions
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                if st.button("Skip First Page", key=f"skip_first_{rulebook.id}"):
                    st.session_state[skip_key].add(1)
                    st.rerun()
            with col2:
                if st.button("Skip Last Page", key=f"skip_last_{rulebook.id}"):
                    st.session_state[skip_key].add(page_count)
                    st.rerun()
            with col3:
                if st.button("Clear All Skips", key=f"clear_skips_{rulebook.id}"):
                    st.session_state[skip_key] = set()
                    st.rerun()
            with col4:
                skip_count = len(st.session_state[skip_key])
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
                        is_skipped = page_num in st.session_state[skip_key]
                        label = f"~~{page_num}~~" if is_skipped else str(page_num)
                        if st.button(
                            label,
                            key=f"rp_page_{rulebook.id}_{page_num}",
                            type="secondary" if is_skipped else "primary",
                            use_container_width=True,
                        ):
                            if is_skipped:
                                st.session_state[skip_key].discard(page_num)
                            else:
                                st.session_state[skip_key].add(page_num)
                            st.rerun()

    st.divider()

    can_process = has_saved_pdf or uploaded_file

    # Check API key for Claude Vision
    if ocr_method == "claude-vision":
        if not os.getenv("ANTHROPIC_API_KEY"):
            can_process = False
            st.warning("⚠️ Claude Vision requires ANTHROPIC_API_KEY environment variable")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Reprocess", disabled=not can_process, type="primary"):
            # Determine which PDF to use
            if has_saved_pdf:
                pdf_path = Path(rulebook.pdf_path)
                cleanup_temp = False
            elif uploaded_file:
                # Save to temp file
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    tmp.write(uploaded_file.getvalue())
                    pdf_path = Path(tmp.name)
                cleanup_temp = True
            else:
                st.error("No PDF available")
                return

            try:
                # Delete existing chunks and page images
                from src.rulebook_processor.database import ChunkRepository, PageImageRepository

                chunk_repo = ChunkRepository(session)
                page_image_repo = PageImageRepository(session)

                st.write("Deleting old chunks...")
                chunk_repo.delete_by_rulebook(rulebook.id)
                page_image_repo.delete_by_rulebook(rulebook.id)

                # Reprocess with OCR config and skip pages
                st.write("Processing PDF...")
                skip_pages = list(st.session_state.get(skip_key, set()))
                result = asyncio.run(reprocess_rulebook(
                    pdf_path,
                    rulebook,
                    session,
                    ocr_method=ocr_method,
                    skip_pages=skip_pages,
                ))

                if result["success"]:
                    session.commit()
                    pages_skipped = result.get("pages_skipped", 0)
                    msg = f"✅ Reprocessed! {result['chunks_created']} chunks created from {result['pages_processed']} pages"
                    if pages_skipped:
                        msg += f" ({pages_skipped} pages skipped)"
                    st.success(msg)
                    st.session_state.reprocessing_rulebook = None
                    # Clear skip pages state
                    st.session_state.pop(skip_key, None)
                    st.rerun()
                else:
                    st.error(f"Failed: {result.get('error', 'Unknown error')}")

            finally:
                if cleanup_temp:
                    pdf_path.unlink(missing_ok=True)

    with col2:
        if st.button("Cancel"):
            st.session_state.reprocessing_rulebook = None
            # Clear skip pages state
            st.session_state.pop(skip_key, None)
            st.rerun()


async def reprocess_rulebook(
    pdf_path,
    rulebook,
    session,
    ocr_method: str = "tesseract",
    skip_pages: list[int] | None = None,
):
    """Reprocess a rulebook PDF.

    Args:
        pdf_path: Path to the PDF file
        rulebook: Rulebook database object
        session: Database session
        ocr_method: OCR method to use ('tesseract' or 'claude-vision')
        skip_pages: List of page numbers to skip (1-indexed)

    Returns:
        Dict with success status and processing results
    """
    from pathlib import Path

    try:
        from src.rulebook_processor.processor import RulebookProcessor
        from src.rulebook_processor.database import ChunkRepository, PageImageRepository
        from src.rulebook_processor.ai.embeddings import get_embedding_provider
        from src.rulebook_processor.config import ProcessingConfig, OCRConfig
        import fitz

        # Configure OCR based on selected method
        ocr_config = OCRConfig(
            enabled=True,
            provider=ocr_method,
            preprocess=True,
            zoom=2.0,
        )

        # Create config with OCR settings
        config = ProcessingConfig.get_default()
        config.ocr = ocr_config

        # Process PDF with configured OCR
        processor = RulebookProcessor(config)
        processed_doc = processor.process(pdf_path)

        # Convert skip_pages to set for efficient lookup (1-indexed)
        skip_pages_set = set(skip_pages) if skip_pages else set()
        pages_skipped = len(skip_pages_set)

        # Store chunks (filtering out skipped pages)
        chunk_repo = ChunkRepository(session)
        chunk_data = []
        for chunk in processed_doc.text_chunks:
            # chunk.page_number is 0-indexed, skip_pages is 1-indexed
            if (chunk.page_number + 1) in skip_pages_set:
                continue  # Skip this chunk
            chunk_data.append({
                "rulebook_id": rulebook.id,
                "page_number": chunk.page_number + 1,  # 1-indexed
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

        # Generate embeddings using local provider (free, no API key needed)
        try:
            embedding_provider = get_embedding_provider("local")
            texts = [c.text for c in chunks]
            embeddings = await embedding_provider.embed_texts(texts)
            updates = [(c.id, emb) for c, emb in zip(chunks, embeddings)]
            chunk_repo.update_embeddings_bulk(updates)
        except Exception as e:
            print(f"Embedding error: {e}")

        # Render page images (skipping specified pages)
        page_image_repo = PageImageRepository(session)
        images_dir = Path("output/page_images") / str(rulebook.id)
        images_dir.mkdir(parents=True, exist_ok=True)

        doc = fitz.open(pdf_path)
        for page_num in range(len(doc)):
            # Skip pages if requested (page_num is 0-indexed, skip_pages is 1-indexed)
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

        # Update rulebook
        rulebook.total_pages = processed_doc.metadata.total_pages
        rulebook.processed = True

        return {
            "success": True,
            "chunks_created": len(chunks),
            "pages_processed": processed_doc.metadata.total_pages,
            "pages_skipped": pages_skipped,
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }


def get_game_names() -> list[str]:
    """Get list of game names."""
    session = get_db_session()
    if not session:
        return []

    try:
        from src.rulebook_processor.database import GameRepository
        repo = GameRepository(session)
        games = repo.get_all()
        return [g.name for g in games]
    finally:
        session.close()


def find_duplicates(rulebooks) -> dict[UUID, str]:
    """Find duplicate rulebooks based on file hash."""
    hash_to_first = {}
    duplicates = {}

    for rb in sorted(rulebooks, key=lambda r: r.uploaded_at):
        if rb.file_hash and rb.is_active:
            if rb.file_hash in hash_to_first:
                duplicates[rb.id] = hash_to_first[rb.file_hash]
            else:
                hash_to_first[rb.file_hash] = rb.name

    return duplicates

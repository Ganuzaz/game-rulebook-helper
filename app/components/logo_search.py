"""Logo search component for finding game images."""

import asyncio
import streamlit as st
from pathlib import Path

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


def render_logo_search(game_name: str, key_prefix: str = "logo") -> dict | None:
    """Render a logo search component with multiple input options.

    Args:
        game_name: Default search query (game name)
        key_prefix: Prefix for session state keys

    Returns:
        Dict with selected logo info or None
    """
    from src.rulebook_processor.services import GameSearchService

    st.subheader("Game Logo (Optional)")

    # Initialize session state
    if f"{key_prefix}_results" not in st.session_state:
        st.session_state[f"{key_prefix}_results"] = []
    if f"{key_prefix}_selected_url" not in st.session_state:
        st.session_state[f"{key_prefix}_selected_url"] = None
    if f"{key_prefix}_upload_bytes" not in st.session_state:
        st.session_state[f"{key_prefix}_upload_bytes"] = None

    # Tabs for different input methods
    tab1, tab2, tab3 = st.tabs(["Enter URL", "Upload File", "Search Web"])

    with tab1:
        # Direct URL input
        st.caption("Paste an image URL from Google Images, BoardGameGeek, or any website")
        url_input = st.text_input(
            "Image URL",
            placeholder="https://example.com/game-logo.png",
            key=f"{key_prefix}_url_input",
        )

        if url_input:
            st.write("**Preview:**")
            try:
                st.image(url_input, width=200)
                if st.button("Use this image", key=f"{key_prefix}_use_url", type="primary"):
                    st.session_state[f"{key_prefix}_selected_url"] = url_input
                    st.session_state[f"{key_prefix}_source"] = "url"
                    st.success("Image selected!")
            except Exception:
                st.error("Could not load image from URL. Please check the URL.")

    with tab2:
        # File upload
        uploaded_file = st.file_uploader(
            "Upload logo image",
            type=["png", "jpg", "jpeg", "gif", "webp"],
            key=f"{key_prefix}_upload",
        )

        if uploaded_file:
            st.write("**Preview:**")
            st.image(uploaded_file, width=200)

            # Store the bytes for later saving
            st.session_state[f"{key_prefix}_upload_bytes"] = uploaded_file.getvalue()
            st.session_state[f"{key_prefix}_upload_name"] = uploaded_file.name
            st.session_state[f"{key_prefix}_source"] = "upload"
            st.success("Image ready to use!")

    with tab3:
        # Web image search (experimental)
        st.caption("Search for images (may not always work due to API limits)")
        col1, col2 = st.columns([3, 1])
        with col1:
            search_query = st.text_input(
                "Search for game images",
                value=f"{game_name} board game box" if game_name else "",
                placeholder="Enter search query...",
                key=f"{key_prefix}_search_query",
            )
        with col2:
            st.write("")
            st.write("")
            search_clicked = st.button("Search", key=f"{key_prefix}_search_btn", type="primary")

        if search_clicked and search_query:
            with st.spinner("Searching for images..."):
                service = GameSearchService()
                results = asyncio.run(service.search_images(search_query, limit=8))
                st.session_state[f"{key_prefix}_results"] = results
                st.session_state[f"{key_prefix}_selected_url"] = None

            if not results:
                st.info("No results found. Try using 'Enter URL' tab instead - search for the image in your browser and copy the image URL.")

        # Display search results
        results = st.session_state[f"{key_prefix}_results"]
        if results:
            st.write("**Click an image to select it:**")

            cols_per_row = 4
            for i in range(0, len(results), cols_per_row):
                cols = st.columns(cols_per_row)
                for j, col in enumerate(cols):
                    idx = i + j
                    if idx >= len(results):
                        break

                    result = results[idx]
                    img_url = result.get("thumbnail") or result.get("url")

                    with col:
                        if img_url:
                            # Check if selected
                            is_selected = st.session_state[f"{key_prefix}_selected_url"] == result.get("url")

                            try:
                                st.image(img_url, use_container_width=True)
                            except Exception:
                                st.write("(Image failed)")
                                continue

                            btn_label = "Selected" if is_selected else "Select"
                            btn_type = "primary" if is_selected else "secondary"

                            if st.button(btn_label, key=f"{key_prefix}_sel_{idx}", type=btn_type, use_container_width=True):
                                st.session_state[f"{key_prefix}_selected_url"] = result.get("url")
                                st.session_state[f"{key_prefix}_source"] = "search"
                                st.rerun()

    # Show what's selected
    st.divider()
    selected_url = st.session_state.get(f"{key_prefix}_selected_url")
    upload_bytes = st.session_state.get(f"{key_prefix}_upload_bytes")
    source = st.session_state.get(f"{key_prefix}_source")

    if selected_url and source in ("search", "url"):
        st.success("Logo selected from URL")
        return {
            "type": "url",
            "url": selected_url,
        }
    elif upload_bytes and source == "upload":
        st.success("Logo selected from upload")
        ext = st.session_state.get(f"{key_prefix}_upload_name", "image.png").split(".")[-1]
        return {
            "type": "upload",
            "bytes": upload_bytes,
            "extension": ext,
        }

    return None


async def download_and_save_logo(logo_info: dict, game_name: str) -> str | None:
    """Download/save a logo based on the selection.

    Args:
        logo_info: Dict with logo selection info
        game_name: Name of the game

    Returns:
        Path to saved image or None
    """
    from src.rulebook_processor.services import GameSearchService

    if not logo_info:
        return None

    service = GameSearchService()

    if logo_info.get("type") == "url":
        return await service.download_from_url(logo_info["url"], game_name)
    elif logo_info.get("type") == "upload":
        return service.save_uploaded_logo(
            logo_info["bytes"],
            game_name,
            logo_info.get("extension", "png")
        )

    return None

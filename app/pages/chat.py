"""Chat page for asking questions about board game rules."""

import asyncio
import streamlit as st
from pathlib import Path

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from components.game_selector import render_game_selector
from components.page_viewer import render_page_viewer


def get_db_session():
    """Get database session."""
    try:
        from src.rulebook_processor.database import get_db_session
        return get_db_session()
    except Exception as e:
        st.error(f"Database connection failed: {e}")
        return None


def get_ai_provider():
    """Get AI provider."""
    try:
        from src.rulebook_processor.ai import AnthropicProvider
        return AnthropicProvider()
    except Exception as e:
        st.error(f"AI provider initialization failed: {e}")
        return None


def get_embedding_provider():
    """Get embedding provider."""
    try:
        from src.rulebook_processor.ai.embeddings import OpenAIEmbeddings
        return OpenAIEmbeddings()
    except Exception as e:
        st.error(f"Embedding provider initialization failed: {e}")
        return None


def render():
    """Render the chat page."""
    st.title("💬 Ask About Rules")

    # Game selector in sidebar
    with st.sidebar:
        st.subheader("Select Game")
        selected_game = render_game_selector()

        if selected_game:
            st.session_state.selected_game_id = selected_game["id"]

            # Show loaded rulebooks
            st.divider()
            st.subheader("Loaded Rulebooks")
            session = get_db_session()
            if session:
                try:
                    from src.rulebook_processor.database import RulebookRepository
                    repo = RulebookRepository(session)
                    rulebooks = repo.get_by_game(selected_game["id"])

                    for rb in rulebooks:
                        status = "✓" if rb.processed else "⏳"
                        type_emoji = {
                            "base": "📗",
                            "expansion": "📘",
                            "errata": "📙",
                            "faq": "📕",
                        }.get(rb.rulebook_type.value, "📄")
                        st.write(f"{status} {type_emoji} {rb.name}")

                    if not rulebooks:
                        st.info("No rulebooks uploaded yet")
                finally:
                    session.close()

    # Main chat area
    if not st.session_state.selected_game_id:
        st.info("👈 Select a game from the sidebar to start asking questions")
        return

    # Chat history
    chat_container = st.container()

    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

                # Show sources and page images for assistant messages
                if msg["role"] == "assistant" and "sources" in msg:
                    with st.expander("📖 Sources"):
                        for source in msg["sources"]:
                            st.write(
                                f"**{source['rulebook_name']}** "
                                f"({source['rulebook_type'].upper()}) - "
                                f"Page {source['page_number']}"
                            )
                            if source.get("section_title"):
                                st.write(f"Section: {source['section_title']}")

                    # Show page images
                    if "page_images" in msg and msg["page_images"]:
                        render_page_viewer(msg["page_images"])

    # Chat input
    if prompt := st.chat_input("Ask about the rules..."):
        # Add user message
        st.session_state.chat_history.append({
            "role": "user",
            "content": prompt,
        })

        with st.chat_message("user"):
            st.markdown(prompt)

        # Generate response
        with st.chat_message("assistant"):
            with st.spinner("Searching rulebooks..."):
                response = asyncio.run(
                    generate_response(prompt, st.session_state.selected_game_id)
                )

            st.markdown(response["answer"])

            # Show sources
            if response["sources"]:
                with st.expander("📖 Sources"):
                    for source in response["sources"]:
                        st.write(
                            f"**{source['rulebook_name']}** "
                            f"({source['rulebook_type'].upper()}) - "
                            f"Page {source['page_number']}"
                        )
                        if source.get("section_title"):
                            st.write(f"Section: {source['section_title']}")

            # Show page images
            if response["page_images"]:
                render_page_viewer(response["page_images"])

        # Add assistant message to history
        st.session_state.chat_history.append({
            "role": "assistant",
            "content": response["answer"],
            "sources": response["sources"],
            "page_images": response["page_images"],
        })


async def generate_response(query: str, game_id: str) -> dict:
    """Generate a response to the user's query.

    Args:
        query: User's question
        game_id: ID of the selected game

    Returns:
        Dict with answer, sources, and page images
    """
    from uuid import UUID

    session = get_db_session()
    if not session:
        return {
            "answer": "Sorry, I couldn't connect to the database.",
            "sources": [],
            "page_images": [],
        }

    try:
        ai_provider = get_ai_provider()
        embedding_provider = get_embedding_provider()

        if not ai_provider or not embedding_provider:
            return {
                "answer": "Sorry, AI services are not available. Please check your API keys.",
                "sources": [],
                "page_images": [],
            }

        from src.rulebook_processor.search import VectorSearch
        from src.rulebook_processor.database import GameRepository

        # Get game name
        game_repo = GameRepository(session)
        game = game_repo.get_by_id(UUID(game_id))
        game_name = game.name if game else None

        # Search for relevant chunks
        vector_search = VectorSearch(session, embedding_provider)
        results = await vector_search.search(
            query=query,
            game_id=UUID(game_id),
            top_k=5,
            similarity_threshold=0.5,
        )

        if not results:
            return {
                "answer": "I couldn't find any relevant rules in the uploaded rulebooks. "
                          "Please make sure rulebooks have been uploaded and processed for this game.",
                "sources": [],
                "page_images": [],
            }

        # Convert to context
        context = vector_search.results_to_context(results)

        # Generate response
        ai_response = await ai_provider.generate_response(
            query=query,
            context=context,
            game_name=game_name,
        )

        # Build sources list
        sources = [
            {
                "rulebook_name": s.rulebook_name,
                "rulebook_type": s.rulebook_type,
                "page_number": s.page_number,
                "section_title": s.section_title,
            }
            for s in ai_response.sources
        ]

        # Get unique page images
        page_images = []
        seen_pages = set()
        for result in results:
            key = (result.rulebook_id, result.page_number)
            if key not in seen_pages and result.page_image_path:
                seen_pages.add(key)
                page_images.append({
                    "path": result.page_image_path,
                    "rulebook_name": result.rulebook_name,
                    "page_number": result.page_number,
                })

        return {
            "answer": ai_response.answer,
            "sources": sources,
            "page_images": page_images,
        }

    except Exception as e:
        return {
            "answer": f"Sorry, an error occurred: {str(e)}",
            "sources": [],
            "page_images": [],
        }
    finally:
        session.close()

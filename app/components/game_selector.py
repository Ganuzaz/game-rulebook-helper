"""Game selector component."""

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
    except Exception:
        return None


def render_game_selector() -> dict | None:
    """Render a game selection dropdown.

    Returns:
        Selected game dict with 'id' and 'name', or None if no selection
    """
    session = get_db_session()
    if not session:
        st.warning("Database not connected")
        return None

    try:
        from src.rulebook_processor.database import GameRepository

        repo = GameRepository(session)
        games = repo.get_all()

        if not games:
            st.info("No games available. Upload a rulebook first!")
            return None

        # Build options
        game_options = {g.name: {"id": str(g.id), "name": g.name} for g in games}

        # Get current selection
        current_selection = None
        if st.session_state.get("selected_game_id"):
            for game in games:
                if str(game.id) == st.session_state.selected_game_id:
                    current_selection = game.name
                    break

        # Render selectbox
        selected_name = st.selectbox(
            "Game",
            options=list(game_options.keys()),
            index=list(game_options.keys()).index(current_selection) if current_selection else 0,
            label_visibility="collapsed",
        )

        return game_options.get(selected_name)

    finally:
        session.close()


def render_game_selector_with_stats() -> dict | None:
    """Render a game selector with rulebook stats.

    Returns:
        Selected game dict with 'id', 'name', and 'rulebook_count'
    """
    session = get_db_session()
    if not session:
        st.warning("Database not connected")
        return None

    try:
        from src.rulebook_processor.database import GameRepository, RulebookRepository

        game_repo = GameRepository(session)
        rulebook_repo = RulebookRepository(session)

        games = game_repo.get_all()

        if not games:
            st.info("No games available")
            return None

        # Build options with stats
        game_data = {}
        for game in games:
            rulebooks = rulebook_repo.get_by_game(game.id)
            processed = sum(1 for r in rulebooks if r.processed)
            total = len(rulebooks)

            label = f"{game.name} ({processed}/{total} rulebooks)"
            game_data[label] = {
                "id": str(game.id),
                "name": game.name,
                "rulebook_count": total,
                "processed_count": processed,
            }

        selected_label = st.selectbox(
            "Select Game",
            options=list(game_data.keys()),
        )

        return game_data.get(selected_label)

    finally:
        session.close()

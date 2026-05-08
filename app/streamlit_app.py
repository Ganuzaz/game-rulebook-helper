"""Main Streamlit application for Board Game Rules Assistant."""

# Load environment variables from .env file (before any other imports)
from dotenv import load_dotenv
load_dotenv()

import streamlit as st

# Page configuration must be first Streamlit command
st.set_page_config(
    page_title="Board Game Rules Assistant",
    page_icon="🎲",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Import pages
from pages import chat, upload, manage, reprocess


def init_session_state():
    """Initialize session state variables."""
    if "current_page" not in st.session_state:
        st.session_state.current_page = "chat"
    if "selected_game_id" not in st.session_state:
        st.session_state.selected_game_id = None
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "db_connected" not in st.session_state:
        st.session_state.db_connected = False


def main():
    """Main application entry point."""
    init_session_state()

    # Sidebar navigation
    with st.sidebar:
        st.title("🎲 Rules Assistant")
        st.divider()

        # Navigation buttons
        if st.button("💬 Chat", use_container_width=True, type="primary" if st.session_state.current_page == "chat" else "secondary"):
            st.session_state.current_page = "chat"
            st.rerun()

        if st.button("📤 Upload", use_container_width=True, type="primary" if st.session_state.current_page == "upload" else "secondary"):
            st.session_state.current_page = "upload"
            st.rerun()

        if st.button("📚 Manage", use_container_width=True, type="primary" if st.session_state.current_page == "manage" else "secondary"):
            st.session_state.current_page = "manage"
            st.rerun()

        st.divider()

        # Connection status
        if st.session_state.db_connected:
            st.success("✓ Database connected")
        else:
            st.warning("⚠ Database not connected")

        # Settings
        with st.expander("⚙️ Settings"):
            st.text_input("API Key", type="password", key="api_key_input")
            if st.button("Save Settings"):
                st.success("Settings saved!")

    # Render current page
    if st.session_state.current_page == "chat":
        chat.render()
    elif st.session_state.current_page == "upload":
        upload.render()
    elif st.session_state.current_page == "manage":
        manage.render()
    elif st.session_state.current_page == "reprocess":
        reprocess.render()


if __name__ == "__main__":
    main()

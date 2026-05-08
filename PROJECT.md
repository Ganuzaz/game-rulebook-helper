# Board Game Rules Assistant

An AI-powered chatbot that helps you resolve board game rule ambiguities instantly.

## What It Does

Ever been in the middle of an intense game of Catan and gotten into a heated debate about whether you can build a road through an opponent's settlement? This assistant has your back.

### Features

- **Multi-Game Library**: Organize rulebooks by game - upload base rules, expansions, errata, FAQs
- **Version Management**: Keep multiple rulebook versions, detect duplicates automatically
- **Ask Anything**: "Can I trade on my first turn?" "What happens when the deck runs out?"
- **Get Instant Answers**: AI reads ALL rulebooks for your selected game
- **See the Source**: Every answer includes the exact page, section, AND which rulebook
- **Visual Proof**: See a screenshot of the rulebook page to settle any disputes

## How It Works

1. **Select or create a game** in your library
2. **Upload** rulebook PDFs (base rules, expansions, errata, FAQ)
3. The system **processes** each PDF, extracting text and images
4. **Select a game** from the dropdown to chat about
5. **Ask** your rule question in natural language
6. AI **searches** ALL rulebooks for that game using semantic similarity
7. **Get your answer** with rulebook name, page references, and screenshots

## User Interface

### Chat Page
- Select game from dropdown
- See which rulebooks are loaded for that game
- Ask questions and get answers with visual references

### Upload Page
- Add new games or upload to existing ones
- Choose rulebook type (Base / Expansion / Errata / FAQ)
- Automatic duplicate detection

### Manage Page
- View all games and their rulebooks
- Handle duplicate uploads (keep both, replace, delete)
- Delete outdated rulebooks

## Tech Stack

- **PDF Processing**: PyMuPDF for fast, accurate text/image extraction
- **Vector Database**: PostgreSQL + pgvector for semantic search
- **AI**: Anthropic Claude (swappable to OpenAI, local LLMs via abstraction layer)
- **Web Interface**: Streamlit for a clean, simple UI
- **Backend**: Python with SQLAlchemy

## Quick Start

```bash
# 1. Start the database
docker-compose up -d

# 2. Install dependencies
pip install -e .

# 3. Set your API key
export ANTHROPIC_API_KEY=your-key-here

# 4. Run the app
streamlit run app/streamlit_app.py
```

## Project Structure

```
pyplayground/
├── src/rulebook_processor/
│   ├── processor.py          # PDF processing
│   ├── pdf_reader.py         # PyMuPDF wrapper
│   ├── text_chunker.py       # Text chunking strategies
│   ├── image_extractor.py    # Image extraction
│   ├── models.py             # Pydantic data models
│   ├── config.py             # Configuration management
│   ├── pipeline.py           # End-to-end ingestion pipeline
│   ├── database/             # PostgreSQL + pgvector
│   │   ├── connection.py     # Database connection manager
│   │   ├── models.py         # SQLAlchemy models
│   │   └── repository.py     # CRUD operations
│   ├── ai/                   # AI provider abstraction
│   │   ├── base.py           # Abstract interface
│   │   ├── anthropic_provider.py
│   │   └── embeddings.py     # Embedding generation
│   └── search/               # Vector similarity search
│       └── vector_search.py
├── app/
│   ├── streamlit_app.py      # Main app with routing
│   ├── pages/
│   │   ├── chat.py           # Chat interface
│   │   ├── upload.py         # Upload page
│   │   └── manage.py         # Rulebook management
│   └── components/
│       ├── game_selector.py
│       ├── page_viewer.py
│       └── duplicate_resolver.py
├── config/
│   ├── default_config.yaml   # PDF processing config
│   └── app_config.yaml       # App configuration
├── docker-compose.yml        # PostgreSQL + pgvector
└── pyproject.toml            # Dependencies
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Streamlit Web UI                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ PDF Upload  │  │  Chat Box   │  │ Page/Image Display  │ │
│  └─────────────┘  └─────────────┘  └─────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     Backend Services                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ PDF Processor│  │ AI Provider  │  │ Vector Search    │  │
│  │ (PyMuPDF)    │  │ (Anthropic)  │  │ (pgvector)       │  │
│  └──────────────┘  └──────────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      PostgreSQL + pgvector                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ games        │  │ chunks       │  │ page_images      │  │
│  │ rulebooks    │  │ (embeddings) │  │ (screenshots)    │  │
│  └──────────────┘  └──────────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Database Schema

### Games Table
- `id` (UUID): Primary key
- `name` (VARCHAR): Game name (unique)
- `description` (TEXT): Optional description
- `created_at` (TIMESTAMP): Creation timestamp

### Rulebooks Table
- `id` (UUID): Primary key
- `game_id` (UUID): Foreign key to games
- `name` (VARCHAR): Rulebook name (e.g., "Base Rules", "Errata v1.2")
- `rulebook_type` (VARCHAR): Type (base, expansion, errata, faq)
- `filename` (VARCHAR): Original filename
- `file_hash` (VARCHAR): SHA256 hash for duplicate detection
- `total_pages` (INT): Number of pages
- `uploaded_at` (TIMESTAMP): Upload timestamp
- `processed` (BOOLEAN): Processing status
- `is_active` (BOOLEAN): Soft delete flag

### Chunks Table
- `id` (UUID): Primary key
- `rulebook_id` (UUID): Foreign key to rulebooks
- `page_number` (INT): Source page
- `text` (TEXT): Chunk content
- `chunk_type` (VARCHAR): Content type
- `section_title` (VARCHAR): Section context
- `embedding` (VECTOR): pgvector embedding
- `position` (JSONB): Spatial position

### Page Images Table
- `id` (UUID): Primary key
- `rulebook_id` (UUID): Foreign key to rulebooks
- `page_number` (INT): Page number
- `image_path` (VARCHAR): Path to image file
- `width`, `height` (INT): Dimensions

## Configuration

### Environment Variables
```bash
# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=rulebook_assistant
DB_USER=postgres
DB_PASSWORD=your-password

# AI Provider
ANTHROPIC_API_KEY=your-api-key

# Optional: OpenAI for embeddings
OPENAI_API_KEY=your-api-key
```

### App Configuration (config/app_config.yaml)
```yaml
database:
  host: ${DB_HOST}
  port: ${DB_PORT}
  name: ${DB_NAME}

ai:
  provider: anthropic
  model: claude-sonnet-4-20250514
  embedding_model: text-embedding-3-small

search:
  top_k: 5
  similarity_threshold: 0.7
```

## Development

### Prerequisites
- Python 3.9+
- Docker (for PostgreSQL)
- Anthropic API key

### Setup
```bash
# Clone and setup
git clone <repo>
cd pyplayground

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -e ".[dev]"

# Start database
docker-compose up -d

# Run tests
pytest

# Start app
streamlit run app/streamlit_app.py
```

## License

MIT

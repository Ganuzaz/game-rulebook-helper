# Claude Code Integration Plan

## Overview

This plan enables using Claude Code (CLI) as an alternative way to:
1. **Process PDFs** - Claude Code reads the PDF, extracts text, produces chunks, and stores them in the database
2. **Chat with RAG** - Claude Code queries the database for relevant chunks and uses them as context to answer rulebook questions

This leverages your Claude Code subscription instead of paying for separate API calls.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      Claude Code CLI                             │
│                                                                  │
│  User: "/process-rulebook path/to/rules.pdf --game Catan"       │
│                              │                                   │
│                              ▼                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Claude reads PDF → Extracts chunks → Stores in DB       │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
│  User: "/ask-rules --game Catan Can I build on ports?"          │
│                              │                                   │
│                              ▼                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Search DB for relevant chunks → Claude answers with     │   │
│  │  context from rulebook chunks                            │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    PostgreSQL + pgvector                         │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────────────────┐ │
│  │ games   │  │rulebooks│  │ chunks  │  │ embeddings (384d)   │ │
│  └─────────┘  └─────────┘  └─────────┘  └─────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## Implementation Plan

### Phase 1: CLI Scripts for Database Operations

Create Python CLI scripts that Claude Code can invoke to interact with the database.

**Files to create:**
```
scripts/
├── db_cli.py              # Main CLI entry point
├── process_pdf.py         # PDF processing script
├── search_chunks.py       # Semantic search script
├── list_games.py          # List available games
└── manage_rulebooks.py    # CRUD operations
```

### Phase 2: Claude Code Hooks/Skills

Create custom skills that Claude Code can use:

**Skills to create:**
```
.claude/
├── skills/
│   ├── process-rulebook.md    # Skill for processing PDFs
│   ├── ask-rules.md           # Skill for RAG chat
│   └── manage-games.md        # Skill for game management
```

---

## Detailed Task List

### Phase 1: CLI Database Interface

#### Task 1.1: Create unified DB CLI tool
**File:** `scripts/db_cli.py`

A Click-based CLI that provides subcommands:
```bash
# List games
python scripts/db_cli.py games list

# Add a game
python scripts/db_cli.py games add "Catan" --description "Trading game"

# List rulebooks for a game
python scripts/db_cli.py rulebooks list --game "Catan"

# Search chunks
python scripts/db_cli.py search "movement rules" --game "Catan" --limit 5

# Get chunk by ID or page
python scripts/db_cli.py chunks get --rulebook-id <id> --page 5
```

#### Task 1.2: Create PDF processing script
**File:** `scripts/process_pdf.py`

Script that:
1. Takes a PDF path and game name
2. Creates/finds the game in DB
3. Creates a rulebook entry
4. Outputs each page as text for Claude to chunk
5. Accepts chunks back and stores them with embeddings

```bash
# Extract pages for Claude to process
python scripts/process_pdf.py extract rules.pdf --output-dir ./temp_pages/

# Store chunks that Claude produced
python scripts/process_pdf.py store-chunks chunks.json --rulebook-id <id>
```

#### Task 1.3: Create semantic search script
**File:** `scripts/search_chunks.py`

Script that:
1. Takes a query string and optional game filter
2. Generates embedding for the query
3. Performs vector similarity search
4. Returns relevant chunks with metadata

```bash
python scripts/search_chunks.py "Can I trade on my first turn?" --game "Catan" --limit 5
```

Output format (JSON for Claude to parse):
```json
{
  "query": "Can I trade on my first turn?",
  "results": [
    {
      "chunk_id": "...",
      "text": "During the first round, players may not trade...",
      "page_number": 12,
      "rulebook": "Base Rules",
      "game": "Catan",
      "similarity": 0.89
    }
  ]
}
```

### Phase 2: Claude Code Skills

#### Task 2.1: Create process-rulebook skill
**File:** `.claude/skills/process-rulebook.md`

Skill that guides Claude to:
1. Read the PDF file
2. Extract text page by page
3. Identify logical chunks (rules, sections, examples)
4. Format chunks with metadata
5. Call the CLI to store them

#### Task 2.2: Create ask-rules skill
**File:** `.claude/skills/ask-rules.md`

Skill that guides Claude to:
1. Parse the user's question
2. Call search script to find relevant chunks
3. Use chunks as context
4. Provide answer with citations (page numbers, rulebook name)

#### Task 2.3: Create manage-games skill
**File:** `.claude/skills/manage-games.md`

Skill for:
1. Listing games and rulebooks
2. Adding/removing games
3. Viewing processing status

### Phase 3: Enhanced Chunking via Claude

#### Task 3.1: Smart chunking prompt
Create a prompt template that Claude uses to intelligently chunk rulebook pages:
- Identify section headers
- Group related rules
- Preserve numbered lists
- Handle tables
- Mark examples vs rules

#### Task 3.2: Chunk validation
Script to validate chunks before storing:
- Check minimum/maximum length
- Verify structure
- Detect duplicates

### Phase 4: RAG Chat Enhancements

#### Task 4.1: Multi-rulebook context
When answering, search across:
- Base rules
- Errata (prioritize newer)
- FAQ
- Expansions (if relevant)

#### Task 4.2: Citation formatting
Format answers with:
- Direct quotes from rulebook
- Page references
- Rulebook source (base vs errata)
- Confidence indicator

---

## File Structure After Implementation

```
pyplayground/
├── scripts/
│   ├── db_cli.py              # Unified CLI tool
│   ├── process_pdf.py         # PDF extraction/storage
│   ├── search_chunks.py       # Semantic search
│   └── chunk_validator.py     # Validate chunk quality
│
├── .claude/
│   └── skills/
│       ├── process-rulebook.md
│       ├── ask-rules.md
│       └── manage-games.md
│
├── src/rulebook_processor/
│   ├── cli/                   # CLI module
│   │   ├── __init__.py
│   │   ├── commands.py        # Click commands
│   │   └── formatters.py      # Output formatters
│   │
│   └── ... (existing code)
```

---

## Usage Examples

### Processing a new rulebook:
```
User: /process-rulebook ~/Downloads/catan_rules.pdf --game "Catan"

Claude: I'll process this PDF for you.
        [Reads PDF]
        [Extracts 32 pages]
        [Creates 145 chunks]
        [Generates embeddings]

        Done! Created 145 chunks from "Catan Base Rules" (32 pages).
        You can now ask questions about Catan rules.
```

### Asking about rules:
```
User: /ask-rules --game Catan Can I move the robber to my own hex?

Claude: [Searches database for relevant chunks]

        Based on the Catan Base Rules (page 8):

        > "You must move the robber to a different hex. You may
        > move it to a hex that you have a settlement on, but
        > you cannot steal from yourself."

        **Answer:** Yes, you can move the robber to a hex where you
        have a settlement, but you won't be able to steal a resource
        since you can't steal from yourself.

        📖 Source: Base Rules, Page 8
```

---

## Task Summary

| # | Task | Description | Status |
|---|------|-------------|--------|
| 1.1 | Create `db_cli.py` | Unified CLI for DB operations | ✅ Done |
| 1.2 | Create `process_pdf.py` | PDF extraction and chunk storage | ✅ Done |
| 1.3 | Create `search_chunks.py` | Semantic search interface | ✅ Done |
| 2.1 | Create process-rulebook skill | Skill for PDF processing | ✅ Done |
| 2.2 | Create ask-rules skill | Skill for RAG chat | ✅ Done |
| 2.3 | Create manage-games skill | Skill for game CRUD | ✅ Done |
| 3.1 | Smart chunking prompt | Better chunk extraction | 🔄 Included in skill |
| 3.2 | Chunk validation | Quality checks | 📋 Future |
| 4.1 | Multi-rulebook context | Search across all rulebooks | ✅ Done |
| 4.2 | Citation formatting | Better answer formatting | ✅ Done |

---

## Quick Reference

### Process a New Rulebook
```bash
# 1. Initialize
python scripts/process_pdf.py init ~/rules.pdf --game "Catan" --name "Base Rules"

# 2. Read PDF and create chunks.json (use Claude to read PDF)

# 3. Store chunks
python scripts/process_pdf.py store-chunks -r <rulebook-id> -f chunks.json

# 4. Generate embeddings
python scripts/process_pdf.py generate-embeddings -r <rulebook-id>

# 5. Mark processed
python scripts/process_pdf.py mark-processed <rulebook-id>
```

### Search Rules
```bash
python scripts/search_chunks.py "Can I trade?" --game "Catan" --format markdown
```

### Database Management
```bash
python scripts/db_cli.py games list
python scripts/db_cli.py stats
python scripts/db_cli.py search "movement" --game "Catan"
```

---

## Dependencies

No new dependencies needed - uses existing:
- `click` - CLI framework
- `sqlalchemy` - Database ORM
- `sentence-transformers` - Local embeddings
- `pgvector` - Vector search

---

## Next Steps

1. Start with Task 1.1 (db_cli.py) - foundational CLI
2. Then Task 1.3 (search_chunks.py) - enables RAG
3. Then Task 2.2 (ask-rules skill) - chat interface
4. Then Task 1.2 + 2.1 - PDF processing flow

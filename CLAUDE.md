# Project Instructions for Claude

## Board Game Rules Assistant

This project has a **local database** of board game rulebooks. When users ask questions about board game rules, **always search the database first** instead of using web search.

## How to Answer Rule Questions

When a user asks about board game rules (e.g., "Can I move diagonally?", "How does combat work?", "What happens when..."):

1. **Search the database** using this command:
   ```bash
   source venv/bin/activate && python scripts/search_chunks.py "user's question" --game "Game Name" --format context
   ```

2. **Review the results** - they include relevant rule text with page numbers

3. **Answer the question** based on the search results, citing the page numbers

## Available Games

To see what games are in the database:
```bash
source venv/bin/activate && python scripts/db_cli.py games list
```

## Example

User: "How do I move a unit in Warcrow?"

```bash
source venv/bin/activate && python scripts/search_chunks.py "how do I move a unit" --game "Warcrow" --format context
```

Then answer based on the returned chunks, citing the page numbers.

## Other Useful Commands

- **Search all games**: Omit `--game` to search across all rulebooks
- **Database stats**: `python scripts/db_cli.py stats`
- **Rulebook info**: `python scripts/db_cli.py rulebooks list`

## Important

- Do NOT use web search for rule questions - use the local database
- Always cite page numbers from the search results
- If no results found, tell the user the rulebook may not be in the database yet

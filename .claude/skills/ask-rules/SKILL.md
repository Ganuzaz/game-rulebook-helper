---
name: ask-rules
description: Answer board game rule questions using vector search on the local rulebook database.
argument-hint: "[question about game rules]"
allowed-tools: Bash(source venv/bin/activate && python scripts/db_cli.py *)
---

# Ask Rules Skill

Answer board game rule questions using semantic vector search on the rulebook database.

## When to Use

Use this skill when the user asks about board game rules, such as:
- "Can I trade on my first turn in Catan?"
- "How does scoring work in Wingspan?"
- "What happens when the deck runs out?"

## How It Works

1. **Vector search** finds the most relevant chunks using embeddings
2. **Review results** with similarity scores
3. **Provide an answer** based on the official rulebook text
4. **Cite sources** with page numbers and rulebook names

## Steps

### Step 1: Search for Relevant Chunks

```bash
source venv/bin/activate && python scripts/db_cli.py search "<user's question>" --game "<game name>" --limit 10
```

This uses vector similarity search to find the most relevant rule chunks.

Options:
- `--game "<name>"` - Filter to a specific game (optional but recommended)
- `--limit N` - Number of results (default: 5, use 10 for complex questions)
- `--threshold 0.5` - Minimum similarity score (0-1)

### Step 2: Review the Results

The search returns chunks with:
- **similarity** score (higher = more relevant)
- **text** content
- **page_number** for citation
- **rulebook** name (Base Rules, Errata, FAQ, etc.)
- **section_title** if available

### Step 3: Formulate Your Answer

Based on the search results:

1. **Directly answer the question** using information from the top-scoring chunks
2. **Quote relevant text** when it directly answers the question
3. **Synthesize information** if the answer spans multiple chunks
4. **Acknowledge uncertainty** if results don't clearly answer the question

### Step 4: Cite Your Sources

Always include citations:

```
Source: [Rulebook Name], Page [X]
```

For multiple sources:
```
Sources:
  - Base Rules, Page 12
  - Errata v1.2, Page 3
```

## Example

**User:** How do I score points in Warcrow?

**Claude runs:**
```bash
source venv/bin/activate && python scripts/db_cli.py search "how to score points" --game "Warcrow" --limit 10
```

**Results show chunks about Victory Points, objectives, etc.**

**Answer:**
In Warcrow, you score Victory Points (VP) through several methods:

1. **Controlling objectives** - You gain VP at the end of each round for objectives you control
2. **Completing missions** - Secondary missions give additional VP when accomplished
3. **Eliminating enemy units** - Some game modes award VP for destroying enemy models

> "At the end of each game round, players score 1 VP for each objective marker they control."

Source: Warcrow Rulebook, Page 28

## Available Games

To see what games are in the database:

```bash
source venv/bin/activate && python scripts/db_cli.py games list
```

## Tips

- Use `--limit 10` for complex questions that might span multiple rules
- If no results found, the game may not be in the database yet
- Higher similarity scores (>0.7) indicate strong matches
- Prioritize errata/FAQ results over base rules for clarifications

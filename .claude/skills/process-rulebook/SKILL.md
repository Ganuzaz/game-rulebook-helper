---
name: process-rulebook
description: Process a PDF rulebook and store intelligent chunks in the database. Use when user wants to add a new rulebook.
argument-hint: "[path to PDF file]"
allowed-tools: Bash(source venv/bin/activate && python scripts/process_pdf.py *) Read Write
---

# Process Rulebook Skill

Process a PDF rulebook and store intelligent chunks in the database.

## When to Use

Use this skill when the user wants to:
- Add a new rulebook to the database
- Process a PDF for rule searching
- Upload game rules for the assistant

## Overview

This skill guides you through:
1. Initializing the rulebook in the database
2. Reading the PDF page by page (as images if needed)
3. Extracting intelligent chunks (rules, sections, examples)
4. Storing chunks with proper metadata
5. Generating embeddings for search

## Steps

### Step 1: Initialize the Rulebook

First, create a database entry for the rulebook:

```bash
source venv/bin/activate && python scripts/process_pdf.py init "path/to/rules.pdf" \
    --game "Game Name" \
    --name "Base Rules" \
    --type base
```

Types: `base`, `expansion`, `errata`, `faq`

This will output a `rulebook_id` that you'll need for subsequent steps.

### Step 2: Read and Process Each Page

If the PDF has extractable text:
```bash
source venv/bin/activate && python scripts/process_pdf.py page "path/to/rules.pdf" --page 1 --format text
```

If the PDF is image-based, render pages as images:
```bash
source venv/bin/activate && python scripts/process_pdf.py render-page "path/to/rules.pdf" --page 1 --output /tmp/page_1.png
```
Then use the Read tool to view the image.

As you read each page:

1. **Identify logical chunks** - Look for:
   - Section headers
   - Numbered rules (1., 2., etc.)
   - Bullet point lists
   - Examples and notes
   - Tables

2. **Extract meaningful chunks** - Each chunk should be:
   - Self-contained (understandable without context)
   - 100-500 words ideally
   - Focused on one topic/rule

3. **Note metadata** for each chunk:
   - Page number
   - Chunk type (header, rule, example, etc.)
   - Section title if applicable

### Step 3: Create Chunks JSON

Create a JSON file with the extracted chunks:

```json
[
  {
    "page": 1,
    "type": "header",
    "section": "Introduction",
    "text": "Welcome to Catan! This is a game about..."
  },
  {
    "page": 3,
    "type": "rule",
    "section": "Setup",
    "text": "1. Place the frame pieces to form the island border..."
  }
]
```

Chunk types: `header`, `rule`, `paragraph`, `example`, `table`, `note`

### Step 4: Store the Chunks

```bash
source venv/bin/activate && python scripts/process_pdf.py store-chunks \
    --rulebook-id <id> \
    --chunks-file chunks.json
```

### Step 5: Generate Embeddings

```bash
source venv/bin/activate && python scripts/process_pdf.py generate-embeddings --rulebook-id <id>
```

### Step 6: Mark as Processed

```bash
source venv/bin/activate && python scripts/process_pdf.py mark-processed <rulebook_id>
```

### Step 7: Verify

```bash
source venv/bin/activate && python scripts/process_pdf.py info <rulebook_id>
```

## Chunking Guidelines

### Good Chunks
- Self-contained: "During the Trade Phase, you may exchange resources with other players or the bank."
- Clear context: "MOVEMENT RULES: Units can move up to their speed value in spaces."

### Bad Chunks
- Too short: "Move your piece."
- Too long: (More than 500 words)
- Requires context: "As mentioned above, you can also..."
- Cut mid-sentence: "When you roll a 7, you must"

## Tips

- Process 5-10 pages at a time to manage context
- Focus on rules and gameplay, skip cover pages and legal text
- When in doubt, create smaller chunks (easier to combine than split)
- Include page numbers for all chunks for citations
- Preserve exact wording for rules (don't paraphrase)

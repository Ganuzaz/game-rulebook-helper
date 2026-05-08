#!/usr/bin/env python3
"""PDF processing script for Claude Code integration.

This script provides commands for:
1. Extracting PDF pages as text/images for Claude to process
2. Storing chunks that Claude produces into the database

Usage:
    # Create a new rulebook entry and extract pages
    python scripts/process_pdf.py init "path/to/rules.pdf" --game "Catan" --name "Base Rules"

    # Get a specific page for Claude to read
    python scripts/process_pdf.py page "path/to/rules.pdf" --page 5

    # Store chunks that Claude produced
    python scripts/process_pdf.py store-chunks --rulebook-id <id> --chunks-file chunks.json

    # Generate embeddings for chunks
    python scripts/process_pdf.py generate-embeddings --rulebook-id <id>
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()


def cmd_init(args):
    """Initialize a new rulebook and show basic info."""
    from src.rulebook_processor.database import (
        get_db_session, GameRepository, RulebookRepository
    )
    from src.rulebook_processor.database.models import RulebookType
    import fitz
    import hashlib

    pdf_path = Path(args.pdf_path).expanduser()
    if not pdf_path.exists():
        print("Error: PDF not found: " + str(pdf_path), file=sys.stderr)
        sys.exit(1)

    session = get_db_session()
    try:
        game_repo = GameRepository(session)
        rulebook_repo = RulebookRepository(session)

        # Get or create game
        game = game_repo.get_by_name(args.game)
        if not game:
            print(f"Creating new game: {args.game}")
            game = game_repo.create(name=args.game, description=args.description)

        # Compute file hash
        sha256 = hashlib.sha256()
        with open(pdf_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256.update(chunk)
        file_hash = sha256.hexdigest()

        # Check for duplicates
        existing = rulebook_repo.check_duplicate(game.id, file_hash)
        if existing:
            print(f"Warning: This PDF was already uploaded as '{existing.name}'")
            print(f"Existing rulebook ID: {existing.id}")
            if not args.force:
                print("Use --force to create anyway.")
                return

        # Get page count
        doc = fitz.open(str(pdf_path))
        total_pages = len(doc)
        doc.close()

        # Determine rulebook type
        type_map = {
            "base": RulebookType.BASE,
            "expansion": RulebookType.EXPANSION,
            "errata": RulebookType.ERRATA,
            "faq": RulebookType.FAQ,
        }
        rb_type = type_map.get(args.type, RulebookType.BASE)

        # Create rulebook
        rulebook = rulebook_repo.create(
            game_id=game.id,
            name=args.name or pdf_path.stem,
            filename=pdf_path.name,
            rulebook_type=rb_type,
            file_hash=file_hash,
            total_pages=total_pages,
        )

        # Save PDF path
        pdf_storage = Path("output/pdfs") / str(rulebook.id)
        pdf_storage.mkdir(parents=True, exist_ok=True)
        stored_path = pdf_storage / pdf_path.name

        import shutil
        shutil.copy2(pdf_path, stored_path)
        rulebook.pdf_path = str(stored_path)

        session.commit()

        # Output info
        result = {
            "rulebook_id": str(rulebook.id),
            "game": game.name,
            "name": rulebook.name,
            "type": rulebook.rulebook_type.value,
            "total_pages": total_pages,
            "pdf_path": str(stored_path),
            "status": "initialized",
            "next_step": f"Use 'python scripts/process_pdf.py page \"{pdf_path}\" --page N' to read pages",
        }

        print(json.dumps(result, indent=2))

    finally:
        session.close()


def cmd_page(args):
    """Extract a specific page from PDF for Claude to read."""
    import fitz

    pdf_path = Path(args.pdf_path)
    if not pdf_path.exists():
        print(f"Error: PDF not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    doc = fitz.open(str(pdf_path))

    if args.page < 1 or args.page > len(doc):
        print(f"Error: Page {args.page} out of range (1-{len(doc)})", file=sys.stderr)
        doc.close()
        sys.exit(1)

    page = doc[args.page - 1]  # 0-indexed
    total_pages = len(doc)

    # Extract text
    text = page.get_text()

    # Get text blocks with positions
    blocks = page.get_text("dict")["blocks"]
    text_blocks = [b for b in blocks if b.get("type") == 0]

    doc.close()

    result = {
        "page_number": args.page,
        "total_pages": total_pages,
        "text": text,
        "text_length": len(text),
        "block_count": len(text_blocks),
    }

    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        print(f"=== Page {args.page} of {total_pages} ===\n")
        print(text)


def cmd_store_chunks(args):
    """Store chunks from a JSON file into the database."""
    from src.rulebook_processor.database import (
        get_db_session, ChunkRepository, RulebookRepository
    )

    chunks_file = Path(args.chunks_file)
    if not chunks_file.exists():
        print(f"Error: Chunks file not found: {chunks_file}", file=sys.stderr)
        sys.exit(1)

    with open(chunks_file, "r") as f:
        chunks_data = json.load(f)

    session = get_db_session()
    try:
        rulebook_repo = RulebookRepository(session)
        chunk_repo = ChunkRepository(session)

        rulebook = rulebook_repo.get_by_id(UUID(args.rulebook_id))
        if not rulebook:
            print(f"Error: Rulebook not found: {args.rulebook_id}", file=sys.stderr)
            sys.exit(1)

        # Delete existing chunks if replacing
        if args.replace:
            deleted = chunk_repo.delete_by_rulebook(rulebook.id)
            print(f"Deleted {deleted} existing chunks")

        # Prepare chunk data
        bulk_data = []
        for item in chunks_data:
            bulk_data.append({
                "rulebook_id": rulebook.id,
                "page_number": item.get("page", 1),
                "text": item["text"],
                "chunk_type": item.get("type", "paragraph"),
                "section_title": item.get("section"),
            })

        # Create chunks
        chunks = chunk_repo.create_bulk(bulk_data)
        session.commit()

        result = {
            "rulebook_id": args.rulebook_id,
            "chunks_created": len(chunks),
            "chunk_ids": [str(c.id) for c in chunks],
        }

        print(json.dumps(result, indent=2))

    finally:
        session.close()


def cmd_generate_embeddings(args):
    """Generate embeddings for chunks that don't have them."""
    from src.rulebook_processor.database import get_db_session, ChunkRepository
    from src.rulebook_processor.ai.embeddings import get_embedding_provider

    session = get_db_session()
    try:
        chunk_repo = ChunkRepository(session)

        # Get chunks without embeddings
        chunks = chunk_repo.get_chunks_without_embeddings(
            rulebook_id=UUID(args.rulebook_id) if args.rulebook_id else None,
            limit=args.batch_size,
        )

        if not chunks:
            print("No chunks need embeddings.")
            return

        print(f"Generating embeddings for {len(chunks)} chunks...")

        # Get embedding provider (FastEmbed - fast, local, no API needed)
        provider = get_embedding_provider("fastembed")

        # Generate embeddings
        texts = [c.text for c in chunks]
        embeddings = asyncio.run(provider.embed_texts(texts))

        # Update chunks
        updates = [(c.id, emb) for c, emb in zip(chunks, embeddings)]
        updated = chunk_repo.update_embeddings_bulk(updates)
        session.commit()

        result = {
            "chunks_updated": updated,
            "batch_size": args.batch_size,
        }

        print(json.dumps(result, indent=2))

    finally:
        session.close()


def cmd_render_page_image(args):
    """Render a PDF page as an image for visual inspection."""
    import fitz

    pdf_path = Path(args.pdf_path)
    if not pdf_path.exists():
        print(f"Error: PDF not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    doc = fitz.open(str(pdf_path))

    if args.page < 1 or args.page > len(doc):
        print(f"Error: Page {args.page} out of range (1-{len(doc)})", file=sys.stderr)
        doc.close()
        sys.exit(1)

    page = doc[args.page - 1]

    # Render at higher resolution
    zoom = args.zoom
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)

    # Save image
    output_path = Path(args.output) if args.output else Path(f"page_{args.page}.png")
    pix.save(str(output_path))

    doc.close()

    print(f"Saved: {output_path} ({pix.width}x{pix.height})")


def cmd_info(args):
    """Show info about a rulebook."""
    from src.rulebook_processor.database import (
        get_db_session, RulebookRepository, ChunkRepository
    )

    session = get_db_session()
    try:
        rulebook_repo = RulebookRepository(session)
        chunk_repo = ChunkRepository(session)

        rulebook = rulebook_repo.get_by_id(UUID(args.rulebook_id))
        if not rulebook:
            print(f"Error: Rulebook not found: {args.rulebook_id}", file=sys.stderr)
            sys.exit(1)

        chunk_count = chunk_repo.count_by_rulebook(rulebook.id)
        chunks_with_embeddings = len([
            c for c in chunk_repo.get_by_rulebook(rulebook.id)
            if c.embedding is not None
        ])

        result = {
            "rulebook_id": str(rulebook.id),
            "name": rulebook.name,
            "game": rulebook.game.name if rulebook.game else "Unknown",
            "type": rulebook.rulebook_type.value,
            "total_pages": rulebook.total_pages,
            "processed": rulebook.processed,
            "chunks": {
                "total": chunk_count,
                "with_embeddings": chunks_with_embeddings,
                "without_embeddings": chunk_count - chunks_with_embeddings,
            },
            "pdf_path": rulebook.pdf_path,
        }

        print(json.dumps(result, indent=2))

    finally:
        session.close()


def cmd_mark_processed(args):
    """Mark a rulebook as processed."""
    from src.rulebook_processor.database import get_db_session, RulebookRepository

    session = get_db_session()
    try:
        rulebook_repo = RulebookRepository(session)
        success = rulebook_repo.mark_processed(UUID(args.rulebook_id))

        if success:
            session.commit()
            print(f"Marked rulebook {args.rulebook_id} as processed")
        else:
            print(f"Error: Rulebook not found", file=sys.stderr)
            sys.exit(1)

    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(
        description="PDF processing for Claude Code integration",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # init command
    init_parser = subparsers.add_parser(
        "init",
        help="Initialize a new rulebook from PDF",
    )
    init_parser.add_argument("pdf_path", help="Path to PDF file")
    init_parser.add_argument("--game", "-g", required=True, help="Game name")
    init_parser.add_argument("--name", "-n", help="Rulebook name (default: PDF filename)")
    init_parser.add_argument("--type", "-t", default="base",
                            choices=["base", "expansion", "errata", "faq"],
                            help="Rulebook type")
    init_parser.add_argument("--description", "-d", help="Game description")
    init_parser.add_argument("--force", "-f", action="store_true",
                            help="Create even if duplicate detected")
    init_parser.set_defaults(func=cmd_init)

    # page command
    page_parser = subparsers.add_parser(
        "page",
        help="Extract a specific page from PDF",
    )
    page_parser.add_argument("pdf_path", help="Path to PDF file")
    page_parser.add_argument("--page", "-p", type=int, required=True, help="Page number")
    page_parser.add_argument("--format", "-f", choices=["text", "json"], default="text")
    page_parser.set_defaults(func=cmd_page)

    # store-chunks command
    store_parser = subparsers.add_parser(
        "store-chunks",
        help="Store chunks from JSON file",
    )
    store_parser.add_argument("--rulebook-id", "-r", required=True, help="Rulebook ID")
    store_parser.add_argument("--chunks-file", "-f", required=True, help="JSON file with chunks")
    store_parser.add_argument("--replace", action="store_true",
                             help="Delete existing chunks first")
    store_parser.set_defaults(func=cmd_store_chunks)

    # generate-embeddings command
    embed_parser = subparsers.add_parser(
        "generate-embeddings",
        help="Generate embeddings for chunks",
    )
    embed_parser.add_argument("--rulebook-id", "-r", help="Rulebook ID (optional)")
    embed_parser.add_argument("--batch-size", "-b", type=int, default=100,
                             help="Batch size (default: 100)")
    embed_parser.set_defaults(func=cmd_generate_embeddings)

    # render-page command
    render_parser = subparsers.add_parser(
        "render-page",
        help="Render a PDF page as an image",
    )
    render_parser.add_argument("pdf_path", help="Path to PDF file")
    render_parser.add_argument("--page", "-p", type=int, required=True, help="Page number")
    render_parser.add_argument("--output", "-o", help="Output path (default: page_N.png)")
    render_parser.add_argument("--zoom", "-z", type=float, default=2.0,
                              help="Zoom factor (default: 2.0)")
    render_parser.set_defaults(func=cmd_render_page_image)

    # info command
    info_parser = subparsers.add_parser(
        "info",
        help="Show rulebook info",
    )
    info_parser.add_argument("rulebook_id", help="Rulebook ID")
    info_parser.set_defaults(func=cmd_info)

    # mark-processed command
    mark_parser = subparsers.add_parser(
        "mark-processed",
        help="Mark a rulebook as processed",
    )
    mark_parser.add_argument("rulebook_id", help="Rulebook ID")
    mark_parser.set_defaults(func=cmd_mark_processed)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

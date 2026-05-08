#!/usr/bin/env python3
"""Semantic search script for rulebook chunks.

This script performs vector similarity search on rulebook chunks.
Designed for use by Claude Code for RAG-based rule queries.

Usage:
    python scripts/search_chunks.py "Can I trade on my first turn?" --game "Catan"
    python scripts/search_chunks.py "movement rules" --limit 10
    python scripts/search_chunks.py "setup" --game "Catan" --format markdown

Output formats:
    - json: Full JSON output with all metadata (default)
    - markdown: Formatted for human reading
    - context: Minimal format for AI context injection
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()


def search(
    query: str,
    game: Optional[str] = None,
    limit: int = 5,
    threshold: float = 0.5,
) -> list[dict]:
    """Perform semantic search for chunks.

    Args:
        query: Search query text
        game: Optional game name to filter by
        limit: Maximum number of results
        threshold: Minimum similarity score (0-1)

    Returns:
        List of result dictionaries
    """
    from src.rulebook_processor.database import get_db_session, GameRepository
    from src.rulebook_processor.search.vector_search import VectorSearch

    session = get_db_session()
    try:
        # Get game ID if specified
        game_id = None
        if game:
            game_repo = GameRepository(session)
            game_obj = game_repo.get_by_name(game)
            if not game_obj:
                print(f"Error: Game '{game}' not found.", file=sys.stderr)
                sys.exit(1)
            game_id = game_obj.id

        # Perform search
        vector_search = VectorSearch(session)
        results = vector_search.search(
            query=query,
            game_id=game_id,
            limit=limit,
            threshold=threshold,
        )

        return results
    finally:
        session.close()


def format_json(query: str, game: Optional[str], results: list[dict]) -> str:
    """Format results as JSON."""
    output = {
        "query": query,
        "game": game,
        "count": len(results),
        "results": results,
    }
    return json.dumps(output, indent=2, default=str)


def format_markdown(query: str, game: Optional[str], results: list[dict]) -> str:
    """Format results as Markdown for human reading."""
    lines = []
    lines.append(f"## Search Results for: \"{query}\"")
    if game:
        lines.append(f"**Game:** {game}")
    lines.append(f"**Found:** {len(results)} results\n")

    for i, r in enumerate(results, 1):
        lines.append(f"### [{i}] {r['game']} - {r['rulebook']} (Page {r['page_number']})")
        lines.append(f"**Similarity:** {r['similarity']:.1%}")
        if r.get('section_title'):
            lines.append(f"**Section:** {r['section_title']}")
        lines.append(f"\n> {r['text']}\n")

    return "\n".join(lines)


def format_context(query: str, game: Optional[str], results: list[dict]) -> str:
    """Format results as minimal context for AI injection.

    This format is designed to be injected into an AI prompt as context.
    """
    lines = []
    lines.append(f"<context query=\"{query}\">")

    for i, r in enumerate(results, 1):
        source = f"{r['game']} - {r['rulebook']}, Page {r['page_number']}"
        if r.get('section_title'):
            source += f", Section: {r['section_title']}"

        lines.append(f"\n<source id=\"{i}\" ref=\"{source}\">")
        lines.append(r['text'])
        lines.append("</source>")

    lines.append("\n</context>")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Semantic search for rulebook chunks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python search_chunks.py "Can I trade resources?"
  python search_chunks.py "setup" --game "Catan" --limit 3
  python search_chunks.py "movement" --format markdown
  python search_chunks.py "scoring" --game "Wingspan" --format context
        """,
    )

    parser.add_argument("query", help="Search query text")
    parser.add_argument(
        "--game", "-g",
        help="Filter by game name",
    )
    parser.add_argument(
        "--limit", "-l",
        type=int,
        default=5,
        help="Maximum number of results (default: 5)",
    )
    parser.add_argument(
        "--threshold", "-t",
        type=float,
        default=0.5,
        help="Minimum similarity threshold 0-1 (default: 0.5)",
    )
    parser.add_argument(
        "--format", "-f",
        choices=["json", "markdown", "context"],
        default="json",
        help="Output format (default: json)",
    )

    args = parser.parse_args()

    # Perform search
    results = search(
        query=args.query,
        game=args.game,
        limit=args.limit,
        threshold=args.threshold,
    )

    # Format output
    if args.format == "json":
        output = format_json(args.query, args.game, results)
    elif args.format == "markdown":
        output = format_markdown(args.query, args.game, results)
    elif args.format == "context":
        output = format_context(args.query, args.game, results)

    print(output)


if __name__ == "__main__":
    main()

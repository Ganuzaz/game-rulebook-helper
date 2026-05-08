#!/usr/bin/env python3
"""Unified CLI for rulebook database operations.

This CLI provides commands for managing games, rulebooks, and chunks
in the rulebook assistant database. Designed to be used by Claude Code
for RAG-based rulebook queries.

Usage:
    python scripts/db_cli.py games list
    python scripts/db_cli.py games add "Catan" --description "Trading game"
    python scripts/db_cli.py rulebooks list --game "Catan"
    python scripts/db_cli.py chunks search "movement rules" --game "Catan"
"""

import json
import sys
from pathlib import Path
from typing import Optional
from uuid import UUID

import click
from dotenv import load_dotenv

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

load_dotenv()

from src.rulebook_processor.database import (
    get_db_session,
    GameRepository,
    RulebookRepository,
    ChunkRepository,
    PageImageRepository,
)


def get_session():
    """Get database session with error handling."""
    try:
        return get_db_session()
    except Exception as e:
        click.echo(f"Error: Could not connect to database: {e}", err=True)
        sys.exit(1)


def output_json(data, pretty: bool = True):
    """Output data as JSON."""
    if pretty:
        click.echo(json.dumps(data, indent=2, default=str))
    else:
        click.echo(json.dumps(data, default=str))


# ============================================================================
# Main CLI Group
# ============================================================================

@click.group()
@click.option('--json-output', '-j', is_flag=True, help='Output as JSON')
@click.pass_context
def cli(ctx, json_output):
    """Rulebook Database CLI - Manage games, rulebooks, and chunks."""
    ctx.ensure_object(dict)
    ctx.obj['json'] = json_output


# ============================================================================
# Games Commands
# ============================================================================

@cli.group()
def games():
    """Manage games in the database."""
    pass


@games.command('list')
@click.pass_context
def games_list(ctx):
    """List all games."""
    session = get_session()
    try:
        repo = GameRepository(session)
        all_games = repo.get_all()

        if ctx.obj.get('json'):
            output_json([g.to_dict() for g in all_games])
        else:
            if not all_games:
                click.echo("No games found.")
                return

            click.echo(f"\n{'ID':<36}  {'Name':<30}  {'Rulebooks':<10}")
            click.echo("-" * 80)
            for game in all_games:
                rulebook_count = len(game.rulebooks) if game.rulebooks else 0
                click.echo(f"{str(game.id):<36}  {game.name:<30}  {rulebook_count:<10}")
    finally:
        session.close()


@games.command('add')
@click.argument('name')
@click.option('--description', '-d', default=None, help='Game description')
@click.pass_context
def games_add(ctx, name, description):
    """Add a new game."""
    session = get_session()
    try:
        repo = GameRepository(session)

        # Check if exists
        existing = repo.get_by_name(name)
        if existing:
            click.echo(f"Error: Game '{name}' already exists.", err=True)
            sys.exit(1)

        game = repo.create(name=name, description=description)
        session.commit()

        if ctx.obj.get('json'):
            output_json(game.to_dict())
        else:
            click.echo(f"Created game: {game.name} (ID: {game.id})")
    finally:
        session.close()


@games.command('get')
@click.argument('name')
@click.pass_context
def games_get(ctx, name):
    """Get a game by name."""
    session = get_session()
    try:
        repo = GameRepository(session)
        game = repo.get_by_name(name)

        if not game:
            click.echo(f"Error: Game '{name}' not found.", err=True)
            sys.exit(1)

        if ctx.obj.get('json'):
            output_json(game.to_dict())
        else:
            click.echo(f"\nGame: {game.name}")
            click.echo(f"ID: {game.id}")
            click.echo(f"Description: {game.description or 'N/A'}")
            click.echo(f"Created: {game.created_at}")
            click.echo(f"Rulebooks: {len(game.rulebooks) if game.rulebooks else 0}")
    finally:
        session.close()


@games.command('delete')
@click.argument('name')
@click.option('--force', '-f', is_flag=True, help='Skip confirmation')
def games_delete(name, force):
    """Delete a game and all its rulebooks."""
    session = get_session()
    try:
        repo = GameRepository(session)
        game = repo.get_by_name(name)

        if not game:
            click.echo(f"Error: Game '{name}' not found.", err=True)
            sys.exit(1)

        if not force:
            rulebook_count = len(game.rulebooks) if game.rulebooks else 0
            if not click.confirm(f"Delete '{name}' and {rulebook_count} rulebook(s)?"):
                click.echo("Cancelled.")
                return

        repo.delete(game.id)
        session.commit()
        click.echo(f"Deleted game: {name}")
    finally:
        session.close()


# ============================================================================
# Rulebooks Commands
# ============================================================================

@cli.group()
def rulebooks():
    """Manage rulebooks in the database."""
    pass


@rulebooks.command('list')
@click.option('--game', '-g', default=None, help='Filter by game name')
@click.pass_context
def rulebooks_list(ctx, game):
    """List rulebooks, optionally filtered by game."""
    session = get_session()
    try:
        game_repo = GameRepository(session)
        rulebook_repo = RulebookRepository(session)

        if game:
            game_obj = game_repo.get_by_name(game)
            if not game_obj:
                click.echo(f"Error: Game '{game}' not found.", err=True)
                sys.exit(1)
            all_rulebooks = rulebook_repo.get_by_game(game_obj.id, active_only=True)
        else:
            # Get all games and their rulebooks
            all_games = game_repo.get_all()
            all_rulebooks = []
            for g in all_games:
                all_rulebooks.extend(rulebook_repo.get_by_game(g.id, active_only=True))

        if ctx.obj.get('json'):
            output_json([r.to_dict() for r in all_rulebooks])
        else:
            if not all_rulebooks:
                click.echo("No rulebooks found.")
                return

            click.echo(f"\n{'Name':<30}  {'Type':<12}  {'Pages':<6}  {'Game':<20}  {'Processed'}")
            click.echo("-" * 90)
            for rb in all_rulebooks:
                game_name = rb.game.name if rb.game else "Unknown"
                pages = str(rb.total_pages) if rb.total_pages else "?"
                processed = "Yes" if rb.processed else "No"
                click.echo(f"{rb.name:<30}  {rb.rulebook_type.value:<12}  {pages:<6}  {game_name:<20}  {processed}")
    finally:
        session.close()


@rulebooks.command('get')
@click.argument('rulebook_id')
@click.pass_context
def rulebooks_get(ctx, rulebook_id):
    """Get rulebook details by ID."""
    session = get_session()
    try:
        repo = RulebookRepository(session)
        chunk_repo = ChunkRepository(session)

        rulebook = repo.get_by_id(UUID(rulebook_id))
        if not rulebook:
            click.echo(f"Error: Rulebook not found.", err=True)
            sys.exit(1)

        chunk_count = chunk_repo.count_by_rulebook(rulebook.id)

        if ctx.obj.get('json'):
            data = rulebook.to_dict()
            data['chunk_count'] = chunk_count
            output_json(data)
        else:
            click.echo(f"\nRulebook: {rulebook.name}")
            click.echo(f"ID: {rulebook.id}")
            click.echo(f"Game: {rulebook.game.name if rulebook.game else 'Unknown'}")
            click.echo(f"Type: {rulebook.rulebook_type.value}")
            click.echo(f"Pages: {rulebook.total_pages or 'Unknown'}")
            click.echo(f"Chunks: {chunk_count}")
            click.echo(f"Processed: {'Yes' if rulebook.processed else 'No'}")
            click.echo(f"Uploaded: {rulebook.uploaded_at}")
    finally:
        session.close()


# ============================================================================
# Chunks Commands
# ============================================================================

@cli.group()
def chunks():
    """Manage and search text chunks."""
    pass


@chunks.command('list')
@click.option('--rulebook-id', '-r', required=True, help='Rulebook ID')
@click.option('--page', '-p', type=int, default=None, help='Filter by page number')
@click.option('--limit', '-l', type=int, default=20, help='Max results')
@click.pass_context
def chunks_list(ctx, rulebook_id, page, limit):
    """List chunks for a rulebook."""
    session = get_session()
    try:
        repo = ChunkRepository(session)

        if page:
            all_chunks = repo.get_by_page(UUID(rulebook_id), page)
        else:
            all_chunks = repo.get_by_rulebook(UUID(rulebook_id))

        all_chunks = list(all_chunks)[:limit]

        if ctx.obj.get('json'):
            output_json([c.to_dict() for c in all_chunks])
        else:
            if not all_chunks:
                click.echo("No chunks found.")
                return

            for i, chunk in enumerate(all_chunks):
                text_preview = chunk.text[:100] + "..." if len(chunk.text) > 100 else chunk.text
                click.echo(f"\n[{i+1}] Page {chunk.page_number} - {chunk.chunk_type or 'text'}")
                click.echo(f"    {text_preview}")
    finally:
        session.close()


@chunks.command('get')
@click.argument('chunk_id')
@click.pass_context
def chunks_get(ctx, chunk_id):
    """Get a specific chunk by ID."""
    session = get_session()
    try:
        repo = ChunkRepository(session)
        chunk = repo.get_by_id(UUID(chunk_id))

        if not chunk:
            click.echo("Error: Chunk not found.", err=True)
            sys.exit(1)

        if ctx.obj.get('json'):
            output_json(chunk.to_dict())
        else:
            click.echo(f"\nChunk ID: {chunk.id}")
            click.echo(f"Page: {chunk.page_number}")
            click.echo(f"Type: {chunk.chunk_type or 'text'}")
            click.echo(f"Section: {chunk.section_title or 'N/A'}")
            click.echo(f"Has Embedding: {'Yes' if chunk.embedding is not None else 'No'}")
            click.echo(f"\nText:\n{chunk.text}")
    finally:
        session.close()


@chunks.command('count')
@click.option('--game', '-g', default=None, help='Filter by game name')
@click.pass_context
def chunks_count(ctx, game):
    """Count chunks, optionally by game."""
    session = get_session()
    try:
        game_repo = GameRepository(session)
        rulebook_repo = RulebookRepository(session)
        chunk_repo = ChunkRepository(session)

        if game:
            game_obj = game_repo.get_by_name(game)
            if not game_obj:
                click.echo(f"Error: Game '{game}' not found.", err=True)
                sys.exit(1)

            rulebooks = rulebook_repo.get_by_game(game_obj.id)
            total = sum(chunk_repo.count_by_rulebook(rb.id) for rb in rulebooks)

            if ctx.obj.get('json'):
                output_json({"game": game, "total_chunks": total})
            else:
                click.echo(f"Total chunks for '{game}': {total}")
        else:
            # Count all
            games = game_repo.get_all()
            results = []
            grand_total = 0

            for g in games:
                rulebooks = rulebook_repo.get_by_game(g.id)
                count = sum(chunk_repo.count_by_rulebook(rb.id) for rb in rulebooks)
                results.append({"game": g.name, "chunks": count})
                grand_total += count

            if ctx.obj.get('json'):
                output_json({"games": results, "total": grand_total})
            else:
                click.echo(f"\n{'Game':<30}  {'Chunks':<10}")
                click.echo("-" * 42)
                for r in results:
                    click.echo(f"{r['game']:<30}  {r['chunks']:<10}")
                click.echo("-" * 42)
                click.echo(f"{'Total':<30}  {grand_total:<10}")
    finally:
        session.close()


@chunks.command('add')
@click.option('--rulebook-id', '-r', required=True, help='Rulebook ID')
@click.option('--page', '-p', type=int, required=True, help='Page number')
@click.option('--text', '-t', required=True, help='Chunk text')
@click.option('--type', 'chunk_type', default='paragraph', help='Chunk type')
@click.option('--section', '-s', default=None, help='Section title')
@click.pass_context
def chunks_add(ctx, rulebook_id, page, text, chunk_type, section):
    """Add a new chunk to a rulebook."""
    session = get_session()
    try:
        repo = ChunkRepository(session)

        chunk = repo.create(
            rulebook_id=UUID(rulebook_id),
            page_number=page,
            text=text,
            chunk_type=chunk_type,
            section_title=section,
        )
        session.commit()

        if ctx.obj.get('json'):
            output_json(chunk.to_dict())
        else:
            click.echo(f"Created chunk: {chunk.id}")
    finally:
        session.close()


@chunks.command('add-bulk')
@click.option('--rulebook-id', '-r', required=True, help='Rulebook ID')
@click.option('--file', '-f', 'input_file', required=True, type=click.Path(exists=True),
              help='JSON file with chunks')
@click.pass_context
def chunks_add_bulk(ctx, rulebook_id, input_file):
    """Add multiple chunks from a JSON file.

    JSON format:
    [
      {"page": 1, "text": "...", "type": "paragraph", "section": "Introduction"},
      {"page": 1, "text": "...", "type": "rule", "section": "Setup"}
    ]
    """
    session = get_session()
    try:
        repo = ChunkRepository(session)

        with open(input_file, 'r') as f:
            chunks_data = json.load(f)

        created = []
        for item in chunks_data:
            chunk_dict = {
                "rulebook_id": UUID(rulebook_id),
                "page_number": item.get("page", 1),
                "text": item["text"],
                "chunk_type": item.get("type", "paragraph"),
                "section_title": item.get("section"),
            }
            created.append(chunk_dict)

        chunks = repo.create_bulk(created)
        session.commit()

        if ctx.obj.get('json'):
            output_json({"created": len(chunks), "chunk_ids": [str(c.id) for c in chunks]})
        else:
            click.echo(f"Created {len(chunks)} chunks")
    finally:
        session.close()


# ============================================================================
# Search Command (most important for RAG)
# ============================================================================

@cli.command('search')
@click.argument('query')
@click.option('--game', '-g', default=None, help='Filter by game name')
@click.option('--limit', '-l', type=int, default=5, help='Max results')
@click.option('--threshold', '-t', type=float, default=0.5, help='Similarity threshold (0-1)')
@click.pass_context
def search(ctx, query, game, limit, threshold):
    """Semantic search for relevant chunks.

    This is the main command for RAG queries. Returns chunks
    most similar to the query, with metadata for citations.
    """
    session = get_session()
    try:
        from src.rulebook_processor.ai.embeddings import get_embedding_provider
        from src.rulebook_processor.search.vector_search import VectorSearch

        game_repo = GameRepository(session)

        # Get game ID if specified
        game_id = None
        if game:
            game_obj = game_repo.get_by_name(game)
            if not game_obj:
                click.echo(f"Error: Game '{game}' not found.", err=True)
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

        # Format output
        output = {
            "query": query,
            "game": game,
            "results": results,
            "count": len(results),
        }

        if ctx.obj.get('json'):
            output_json(output)
        else:
            click.echo(f"\nSearch: '{query}'")
            if game:
                click.echo(f"Game: {game}")
            click.echo(f"Found: {len(results)} results\n")
            click.echo("-" * 80)

            for i, result in enumerate(results):
                click.echo(f"\n[{i+1}] Score: {result['similarity']:.3f}")
                click.echo(f"    Game: {result['game']} | Rulebook: {result['rulebook']}")
                click.echo(f"    Page: {result['page_number']} | Type: {result['chunk_type']}")
                if result.get('section_title'):
                    click.echo(f"    Section: {result['section_title']}")
                click.echo(f"\n    {result['text'][:300]}...")
    finally:
        session.close()


# ============================================================================
# Utility Commands
# ============================================================================

@cli.command('stats')
@click.pass_context
def stats(ctx):
    """Show database statistics."""
    session = get_session()
    try:
        game_repo = GameRepository(session)
        rulebook_repo = RulebookRepository(session)
        chunk_repo = ChunkRepository(session)

        games = game_repo.get_all()
        total_games = len(games)
        total_rulebooks = 0
        total_chunks = 0
        total_pages = 0

        for g in games:
            rulebooks = rulebook_repo.get_by_game(g.id)
            total_rulebooks += len(rulebooks)
            for rb in rulebooks:
                total_chunks += chunk_repo.count_by_rulebook(rb.id)
                if rb.total_pages:
                    total_pages += rb.total_pages

        stats_data = {
            "games": total_games,
            "rulebooks": total_rulebooks,
            "chunks": total_chunks,
            "pages": total_pages,
        }

        if ctx.obj.get('json'):
            output_json(stats_data)
        else:
            click.echo("\n=== Database Statistics ===")
            click.echo(f"Games:     {total_games}")
            click.echo(f"Rulebooks: {total_rulebooks}")
            click.echo(f"Chunks:    {total_chunks}")
            click.echo(f"Pages:     {total_pages}")
    finally:
        session.close()


if __name__ == '__main__':
    cli()

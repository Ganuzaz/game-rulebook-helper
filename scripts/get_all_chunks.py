#!/usr/bin/env python3
"""Get all chunks for a game - let Claude search them directly."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from src.rulebook_processor.database import get_db_session, GameRepository, ChunkRepository


def main():
    parser = argparse.ArgumentParser(description="Get all chunks for a game")
    parser.add_argument("--game", "-g", required=True, help="Game name")
    parser.add_argument("--limit", "-l", type=int, default=200, help="Max chunks")
    args = parser.parse_args()

    session = get_db_session()
    try:
        game_repo = GameRepository(session)
        chunk_repo = ChunkRepository(session)

        game = game_repo.get_by_name(args.game)
        if not game:
            print(f"Game not found: {args.game}", file=sys.stderr)
            sys.exit(1)

        # Get all chunks for this game's rulebooks
        from sqlalchemy import text
        sql = text("""
            SELECT c.text, c.page_number, c.section_title, r.name as rulebook_name
            FROM chunks c
            JOIN rulebooks r ON c.rulebook_id = r.id
            WHERE r.game_id = :game_id
            AND r.is_active = true
            AND r.processed = true
            ORDER BY r.name, c.page_number
            LIMIT :limit
        """)

        result = session.execute(sql, {"game_id": str(game.id), "limit": args.limit})

        print(f"<rulebook game=\"{args.game}\">")
        for row in result:
            section = f" section=\"{row.section_title}\"" if row.section_title else ""
            print(f"\n<rule source=\"{row.rulebook_name}, Page {row.page_number}\"{section}>")
            print(row.text)
            print("</rule>")
        print("\n</rulebook>")

    finally:
        session.close()


if __name__ == "__main__":
    main()

---
name: manage-games
description: Manage games and rulebooks in the database. List games, check stats, view rulebook status.
argument-hint: "[command like 'list games' or 'stats']"
allowed-tools: Bash(source venv/bin/activate && python scripts/db_cli.py *)
---

# Manage Games Skill

Manage games and rulebooks in the database.

## When to Use

Use this skill when the user wants to:
- List available games
- Add or delete games
- View rulebook status
- Check database statistics

## Commands

### List All Games

```bash
source venv/bin/activate && python scripts/db_cli.py games list
```

With JSON output:
```bash
source venv/bin/activate && python scripts/db_cli.py -j games list
```

### Add a New Game

```bash
source venv/bin/activate && python scripts/db_cli.py games add "Game Name" --description "A fun strategy game"
```

### Get Game Details

```bash
source venv/bin/activate && python scripts/db_cli.py games get "Game Name"
```

### Delete a Game

```bash
source venv/bin/activate && python scripts/db_cli.py games delete "Game Name"
```

Add `--force` to skip confirmation.

### List Rulebooks

All rulebooks:
```bash
source venv/bin/activate && python scripts/db_cli.py rulebooks list
```

For a specific game:
```bash
source venv/bin/activate && python scripts/db_cli.py rulebooks list --game "Catan"
```

### View Rulebook Details

```bash
source venv/bin/activate && python scripts/db_cli.py rulebooks get <rulebook-id>
```

### Database Statistics

```bash
source venv/bin/activate && python scripts/db_cli.py stats
```

Shows total games, rulebooks, chunks, and pages.

### Search Chunks

Quick search:
```bash
source venv/bin/activate && python scripts/db_cli.py search "movement rules" --game "Catan" --limit 5
```

## JSON Output Mode

Add `-j` or `--json-output` for JSON formatted output:

```bash
source venv/bin/activate && python scripts/db_cli.py -j games list
source venv/bin/activate && python scripts/db_cli.py -j stats
```

## Tips

- Game names are case-sensitive
- Deleting a game deletes ALL associated rulebooks and chunks
- Use `--force` flags carefully
- Check `stats` periodically to see database growth

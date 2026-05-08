#!/bin/bash
# Database management script using Apple Container
# Usage: ./scripts/db.sh [start|stop|status|logs|reset|init|shell]

CONTAINER_NAME="rulebook-db"
IMAGE="pgvector/pgvector:pg16"

case "$1" in
  start)
    echo "Starting PostgreSQL with pgvector..."

    # Check if container exists
    if container list --all 2>/dev/null | grep -q "$CONTAINER_NAME"; then
      # Container exists, check if running
      if container list 2>/dev/null | grep -q "$CONTAINER_NAME"; then
        echo "✓ Database is already running"
        container list | grep "$CONTAINER_NAME"
        exit 0
      else
        # Start existing stopped container
        echo "Starting existing container..."
        container start "$CONTAINER_NAME"
      fi
    else
      # Create new container (without volume due to Apple Container permissions)
      echo "Creating new container..."
      container run \
        --name "$CONTAINER_NAME" \
        --env POSTGRES_USER=postgres \
        --env POSTGRES_PASSWORD=postgres \
        --env POSTGRES_DB=rulebook_assistant \
        --publish 5432:5432 \
        --detach \
        "$IMAGE"

      echo "Waiting for PostgreSQL to initialize..."
      sleep 5

      # Initialize extensions and schema
      echo "Initializing database..."
      container exec "$CONTAINER_NAME" psql -U postgres -d rulebook_assistant -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";" 2>/dev/null

      # Run init.sql
      SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
      if [ -f "$SCRIPT_DIR/init.sql" ]; then
        container exec "$CONTAINER_NAME" psql -U postgres -d rulebook_assistant -c "$(cat "$SCRIPT_DIR/init.sql")" 2>/dev/null
        echo "Schema initialized"
      fi
    fi

    sleep 2
    echo ""
    ./scripts/db.sh status
    ;;

  stop)
    echo "Stopping database..."
    container stop "$CONTAINER_NAME" 2>/dev/null || echo "Container not running"
    echo "Database stopped"
    ;;

  status)
    if container list 2>/dev/null | grep -q "$CONTAINER_NAME"; then
      echo "✓ Database is running"
      container list | grep "$CONTAINER_NAME"
    else
      echo "✗ Database is not running"
      if container list --all 2>/dev/null | grep -q "$CONTAINER_NAME"; then
        echo "  (container exists but is stopped - run './scripts/db.sh start')"
      else
        echo "  Run './scripts/db.sh start' to create and start the database"
      fi
    fi
    ;;

  logs)
    container logs "$CONTAINER_NAME" 2>&1 | tail -50
    ;;

  reset)
    echo "Resetting database (deleting container)..."
    container stop "$CONTAINER_NAME" 2>/dev/null || true
    container rm "$CONTAINER_NAME" 2>/dev/null || true
    echo "Database reset. Run './scripts/db.sh start' to start fresh."
    ;;

  init)
    echo "Re-initializing database schema..."
    SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
    container exec "$CONTAINER_NAME" psql -U postgres -d rulebook_assistant -c "$(cat "$SCRIPT_DIR/init.sql")"
    echo "Schema initialized"
    ;;

  shell)
    echo "Connecting to database..."
    container exec "$CONTAINER_NAME" psql -U postgres -d rulebook_assistant
    ;;

  *)
    echo "Usage: $0 {start|stop|status|logs|reset|init|shell}"
    echo ""
    echo "Commands:"
    echo "  start   Start the PostgreSQL container"
    echo "  stop    Stop the container"
    echo "  status  Check if database is running"
    echo "  logs    View database logs"
    echo "  reset   Delete container and start fresh"
    echo "  init    Re-initialize database schema"
    echo "  shell   Open psql shell"
    echo ""
    echo "Note: Data persists while container exists (even when stopped)."
    echo "      Use 'reset' only if you want to delete all data."
    exit 1
    ;;
esac

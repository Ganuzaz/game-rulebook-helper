"""Database connection management for PostgreSQL with pgvector."""

import os
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool


class DatabaseConnection:
    """Manages PostgreSQL database connections with connection pooling."""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        database: str | None = None,
        user: str | None = None,
        password: str | None = None,
        pool_size: int = 5,
        max_overflow: int = 10,
    ):
        """Initialize database connection.

        Args:
            host: Database host (default: from DB_HOST env var or localhost)
            port: Database port (default: from DB_PORT env var or 5432)
            database: Database name (default: from DB_NAME env var or rulebook_assistant)
            user: Database user (default: from DB_USER env var or postgres)
            password: Database password (default: from DB_PASSWORD env var or postgres)
            pool_size: Connection pool size
            max_overflow: Max overflow connections
        """
        self.host = host or os.getenv("DB_HOST", "localhost")
        self.port = port or int(os.getenv("DB_PORT", "5432"))
        self.database = database or os.getenv("DB_NAME", "rulebook_assistant")
        self.user = user or os.getenv("DB_USER", "postgres")
        self.password = password or os.getenv("DB_PASSWORD", "postgres")

        self._connection_string = (
            f"postgresql://{self.user}:{self.password}@"
            f"{self.host}:{self.port}/{self.database}"
        )

        self._engine = create_engine(
            self._connection_string,
            poolclass=QueuePool,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_pre_ping=True,  # Enable connection health checks
        )

        self._session_factory = sessionmaker(
            bind=self._engine,
            autocommit=False,
            autoflush=False,
        )

    @property
    def engine(self):
        """Get the SQLAlchemy engine."""
        return self._engine

    def get_session(self) -> Session:
        """Create a new database session."""
        return self._session_factory()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """Provide a transactional scope around a series of operations.

        Usage:
            with db.session_scope() as session:
                session.add(obj)
                # Auto-commits on success, rollbacks on exception
        """
        session = self.get_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def check_connection(self) -> bool:
        """Check if database connection is healthy."""
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def check_pgvector(self) -> bool:
        """Check if pgvector extension is installed."""
        try:
            with self._engine.connect() as conn:
                result = conn.execute(
                    text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
                )
                return result.fetchone() is not None
        except Exception:
            return False

    def close(self) -> None:
        """Close all connections in the pool."""
        self._engine.dispose()


# Global database connection instance
_db_connection: DatabaseConnection | None = None


def get_db_connection() -> DatabaseConnection:
    """Get or create the global database connection."""
    global _db_connection
    if _db_connection is None:
        _db_connection = DatabaseConnection()
    return _db_connection


def get_db_session() -> Session:
    """Get a new database session from the global connection."""
    return get_db_connection().get_session()


def init_db(
    host: str | None = None,
    port: int | None = None,
    database: str | None = None,
    user: str | None = None,
    password: str | None = None,
) -> DatabaseConnection:
    """Initialize the global database connection with custom settings.

    Args:
        host: Database host
        port: Database port
        database: Database name
        user: Database user
        password: Database password

    Returns:
        The initialized DatabaseConnection instance
    """
    global _db_connection
    _db_connection = DatabaseConnection(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
    )
    return _db_connection

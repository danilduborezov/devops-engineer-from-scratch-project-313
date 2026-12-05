"""Configure the database engine, initialize tables, and provide sessions."""

import os
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlmodel import Session, SQLModel, create_engine


def database_url(value: str) -> URL:
    """Parse a PostgreSQL URL and select Psycopg for PostgreSQL aliases.

    Args:
        value: Connection URL, such as the value of DATABASE_URL.

    Returns:
        A SQLAlchemy URL with the connection details and query options preserved.

    Raises:
        sqlalchemy.exc.ArgumentError: The connection URL cannot be parsed.
        ValueError: The connection URL does not use PostgreSQL with Psycopg.
    """
    url = make_url(value)
    if url.drivername in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise ValueError("Expected a PostgreSQL URL using Psycopg")
    return url


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize the database at startup and dispose of the engine at shutdown.

    Args:
        app: Application whose state holds the database engine.

    Yields:
        Control once the database connection and tables are ready.

    Raises:
        RuntimeError: DATABASE_URL is missing or empty.
    """
    if not (value := os.getenv("DATABASE_URL")):
        raise RuntimeError("DATABASE_URL must be set")

    engine = create_engine(database_url(value), pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(hashtext('links'))"))
            SQLModel.metadata.create_all(connection)
        app.state.engine = engine
        yield
    finally:
        engine.dispose()


def get_session(request: Request) -> Iterator[Session]:
    """Provide a database session for one request.

    Args:
        request: Incoming request to an application with an initialized engine.

    Yields:
        A session that closes when request processing finishes.
    """
    with Session(request.app.state.engine) as session:
        yield session

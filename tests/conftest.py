"""Shared test fixtures.

Provides a session-scoped SQLite test database and a FastAPI test client.
The DB schema is created once for the entire test session and the file is
removed at the end. Tables are cleared between tests for isolation.
"""

import os
from collections.abc import Generator

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, text

# Import models so they register with SQLModel.metadata
from app.models import Transaction  # noqa: F401

# Load .env for local development; CI provides env vars via secrets
load_dotenv()

TEST_DB_PATH = "test_transactions.db"
TEST_DB_URL = f"sqlite:///{TEST_DB_PATH}"


@pytest.fixture(scope="session")
def test_engine():
    """Create a session-scoped SQLite engine and schema.

    Yields the engine and removes the DB file when the session ends.
    """
    engine = create_engine(TEST_DB_URL, echo=False)
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)


@pytest.fixture(autouse=True)
def _clean_tables(test_engine):
    """Delete all rows from every table after each test."""
    yield
    with Session(test_engine) as session:
        for table in reversed(SQLModel.metadata.sorted_tables):
            session.execute(text(f"DELETE FROM {table.name}"))  # noqa: S608
        session.commit()


@pytest.fixture
def session(test_engine) -> Generator[Session, None, None]:
    """Yield a per-test DB session."""
    with Session(test_engine) as session:
        yield session


@pytest.fixture
def client(test_engine) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient wired to the test DB engine."""
    from app import app
    from app.database import get_session

    def _override_get_session():
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = _override_get_session
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()

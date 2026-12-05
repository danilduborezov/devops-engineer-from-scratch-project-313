import os
from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.schema import CreateSchema, DropSchema
from sqlmodel import create_engine

from backend.database import database_url
from backend.main import app


@pytest.fixture
def configured_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv("BASE_URL", raising=False)
    if not (test_url := os.getenv("TEST_DATABASE_URL")):
        pytest.fail("Set TEST_DATABASE_URL to a PostgreSQL database", pytrace=False)

    url = database_url(test_url)
    schema = f"test_{uuid4().hex}"
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(CreateSchema(schema))

        try:
            schema_url = url.update_query_dict({"options": f"-csearch_path={schema}"})
            monkeypatch.setenv("DATABASE_URL", schema_url.render_as_string(False))
            yield
        finally:
            with engine.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        engine.dispose()


@pytest.fixture
def client(configured_database: None) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client

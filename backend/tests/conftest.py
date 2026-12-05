import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db.models import Base
from app.main import create_app
from app.seed import DEMO_PASSWORD, seed_demo


@pytest.fixture(scope="session")
def test_database():
    raw_url = os.getenv("TEST_DATABASE_URL")
    if not raw_url:
        pytest.exit("Set TEST_DATABASE_URL to a PostgreSQL development database before running integration tests.")
    base = make_url(raw_url)
    if base.drivername == "postgresql":
        base = base.set(drivername="postgresql+psycopg")
    control = create_engine(base)
    schema = f"market_test_{uuid4().hex}"
    with control.begin() as connection:
        connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    url = base.update_query_dict({"options": f"-csearch_path={schema}"})
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
        environment.setenv("APP_SECRET", "integration-test-only-key-do-not-use-in-production")
        engine = create_engine(url)
        config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        try:
            command.upgrade(config, "head")
            yield engine, schema
        finally:
            engine.dispose()
            with control.begin() as connection:
                connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
            control.dispose()


@pytest.fixture
def db_engine(test_database):
    engine, schema = test_database
    tables = ", ".join(f'"{schema}"."{name}"' for name in Base.metadata.tables)
    with Session(engine) as db, db.begin():
        db.connection().exec_driver_sql(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE")
        seed_demo(db)
    return engine


@pytest.fixture
def client(db_engine):
    with TestClient(create_app()) as client:
        yield client


def sign_in(client, role="organizer"):
    response = client.post("/api/v1/auth/login", json={"email": f"{role}@example.com", "password": DEMO_PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def admin(client):
    sign_in(client)
    return client

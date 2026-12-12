import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def db_url(monkeypatch):
    default = "postgresql+psycopg://ai_sre:local-ai-sre-password@127.0.0.1:54329/ai_sre"
    url = make_url(os.environ.get("TEST_DATABASE_URL", default))
    if url.drivername != "postgresql+psycopg":
        pytest.fail("TEST_DATABASE_URL must point to a disposable PostgreSQL database")
    schema = f"intake_test_{uuid4().hex}"
    admin = create_engine(url, connect_args={"connect_timeout": 3})
    try:
        with admin.begin() as connection:
            connection.execute(CreateSchema(schema))
        try:
            scoped = url.update_query_dict({"options": f"-csearch_path={schema}"})
            monkeypatch.setenv(
                "DATABASE_URL", scoped.render_as_string(hide_password=False)
            )
            command.upgrade(Config(ROOT / "alembic.ini"), "head")
            yield scoped
        finally:
            with admin.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        admin.dispose()

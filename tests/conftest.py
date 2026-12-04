import os
import pathlib
import tempfile

# These must be set BEFORE the app is imported, because the database
# engine and settings are created at import time.
_db_file = pathlib.Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file.as_posix()}"
os.environ["TRANSITION_DELAY"] = "0"        # no 5-second waits in tests
os.environ["RATE_LIMIT"] = "1000/minute"    # don't hit the rate limiter

import pytest
from fastapi.testclient import TestClient

from app import models  # noqa: F401  (registers the tables)
from app.database import Base, engine
from app.main import app


@pytest.fixture(autouse=True)
def fresh_db():
    """Give every test an empty database."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _new_user_headers(client, name):
    r = client.post("/keys", json={"name": name})
    assert r.status_code == 201
    return {"X-API-Key": r.json()["api_key"]}


@pytest.fixture
def headers(client):
    return _new_user_headers(client, "test-user")


@pytest.fixture
def other_headers(client):
    return _new_user_headers(client, "other-user")
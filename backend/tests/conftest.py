import os

import pytest

os.environ["APP_ENV"] = "development"

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.database.session import engine, get_db
from backend.app.main import app


@pytest.fixture(autouse=True)
def no_real_virus_scanner(monkeypatch):
    """Tests run without ClamAV. Scanning has its own tests."""
    monkeypatch.setattr(
        "backend.app.api.v1.documents.scan_for_malware", lambda content: None
    )


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    """Everything the test saves is rolled back afterwards."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            app.dependency_overrides[get_db] = lambda: session
            yield session
            app.dependency_overrides.clear()
        transaction.rollback()
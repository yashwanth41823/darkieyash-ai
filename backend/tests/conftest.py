import os

import pytest

os.environ["APP_ENV"] = "development"

from fastapi.testclient import TestClient

from backend.app.main import app


@pytest.fixture
def client():
    return TestClient(app)
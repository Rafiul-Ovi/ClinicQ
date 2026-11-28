import pytest

from app.db import Database


@pytest.fixture
def db():
    database = Database(":memory:")
    yield database
    database.close()

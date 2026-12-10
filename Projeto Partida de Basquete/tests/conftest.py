import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.storage.database import DatabaseManager  # noqa: E402
from src.storage.seed import seed_database  # noqa: E402


@pytest.fixture
def db(tmp_path):
    manager = DatabaseManager(str(tmp_path / "test.db"))
    yield manager
    manager.close()


@pytest.fixture
def session(db):
    s = db.get_session_sync()
    seed_database(s, reset=True, seed=42)
    yield s
    s.close()

import os
import tempfile
from pathlib import Path

# Tests use a throwaway database file, never the real sentinel.db.
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_URL"] = "sqlite:///" + Path(_tmp.name).as_posix()


import pytest


@pytest.fixture(autouse=True)
def clean_database():
    from backend.app.db.database import Base, engine, init_db

    init_db()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    yield

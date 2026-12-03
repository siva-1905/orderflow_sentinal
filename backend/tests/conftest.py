import pytest


@pytest.fixture(autouse=True)
def clean_database():
    from backend.app.db.database import Base, engine, init_db

    init_db()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    yield
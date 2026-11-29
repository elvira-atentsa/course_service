from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import settings


def test_migrations_create_expected_tables(tmp_path, monkeypatch):
    db_file = tmp_path / "test_migration.sqlite3"
    url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setattr(settings, "database_url", url)

    command.upgrade(Config("alembic.ini"), "head")

    engine = create_engine(url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()

    assert {"courses", "course_performances", "alembic_version"} <= tables
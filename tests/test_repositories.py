"""Testes de integração dos repositórios SQL.

SQLite (arquivo temporário) sempre roda. PostgreSQL roda só quando
``KONEKTRON_TEST_PG=1`` e o banco ``konektron_test_db`` estiver disponível.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from dataclasses import replace  # noqa: E402

from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from konektron.domain.repositories import Snapshot  # noqa: E402
from konektron.infrastructure.config import load_config  # noqa: E402
from konektron.infrastructure.database import DatabaseFactory  # noqa: E402
from konektron.infrastructure.sql_repositories import SqlUnitOfWork  # noqa: E402


def _sqlite(tmp_path: Path) -> sessionmaker[Session]:
    config = replace(load_config(), db_engine="sqlite", sqlite_path=tmp_path / "teste.db")
    factory = DatabaseFactory(config)
    return factory.prepare(factory.create_engine())


def _postgres() -> sessionmaker[Session]:
    if os.getenv("KONEKTRON_TEST_PG") != "1":
        pytest.skip("PostgreSQL não habilitado (defina KONEKTRON_TEST_PG=1).")
    pytest.importorskip("psycopg")
    config = replace(load_config(), db_engine="postgres", db_name="konektron_test_db")
    factory = DatabaseFactory(config)
    try:
        return factory.prepare(factory.create_engine())
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"PostgreSQL indisponível: {exc}")


@pytest.fixture(params=["sqlite", "postgres"])
def sessions(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    yield _sqlite(tmp_path) if request.param == "sqlite" else _postgres()


def test_recent_files_upsert_and_order(sessions: sessionmaker[Session]) -> None:
    now = datetime.now(UTC)
    with SqlUnitOfWork(sessions) as uow:
        uow.recent_files.touch("/a.drawio", "a.drawio", now)
        uow.recent_files.touch("/b.drawio", "b.drawio", now + timedelta(seconds=1))
        uow.recent_files.touch("/a.drawio", "a.drawio", now + timedelta(seconds=2))
        uow.commit()
    with SqlUnitOfWork(sessions) as uow:
        names = [r.display_name for r in uow.recent_files.list(10)]
        uow.recent_files.remove("/b.drawio")
        uow.commit()
    assert names[:2] == ["a.drawio", "b.drawio"]
    with SqlUnitOfWork(sessions) as uow:
        assert [r.path for r in uow.recent_files.list(10)] == ["/a.drawio"]


def test_snapshots_add_list_get_prune(sessions: sessionmaker[Session]) -> None:
    base = datetime.now(UTC)
    with SqlUnitOfWork(sessions) as uow:
        ids = [
            uow.snapshots.add(Snapshot(None, "doc", f"<x{i}/>", "autosave", base + timedelta(seconds=i)))
            for i in range(5)
        ]
        removed = uow.snapshots.prune("doc", keep=3)
        uow.commit()
    assert removed == 2
    with SqlUnitOfWork(sessions) as uow:
        listed = uow.snapshots.list_for("doc", 10)
        latest = uow.snapshots.get(ids[-1])
    assert [s.id for s in listed] == list(reversed(ids[2:]))
    assert latest is not None and latest.content == "<x4/>"
    assert latest.created_at.tzinfo is not None


def test_settings_set_and_update(sessions: sessionmaker[Session]) -> None:
    with SqlUnitOfWork(sessions) as uow:
        uow.settings.set("ui.theme", "dark")
        uow.commit()
    with SqlUnitOfWork(sessions) as uow:
        uow.settings.set("ui.theme", "light")
        uow.commit()
    with SqlUnitOfWork(sessions) as uow:
        assert uow.settings.get("ui.theme") == "light"
        assert uow.settings.get("nao.existe") is None


def test_rollback_on_error(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(RuntimeError), SqlUnitOfWork(sessions) as uow:
        uow.settings.set("k", "v")
        raise RuntimeError("falha")
    with SqlUnitOfWork(sessions) as uow:
        assert uow.settings.get("k") is None

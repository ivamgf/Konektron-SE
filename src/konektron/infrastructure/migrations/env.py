"""Ambiente do Alembic. Usa a conexão passada pelo app (``config.attributes['connection']``)
ou, na linha de comando, a URL montada a partir do ``.env``."""

from __future__ import annotations

from alembic import context
from sqlalchemy import Connection

from konektron.infrastructure.orm import Base

config = context.config
target_metadata = Base.metadata


def _run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        # O SQLite tem ALTER TABLE limitado: o modo batch recria a tabela quando preciso.
        render_as_batch=connection.dialect.name == "sqlite",
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return
    # Execução via CLI: `alembic upgrade head` (lê o .env).
    from konektron.infrastructure.config import load_config
    from konektron.infrastructure.database import DatabaseFactory

    engine = DatabaseFactory(load_config()).create_engine()
    with engine.begin() as conn:
        _run(conn)


if context.is_offline_mode():
    raise SystemExit("O Konektron SE não usa migrations em modo offline.")
run_migrations_online()

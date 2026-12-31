"""Fábrica de conexão (SQLite embutido ou PostgreSQL local) e execução das migrations."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from konektron.domain.exceptions import DatabaseUnavailableError
from konektron.infrastructure.config import AppConfig

log = logging.getLogger(__name__)
MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


class DatabaseFactory:
    """Cria o engine certo conforme ``DB_ENGINE`` e prepara o banco no startup."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def create_engine(self) -> Engine:
        if self._config.is_sqlite:
            return self._sqlite_engine(self._config.sqlite_path)
        return self._postgres_engine()

    @staticmethod
    def _sqlite_engine(path: Path) -> Engine:
        path.parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(
            URL.create("sqlite", database=str(path)),
            # Conexões do pool podem ser usadas por threads de background (uma por vez).
            connect_args={"check_same_thread": False, "timeout": 5},
            pool_size=2,
            max_overflow=2,
        )

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.execute("PRAGMA journal_mode = WAL")
            cursor.execute("PRAGMA busy_timeout = 5000")
            cursor.close()

        return engine

    def _postgres_engine(self) -> Engine:
        cfg = self._config
        url = URL.create(
            "postgresql+psycopg",
            username=cfg.db_user,
            password=cfg.db_password,
            host=cfg.db_host,
            port=cfg.db_port,
            database=cfg.db_name,
        )
        return create_engine(url, pool_pre_ping=True, pool_size=4, max_overflow=4)

    # ------------------------------------------------------------------ startup
    def prepare(self, engine: Engine) -> sessionmaker[Session]:
        """Testa a conexão, aplica as migrations pendentes e devolve a fábrica de sessões."""
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            run_migrations(engine)
        except (SQLAlchemyError, OSError) as exc:
            log.exception("Banco de dados indisponível")
            raise DatabaseUnavailableError(
                f"Não foi possível abrir o banco de dados ({self._config.describe_database()})."
            ) from exc
        return sessionmaker(bind=engine, expire_on_commit=False)


def run_migrations(engine: Engine) -> None:
    """Executa ``alembic upgrade head`` programaticamente, com a conexão do app."""
    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR).replace("%", "%%"))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")


def backup_sqlite(engine: Engine, destination: Path) -> None:
    """Cópia consistente do banco SQLite, mesmo com o app aberto (``VACUUM INTO``)."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.exec_driver_sql("VACUUM INTO ?", (str(destination),))

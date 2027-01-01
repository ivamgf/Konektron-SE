"""Configuração lida do ``.env`` (ou das variáveis de ambiente)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from platformdirs import user_data_dir, user_log_dir

APP_NAME = "KonektronSE"
APP_DISPLAY_NAME = "Konektron SE"
APP_FULL_NAME = "Konektron - software engineering"
APP_VERSION = "1.3.0"


@dataclass(frozen=True, slots=True)
class AppConfig:
    db_engine: str  # "sqlite" | "postgres"
    sqlite_path: Path
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    packages_dir: Path
    log_dir: Path
    log_level: str

    @property
    def is_sqlite(self) -> bool:
        return self.db_engine == "sqlite"

    def describe_database(self) -> str:
        if self.is_sqlite:
            return f"SQLite · {self.sqlite_path}"
        return f"PostgreSQL · {self.db_user}@{self.db_host}:{self.db_port}/{self.db_name}"


def _project_root() -> Path:
    if getattr(sys, "frozen", False):  # executável gerado pelo PyInstaller
        return Path(sys.executable).parent
    return Path(__file__).resolve().parents[3]


def load_config(env_file: Path | None = None) -> AppConfig:
    """Lê o ``.env`` do projeto (ou do lado do executável) e devolve a configuração."""
    load_dotenv(env_file or _project_root() / ".env", override=False)
    engine = os.getenv("DB_ENGINE", "sqlite").strip().lower() or "sqlite"
    if engine not in ("sqlite", "postgres"):
        raise ValueError(f"DB_ENGINE inválido: {engine!r} (use 'sqlite' ou 'postgres').")

    data_dir = Path(user_data_dir(APP_NAME, appauthor=False, roaming=True))
    sqlite_raw = os.getenv("DB_SQLITE_PATH", "").strip()
    sqlite_path = Path(sqlite_raw).expanduser() if sqlite_raw else data_dir / "konektron.db"

    return AppConfig(
        db_engine=engine,
        sqlite_path=sqlite_path,
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "konektron_db"),
        db_user=os.getenv("DB_USER", "konektron_app"),
        db_password=os.getenv("DB_PASSWORD", ""),
        packages_dir=data_dir / "packages",
        log_dir=Path(user_log_dir(APP_NAME, appauthor=False)),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )

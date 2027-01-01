"""Composition root: monta todas as dependências e inicia a aplicação."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from konektron.infrastructure.config import APP_DISPLAY_NAME, APP_NAME, APP_VERSION, AppConfig, load_config


def configure_logging(config: AppConfig) -> None:
    config.log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    file_handler = RotatingFileHandler(config.log_dir / "konektron.log", maxBytes=1_000_000, backupCount=3,
                                       encoding="utf-8")
    file_handler.setFormatter(formatter)
    handlers: list[logging.Handler] = [file_handler]
    # Saída normal (stdout), não de erro: o PowerShell ISE trata qualquer texto em stderr como falha.
    # Com pythonw (atalho, sem console) não há stdout e o log vai só para o arquivo.
    if sys.stdout is not None:
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(formatter)
        handlers.append(console)
    root = logging.getLogger()
    root.setLevel(config.log_level)
    root.handlers[:] = handlers


APP_USER_MODEL_ID = "Konektron.KonektronSE.Desktop.1"


def set_windows_app_id() -> None:
    """Faz o Windows tratar o app como "Konektron SE" e não como o python.exe.

    Sem isso, a barra de tarefas agrupa a janela com o Python e mostra o ícone dele.
    Precisa ser chamado antes de criar qualquer janela.
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except (AttributeError, OSError):  # pragma: no cover - só no Windows
        logging.getLogger(__name__).warning("Não foi possível definir o AppUserModelID.")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    set_windows_app_id()

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication, QMessageBox

    from konektron.application.services import (
        BackupService,
        DocumentService,
        HistoryService,
        PackageService,
        SettingsService,
    )
    from konektron.domain.exceptions import DatabaseUnavailableError
    from konektron.domain.uml_catalog import UmlCatalog
    from konektron.infrastructure.database import DatabaseFactory, backup_sqlite
    from konektron.infrastructure.drawio_codec import DrawioCodec
    from konektron.infrastructure.package_codec import PackageFolder
    from konektron.infrastructure.sql_repositories import SqlUnitOfWork
    from konektron.ui.icons import app_icon, load_fonts
    from konektron.ui.main_window import AppContext, MainWindow
    from konektron.ui.theme.manager import ThemeManager

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(app_icon())
    app.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus)
    load_fonts()
    # Fontes padrão do draw.io → equivalentes do Windows.
    QFont.insertSubstitution("Helvetica", "Arial")

    try:
        config = load_config()
    except ValueError as exc:
        QMessageBox.critical(None, APP_DISPLAY_NAME, f"Configuração inválida no .env:\n\n{exc}")
        return 1
    configure_logging(config)
    log = logging.getLogger("konektron")
    log.info("Iniciando %s %s (%s)", APP_DISPLAY_NAME, APP_VERSION, config.describe_database())

    factory = DatabaseFactory(config)
    try:
        engine = factory.create_engine()
        session_factory = factory.prepare(engine)
    except (DatabaseUnavailableError, ImportError) as exc:
        hint = (
            "Verifique se a pasta de dados pode ser gravada."
            if config.is_sqlite
            else "Verifique se o PostgreSQL está rodando e se o .env está correto "
            "(DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD)."
        )
        QMessageBox.critical(None, APP_DISPLAY_NAME, f"{exc}\n\n{hint}")
        return 1

    uow_factory = lambda: SqlUnitOfWork(session_factory)  # noqa: E731
    codec = DrawioCodec()
    catalog = UmlCatalog()
    packages = PackageService(catalog, PackageFolder(config.packages_dir))
    unreadable = packages.load_installed()
    history = HistoryService(codec, uow_factory)
    documents = DocumentService(codec, uow_factory, history, catalog)
    settings = SettingsService(uow_factory)
    backup = BackupService((lambda dest: backup_sqlite(engine, dest)) if config.is_sqlite else None)
    theme = ThemeManager(app)
    theme.apply(settings.theme())

    window = MainWindow(AppContext(config, documents, history, settings, backup, catalog, theme, packages))
    window.show()
    if unreadable:
        names = ", ".join(path.name for path in unreadable)
        window.toast.show_message(f"Pacotes importados que não puderam ser carregados: {names}", "error", 6000)
    files = [Path(a) for a in argv[1:] if not a.startswith("-")]
    if files:
        window.open_paths(files)
    code = app.exec()
    engine.dispose()
    return code


if __name__ == "__main__":
    raise SystemExit(main())

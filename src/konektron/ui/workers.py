"""Execução de tarefas em segundo plano (nunca bloqueia a thread da interface)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

log = logging.getLogger(__name__)
_alive: set[_Relay] = set()


class _Relay(QObject):
    """Vive na thread da interface; recebe os sinais do worker por conexão enfileirada."""

    finished = Signal(object)
    failed = Signal(object)

    def __init__(
        self,
        on_done: Callable[[Any], None] | None,
        on_error: Callable[[BaseException], None] | None,
    ) -> None:
        super().__init__()
        self._on_done = on_done
        self._on_error = on_error
        self.finished.connect(self._handle_finished)
        self.failed.connect(self._handle_failed)

    @Slot(object)
    def _handle_finished(self, result: object) -> None:
        _alive.discard(self)
        if self._on_done is not None:
            self._on_done(result)

    @Slot(object)
    def _handle_failed(self, error: object) -> None:
        _alive.discard(self)
        if self._on_error is not None and isinstance(error, BaseException):
            self._on_error(error)


class _Worker(QRunnable):
    def __init__(self, fn: Callable[[], Any], relay: _Relay) -> None:
        super().__init__()
        self._fn = fn
        self._relay = relay

    def run(self) -> None:
        try:
            result = self._fn()
        except Exception as exc:  # noqa: BLE001 - repassado para a interface
            log.exception("Falha em tarefa de segundo plano")
            self._relay.failed.emit(exc)
        else:
            self._relay.finished.emit(result)


def run_async(
    fn: Callable[[], Any],
    on_done: Callable[[Any], None] | None = None,
    on_error: Callable[[BaseException], None] | None = None,
) -> None:
    """Executa ``fn`` no pool de threads; os callbacks rodam na thread da interface."""
    relay = _Relay(on_done, on_error)
    _alive.add(relay)
    QThreadPool.globalInstance().start(_Worker(fn, relay))

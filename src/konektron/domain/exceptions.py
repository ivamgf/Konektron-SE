"""Exceções de domínio do Konektron SE."""


class KonektronError(Exception):
    """Base de todas as exceções da aplicação."""


class InvalidDiagramError(KonektronError):
    """O conteúdo não é um diagrama draw.io válido ou o modelo ficaria inconsistente."""


class CellNotFoundError(KonektronError):
    def __init__(self, cell_id: str) -> None:
        super().__init__(f"Elemento não encontrado: {cell_id}")
        self.cell_id = cell_id


class UnsupportedFileError(KonektronError):
    """O tipo de arquivo não é suportado."""


class InvalidPackageError(KonektronError):
    """O arquivo não é um pacote de elementos válido."""


class PaletteEntryNotFoundError(KonektronError):
    def __init__(self, key: str) -> None:
        super().__init__(f"Elemento de paleta não encontrado: {key}")
        self.key = key


class SnapshotNotFoundError(KonektronError):
    def __init__(self, snapshot_id: int) -> None:
        super().__init__(f"Versão não encontrada: {snapshot_id}")
        self.snapshot_id = snapshot_id


class DatabaseUnavailableError(KonektronError):
    """Não foi possível abrir ou migrar o banco de dados local."""

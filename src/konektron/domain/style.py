"""Value object que representa a string de estilo de uma célula do draw.io.

Formato do draw.io: ``nomeDeEstilo;chave=valor;chave2=valor2;``.
Tokens sem ``=`` são nomes de estilo (ex.: ``ellipse``, ``swimlane``, ``text``).
"""

from __future__ import annotations

from dataclasses import dataclass

# Nomes de estilo que, no draw.io, equivalem a uma forma.
_SHAPE_NAMES = frozenset(
    {
        "ellipse",
        "rhombus",
        "triangle",
        "swimlane",
        "text",
        "line",
        "label",
        "image",
        "rounded",
        "group",
        "edgeLabel",
    }
)


@dataclass(frozen=True, slots=True)
class Style:
    """Estilo imutável. Preserva a ordem original dos tokens para salvar sem perdas."""

    names: tuple[str, ...] = ()
    values: tuple[tuple[str, str], ...] = ()

    # ------------------------------------------------------------------ fábrica
    @classmethod
    def parse(cls, text: str | None) -> Style:
        if not text:
            return cls()
        names: list[str] = []
        values: dict[str, str] = {}
        for raw in text.split(";"):
            token = raw.strip()
            if not token:
                continue
            if "=" in token:
                key, _, value = token.partition("=")
                values[key.strip()] = value.strip()
            else:
                names.append(token)
        return cls(tuple(names), tuple(values.items()))

    # ------------------------------------------------------------------ leitura
    def get(self, key: str, default: str | None = None) -> str | None:
        for k, v in self.values:
            if k == key:
                return v
        return default

    def has(self, key: str) -> bool:
        return any(k == key for k, _ in self.values)

    def float(self, key: str, default: float) -> float:
        value = self.get(key)
        if value is None or value == "":
            return default
        try:
            return float(value)
        except ValueError:
            return default

    def flag(self, key: str, default: bool = False) -> bool:
        value = self.get(key)
        if value is None:
            return default
        return value not in ("0", "false", "False", "")

    def has_name(self, name: str) -> bool:
        return name in self.names

    @property
    def shape(self) -> str:
        """Nome da forma: ``shape=...`` tem prioridade sobre o nome de estilo."""
        explicit = self.get("shape")
        if explicit:
            return explicit
        for name in self.names:
            if name in _SHAPE_NAMES:
                return name
        return "rectangle"

    # ------------------------------------------------------------------ escrita
    def with_value(self, key: str, value: str | None) -> Style:
        """Retorna um novo Style com a chave alterada (``None`` remove a chave)."""
        if value is None:
            return Style(self.names, tuple((k, v) for k, v in self.values if k != key))
        if self.has(key):
            return Style(self.names, tuple((k, value if k == key else v) for k, v in self.values))
        return Style(self.names, (*self.values, (key, value)))

    def with_values(self, changes: dict[str, str | None]) -> Style:
        style = self
        for key, value in changes.items():
            style = style.with_value(key, value)
        return style

    def to_string(self) -> str:
        parts = [*self.names, *(f"{k}={v}" for k, v in self.values)]
        return ";".join(parts) + (";" if parts else "")

    def __str__(self) -> str:  # pragma: no cover - conveniência
        return self.to_string()

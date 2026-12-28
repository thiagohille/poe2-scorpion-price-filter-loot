"""Utilitários de data/hora (UTC)."""

from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Agora em UTC com timezone aware."""
    return datetime.now(UTC)


def parse_iso_datetime(value: str | None) -> datetime | None:
    """Converte ISO-8601 (inclusive com 'Z') em datetime aware; inválido -> None."""
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def format_dt(value: datetime | None) -> str:
    """Formata para exibição/DB em ISO-8601 UTC."""
    if value is None:
        return ""
    return value.astimezone(UTC).isoformat()

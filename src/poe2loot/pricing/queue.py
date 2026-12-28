"""Orçamento de requisições por sessão (o recurso mais escasso do sistema)."""

from __future__ import annotations


class BudgetExhausted(RuntimeError):
    """Orçamento de buscas da sessão esgotado; o item deve ficar pendente na fila."""


class RequestBudget:
    """Contador de buscas/fetches usados numa sessão."""

    def __init__(self, *, max_searches: int = 500, max_fetch_batches: int | None = None) -> None:
        if max_searches < 0:
            raise ValueError("max_searches deve ser >= 0")
        self.max_searches = max_searches
        self.max_fetch_batches = max_fetch_batches
        self.searches_used = 0
        self.fetch_batches_used = 0

    @property
    def searches_remaining(self) -> int:
        return max(0, self.max_searches - self.searches_used)

    def can_search(self) -> bool:
        return self.searches_used < self.max_searches

    def note_search(self) -> None:
        self.searches_used += 1

    def can_fetch(self) -> bool:
        return self.max_fetch_batches is None or self.fetch_batches_used < self.max_fetch_batches

    def note_fetch(self) -> None:
        self.fetch_batches_used += 1

    def snapshot(self) -> dict[str, int]:
        return {
            "searches_used": self.searches_used,
            "max_searches": self.max_searches,
            "searches_remaining": self.searches_remaining,
            "fetch_batches_used": self.fetch_batches_used,
        }

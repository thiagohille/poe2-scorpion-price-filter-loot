"""Modelos de mercado: anúncios do Trade2 e snapshot de câmbio."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class UnknownCurrencyError(ValueError):
    """Moeda de um anúncio sem taxa de conversão conhecida no snapshot."""


class SearchResult(BaseModel):
    search_id: str
    ids: list[str] = Field(default_factory=list)
    total: int = 0
    complexity: int | None = None


class Listing(BaseModel):
    """Anúncio normalizado do Trade2 (preço + vendedor + data de listagem)."""

    listing_id: str | None = None
    item_name: str = ""
    type_line: str = ""
    base_type: str = ""
    rarity: str = ""
    ilvl: int | None = None
    price_amount: float
    currency: str
    indexed_at: datetime | None = None
    seller: str | None = None
    trade_type: str | None = None
    #: Descrições dos mods explícitos (com os valores rolados) usadas para medir a força do anúncio.
    explicit_mods: list[str] = Field(default_factory=list)


class StatFilter(BaseModel):
    """Filtro de stat para a query de similaridade."""

    stat_id: str
    min_value: float


class CurrencySnapshot(BaseModel):
    """Taxas de câmbio congeladas para a sessão (base = Exalted Orb)."""

    league: str
    base: str = "exalted"
    rates: dict[str, float]
    divine_rate: float
    fetched_at: datetime
    source: str = "poe2scout"

    def rate(self, currency: str) -> float:
        key = currency.strip().lower()
        if key not in self.rates:
            raise UnknownCurrencyError(currency)
        return float(self.rates[key])

    def to_exalted(self, amount: float, currency: str) -> float:
        return float(amount) * self.rate(currency)

    def to_divine(self, amount_ex: float) -> float:
        if self.divine_rate <= 0:
            return 0.0
        return amount_ex / self.divine_rate


class PriceDisplay(BaseModel):
    """Preço pronto para exibição em uma moeda escolhida."""

    amount: float
    currency: str
    text: str
    exalted_equivalent: float

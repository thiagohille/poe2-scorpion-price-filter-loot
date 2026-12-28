"""Resultado da precificação: Valuation, faixa, confiança, tier e amostras."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from poe2loot.models.item import ItemFamily
from poe2loot.timeutil import utcnow


class Tier(StrEnum):
    """Classificação visual do item."""

    JUNK = "junk"  # 🔴
    MEDIUM = "medium"  # 🟡
    HIGH = "high"  # 🟢
    UNKNOWN = "unknown"  # sem preço


class Confidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class PriceQuote(BaseModel):
    """Uma amostra de anúncio considerada (ou descartada com motivo)."""

    listing_id: str | None = None
    price_ex: float | None = None
    currency: str
    amount: float
    seller: str | None = None
    indexed_at: datetime | None = None
    age_hours: float | None = None
    included: bool = True
    reason: str | None = None


class Valuation(BaseModel):
    """Parecer completo e explicável do Pricing Engine para um item."""

    strategy: str
    family: ItemFamily
    tier: Tier = Tier.UNKNOWN
    confidence: Confidence = Confidence.LOW
    estimated_ex: float | None = None
    estimated_div: float | None = None
    low_ex: float | None = None
    high_ex: float | None = None
    suggested_amount: float | None = None
    suggested_currency: str | None = None
    suggested_text: str | None = None
    reason: str = ""
    samples_used: int = 0
    samples_total: int = 0
    outliers_removed: int = 0
    query: dict[str, Any] | None = None
    relaxation_level: int = 0
    trade_search_id: str | None = None
    trade_url: str | None = None
    quotes: list[PriceQuote] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utcnow)

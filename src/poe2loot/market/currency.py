"""Normalização de moeda e formatação de preços (Exalted / Divine)."""

from __future__ import annotations

import math

from poe2loot.models.market import CurrencySnapshot, PriceDisplay

CURRENCY_LABELS: dict[str, tuple[str, str]] = {
    "exalted": ("Exalted Orb", "Exalted Orbs"),
    "divine": ("Divine Orb", "Divine Orbs"),
    "chaos": ("Chaos Orb", "Chaos Orbs"),
}


def _round_half_up(value: float, digits: int = 0) -> float:
    factor = 10**digits
    return math.floor(value * factor + 0.5) / factor


def _format_amount(amount: float) -> str:
    if abs(amount - round(amount)) < 1e-9:
        return str(int(round(amount)))
    return f"{amount:.1f}"


def display_label(currency: str) -> str:
    key = currency.strip().lower()
    if key in CURRENCY_LABELS:
        return CURRENCY_LABELS[key][0]
    return key.replace("_", " ").title()


def make_display(amount: float, currency: str, exalted_equivalent: float | None = None) -> PriceDisplay:
    key = currency.strip().lower()
    singular, plural = CURRENCY_LABELS.get(key, (display_label(key), f"{display_label(key)}s"))
    label = singular if abs(amount - 1.0) < 1e-9 else plural
    return PriceDisplay(
        amount=amount,
        currency=key,
        text=f"{_format_amount(amount)} {label}",
        exalted_equivalent=exalted_equivalent if exalted_equivalent is not None else amount,
    )


def currency_triplet(exalted: float, snapshot: CurrencySnapshot) -> dict[str, float]:
    """Equivalências nas três moedas de referência do mercado (base Exalted): Exalted, Chaos e Divine."""
    chaos_rate = snapshot.rates.get("chaos")
    return {
        "exalted": exalted,
        "chaos": exalted / chaos_rate if chaos_rate and chaos_rate > 0 else 0.0,
        "divine": snapshot.to_divine(exalted),
    }


def suggest_display(
    exalted: float, snapshot: CurrencySnapshot, *, divine_display_threshold: float = 1.0
) -> PriceDisplay:
    """Escolhe a moeda de exibição e arredonda o preço sugerido.

    - Acima do limiar (default 1 Divine) → Divine com 1 casa decimal.
    - Abaixo → Exalted inteiro (mínimo 1).
    """
    if exalted <= 0:
        return make_display(0.0, "exalted", 0.0)
    if snapshot.divine_rate > 0 and exalted >= snapshot.divine_rate * divine_display_threshold:
        amount = max(0.1, _round_half_up(exalted / snapshot.divine_rate, 1))
        return make_display(amount, "divine", exalted_equivalent=exalted)
    amount = max(1.0, float(_round_half_up(exalted, 0)))
    return make_display(amount, "exalted", exalted_equivalent=exalted)

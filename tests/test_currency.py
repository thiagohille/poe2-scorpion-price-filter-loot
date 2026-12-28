from __future__ import annotations

from datetime import UTC, datetime

import pytest

from poe2loot.market.currency import make_display, suggest_display
from poe2loot.models.market import CurrencySnapshot, UnknownCurrencyError


def _snapshot() -> CurrencySnapshot:
    return CurrencySnapshot(
        league="Conquerors of Wraeclast",
        rates={"exalted": 1.0, "chaos": 14.7339, "divine": 369.7014},
        divine_rate=369.7014,
        fetched_at=datetime(2026, 12, 26, tzinfo=UTC),
    )


def test_conversions() -> None:
    snapshot = _snapshot()
    assert snapshot.to_exalted(1, "exalted") == 1.0
    assert snapshot.to_exalted(2, "divine") == pytest.approx(739.4028)
    assert snapshot.to_exalted(3, "chaos") == pytest.approx(44.2017)
    assert snapshot.to_divine(739.4028) == pytest.approx(2.0)
    with pytest.raises(UnknownCurrencyError):
        snapshot.to_exalted(1, "mirror")


def test_suggest_display_rounds_exalted_half_up() -> None:
    snapshot = _snapshot()
    display = suggest_display(4.6, snapshot)
    assert display.currency == "exalted"
    assert display.amount == 5.0
    assert display.text == "5 Exalted Orbs"
    assert display.exalted_equivalent == 4.6

    assert suggest_display(1.0, snapshot).text == "1 Exalted Orb"
    assert suggest_display(0.2, snapshot).amount == 1.0
    assert suggest_display(368.0, snapshot).currency == "exalted"
    assert suggest_display(368.6, snapshot).currency == "exalted"
    assert suggest_display(368.6, snapshot).amount == 369.0


def test_suggest_display_switches_to_divine_at_threshold() -> None:
    snapshot = _snapshot()
    display = suggest_display(369.7014, snapshot)
    assert display.currency == "divine"
    assert display.amount == 1.0
    assert display.text == "1 Divine Orb"
    assert display.exalted_equivalent == 369.7014

    double = suggest_display(739.4028, snapshot)
    assert double.currency == "divine"
    assert double.amount == 2.0
    assert double.text == "2 Divine Orbs"

    rounded = suggest_display(800.0, snapshot)
    assert rounded.currency == "divine"
    assert rounded.amount == 2.2
    assert rounded.text == "2.2 Divine Orbs"


def test_suggest_display_zero_and_custom_threshold() -> None:
    snapshot = _snapshot()
    zero = suggest_display(0.0, snapshot)
    assert zero.amount == 0.0 and zero.currency == "exalted"
    # Limiar 2 Div: 500 Ex ainda é exibido em Exalted.
    other = suggest_display(500.0, snapshot, divine_display_threshold=2.0)
    assert other.currency == "exalted"
    assert suggest_display(750.0, snapshot, divine_display_threshold=2.0).currency == "divine"


def test_currency_triplet_exalted_chaos_divine() -> None:
    from poe2loot.market.currency import currency_triplet

    triplet = currency_triplet(145.0, _snapshot())
    assert triplet["exalted"] == 145.0
    assert triplet["chaos"] == pytest.approx(145.0 / 14.7339)
    assert triplet["divine"] == pytest.approx(145.0 / 369.7014)
    # Listagens em Chaos são convertidas para Exalted (e depois exibidas nas três moedas).
    assert _snapshot().to_exalted(10, "chaos") == pytest.approx(147.339)


def test_make_display_fraction() -> None:
    display = make_display(0.5, "divine", 184.85)
    assert display.text == "0.5 Divine Orbs"
    assert display.exalted_equivalent == 184.85

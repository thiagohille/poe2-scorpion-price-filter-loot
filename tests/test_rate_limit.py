from __future__ import annotations

from typing import Any

import pytest

from poe2loot.market.rate_limit import (
    RateLimiter,
    RateRule,
    parse_rate_headers,
    parse_retry_after,
    parse_rule_list,
)

SEARCH_HEADER = "5:10:60,15:60:300,30:300:1800,600:21600:3600"


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


class MemoryStore:
    def __init__(self) -> None:
        self.data: dict[str, Any] = {}

    def load(self) -> dict[str, Any]:
        return self.data

    def save(self, state: dict[str, Any]) -> None:
        self.data = state


def _limiter(clock: FakeClock, store: MemoryStore | None = None, margin: float = 80.0) -> RateLimiter:
    return RateLimiter(
        safety_margin_pct=margin,
        clock=clock,
        sleep=clock.sleep,
        jitter=lambda: 0.0,
        store=store,
    )


def test_parse_rule_list_and_headers() -> None:
    rules = parse_rule_list(SEARCH_HEADER)
    assert len(rules) == 4
    assert rules[0] == RateRule(5, 10, 60)
    assert rules[-1] == RateRule(600, 21600, 3600)
    assert parse_rule_list("lixo,5:10:60,,0:10:5,3:0:1") == [RateRule(5, 10, 60)]
    with pytest.raises(ValueError):
        RateRule.parse("5:10")

    info = parse_rate_headers(
        {
            "X-Rate-Limit-Policy": "trade-search-request-limit",
            "X-Rate-Limit-Ip": SEARCH_HEADER,
            "X-Rate-Limit-Account": "10:60:300",
        }
    )
    assert info.policy == "trade-search-request-limit"
    assert len(info.ip_rules) == 4 and len(info.account_rules) == 1
    assert RateRule(10, 60, 300) in info.rules
    assert parse_retry_after({"Retry-After": "12.5"}) == 12.5
    assert parse_retry_after({"Retry-After": "abc"}) is None
    assert parse_retry_after({}) is None


async def test_safety_margin_waits_for_window_slot() -> None:
    clock = FakeClock()
    limiter = _limiter(clock)  # 80% de 5 = 4 requisições por janela de 10s
    limiter.update_from_headers("search", {"X-Rate-Limit-Ip": "5:10:60"})
    for _ in range(4):
        await limiter.acquire("search")
    assert clock.slept == []
    assert clock.now == 1000.0
    assert len(limiter.snapshot("search")["timestamps"]["5:10:60"]) == 4

    await limiter.acquire("search")  # 5ª bloqueia até a 1ª expirar (10s)
    assert clock.slept == [10.0]
    assert clock.now == 1010.0
    # As 4 requisições antigas expiraram; resta apenas a nova.
    assert limiter.snapshot("search")["timestamps"]["5:10:60"] == [1010.0]


async def test_unknown_bucket_is_allowed_without_rules() -> None:
    clock = FakeClock()
    limiter = _limiter(clock)
    await limiter.acquire("data")
    assert clock.slept == []


async def test_rate_limited_sets_penalty_and_backoff() -> None:
    clock = FakeClock()
    limiter = _limiter(clock)
    limiter.update_from_headers("search", {"X-Rate-Limit-Ip": "5:10:60"})

    delay = await limiter.handle_rate_limited("search", retry_after=30.0)
    assert delay == 30.0
    assert limiter.snapshot("search")["penalty_until"] == 1030.0
    await limiter.acquire("search")
    assert clock.now == 1030.0

    # Sem Retry-After: backoff exponencial a partir da penalidade da regra (60s).
    limiter2 = _limiter(FakeClock())
    limiter2.update_from_headers("search", {"X-Rate-Limit-Ip": "5:10:60"})
    assert await limiter2.handle_rate_limited("search") == 60.0
    assert await limiter2.handle_rate_limited("search") == 120.0
    assert await limiter2.handle_rate_limited("search") == 240.0
    assert await limiter2.handle_rate_limited("search") == 480.0
    assert await limiter2.handle_rate_limited("search") == 960.0
    assert await limiter2.handle_rate_limited("search") == 1800.0  # teto
    limiter2.note_success("search")
    assert limiter2.snapshot("search")["consecutive_429"] == 0


async def test_state_is_persisted_across_instances() -> None:
    clock = FakeClock()
    store = MemoryStore()
    first = _limiter(clock, store)
    first.update_from_headers("search", {"X-Rate-Limit-Ip": "5:10:60"})
    for _ in range(4):
        await first.acquire("search")
    await first.handle_rate_limited("search", retry_after=25.0)

    second = _limiter(clock, store)
    snapshot = second.snapshot("search")
    assert snapshot["rules"] == ["5:10:60"]
    assert len(snapshot["timestamps"]["5:10:60"]) == 4
    assert snapshot["penalty_until"] == clock.now + 25.0

    await second.acquire("search")
    # Espera a penalidade (25s) e depois a janela da 1ª requisição (a 1ª expirou durante a espera).
    assert clock.slept == [25.0]


async def test_acquire_respects_penalty_without_rules() -> None:
    clock = FakeClock()
    limiter = _limiter(clock)
    await limiter.handle_rate_limited("fetch", retry_after=5.0)
    await limiter.acquire("fetch")
    assert clock.slept == [5.0]
    assert clock.now == 1005.0

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from poe2loot.market.http import (
    InMemoryCache,
    MarketApiError,
    MarketError,
    MarketUnavailableError,
    RateLimitedHttp,
)
from poe2loot.market.rate_limit import RateLimiter
from poe2loot.market.scout import ScoutClient
from poe2loot.market.trade2 import Trade2Client, normalize_listing


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def _http(handler: Any, clock: FakeClock, *, max_retries: int = 3) -> RateLimitedHttp:
    limiter = RateLimiter(clock=clock, sleep=clock.sleep, jitter=lambda: 0.0)
    return RateLimitedHttp(
        limiter,
        user_agent="pytest-test/0.1",
        transport=httpx.MockTransport(handler),
        max_retries=max_retries,
        sleep=clock.sleep,
        jitter=lambda: 0.0,
    )


def test_normalize_listing_from_real_fixture(market_dir: Path) -> None:
    payload = json.loads((market_dir / "trade2_fetch_sample.json").read_text(encoding="utf-8"))
    listings = [normalize_listing(entry) for entry in payload["result"]]
    assert all(listing is not None for listing in listings)
    first = listings[0]
    assert first is not None
    assert first.price_amount == 1.0
    assert first.currency == "exalted"
    assert first.seller == "rexnaoexe#7399"
    assert first.item_name == "Fixation of Yix"
    assert first.type_line == "Stellar Amulet"
    assert first.base_type == "Stellar Amulet"
    assert first.rarity == "Unique"
    assert first.ilvl == 76
    assert first.indexed_at is not None and first.indexed_at.tzinfo is not None
    assert first.indexed_at.year == 2026
    assert first.explicit_mods and first.explicit_mods[0] == "+100 to maximum Life"
    assert all("[" not in mod or "]" in mod for mod in first.explicit_mods)


def test_normalize_listing_ignores_invalid_entries() -> None:
    assert normalize_listing({}) is None
    assert normalize_listing({"item": {}, "listing": {}}) is None
    assert normalize_listing({"item": {}, "listing": {"price": {"amount": 1}}}) is None
    assert normalize_listing({"item": {}, "listing": {"price": {"amount": 0, "currency": "exalted"}}}) is None
    assert normalize_listing({"item": {}, "listing": {"price": {"amount": "abc", "currency": "exalted"}}}) is None
    ok = normalize_listing({"item": {}, "listing": {"price": {"amount": "2.5", "currency": "Divine"}}})
    assert ok is not None and ok.price_amount == 2.5 and ok.currency == "divine" and ok.seller is None


async def test_trade2_search_and_fetch_with_cache(market_dir: Path) -> None:
    fetch_payload = json.loads((market_dir / "trade2_fetch_sample.json").read_text(encoding="utf-8"))
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "POST" and "/api/trade2/search/" in request.url.path:
            body = json.loads(request.content)
            assert body["query"]["name"] == "Fixation of Yix"
            return httpx.Response(
                200,
                json={"id": "abc123", "result": ["id-1", "id-2", "id-3"], "total": 3, "complexity": 4},
                headers={"X-Rate-Limit-Policy": "trade-search-request-limit", "X-Rate-Limit-Ip": "5:10:60,15:60:300"},
            )
        if request.method == "GET" and "/api/trade2/fetch/" in request.url.path:
            assert request.url.params.get("query") == "abc123"
            assert "id-1,id-2" in request.url.path
            return httpx.Response(
                200,
                json={"result": fetch_payload["result"][:2]},
                headers={"X-Rate-Limit-Policy": "trade-fetch-request-limit", "X-Rate-Limit-Ip": "12:4:10,16:12:300"},
            )
        return httpx.Response(404, json={"error": "not found"})

    clock = FakeClock()
    http = _http(handler, clock)
    cache = InMemoryCache(clock=clock)
    client = Trade2Client(http, "https://www.pathofexile.com/api/trade2", cache)
    query = {"query": {"status": {"option": "online"}, "name": "Fixation of Yix"}, "sort": {"price": "asc"}}

    first = await client.search("Conquerors of Wraeclast", query)
    second = await client.search("Conquerors of Wraeclast", query)
    assert first == second
    assert first.search_id == "abc123" and first.ids == ["id-1", "id-2", "id-3"] and first.total == 3

    listings = await client.fetch(["id-1", "id-2"], "abc123")
    listings_again = await client.fetch(["id-1", "id-2"], "abc123")
    assert len(listings) == 2 and len(listings_again) == 2
    assert [method for method, _ in calls] == ["POST", "GET"]  # cache evitou as repetições
    assert client.trade_url("Conquerors of Wraeclast", "abc123") == (
        "https://www.pathofexile.com/trade2/search/poe2/Conquerors%20of%20Wraeclast/abc123"
    )
    await http.aclose()


async def test_rate_limited_http_retries_429_then_succeeds() -> None:
    statuses = [429, 200]

    def handler(request: httpx.Request) -> httpx.Response:
        status = statuses.pop(0)
        if status == 429:
            return httpx.Response(
                429,
                json={"error": "rate limited"},
                headers={
                    "Retry-After": "0.5",
                    "X-Rate-Limit-Policy": "trade-search-request-limit",
                    "X-Rate-Limit-Ip": "5:10:60",
                },
            )
        return httpx.Response(200, json={"ok": True})

    clock = FakeClock()
    http = _http(handler, clock, max_retries=2)
    response = await http.request("GET", "https://example.test/x", bucket="search")
    assert response.status_code == 200
    assert len(statuses) == 0
    assert clock.slept == [0.5]
    assert clock.now == 1000.5
    await http.aclose()


async def test_rate_limited_http_5xx_retries_then_raises() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503, json={"error": "unavailable"})

    clock = FakeClock()
    http = _http(handler, clock, max_retries=2)
    with pytest.raises(MarketUnavailableError):
        await http.request("GET", "https://example.test/x", bucket="data")
    assert attempts == 3
    assert len(clock.slept) == 2  # backoff entre as 3 tentativas
    await http.aclose()


async def test_rate_limited_http_4xx_raises_api_error_without_retry() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(400, json={"error": "invalid query"})

    clock = FakeClock()
    http = _http(handler, clock, max_retries=3)
    with pytest.raises(MarketApiError) as exc_info:
        await http.request("POST", "https://example.test/search", bucket="search", json={})
    assert exc_info.value.status_code == 400
    assert attempts == 1
    await http.aclose()


async def test_scout_currency_snapshot_is_cached_and_includes_catalog(market_dir: Path) -> None:
    currencies = json.loads((market_dir / "scout_reference_currencies.json").read_text(encoding="utf-8"))
    catalog = json.loads((market_dir / "scout_currency_catalog_sample.json").read_text(encoding="utf-8"))
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = str(request.url)
        calls.append(path)
        if "ReferenceCurrencies" in path:
            return httpx.Response(200, json=currencies)
        if "Currencies/ByCategory" in path:
            assert "category=currency" in path
            return httpx.Response(200, json=catalog)
        return httpx.Response(404, json={"error": "not found"})

    clock = FakeClock()
    http = _http(handler, clock)
    scout = ScoutClient(http, "https://api.poe2scout.com", InMemoryCache(clock=clock))
    snapshot = await scout.get_currency_snapshot("Conquerors of Wraeclast")
    again = await scout.get_currency_snapshot("Conquerors of Wraeclast")
    assert len(calls) == 2  # 1 referências + 1 catálogo; a 2ª chamada veio do cache
    assert all(call.count("Conquerors") == 1 for call in calls)
    assert snapshot.base == "exalted"
    assert snapshot.rates["exalted"] == 1.0
    assert snapshot.rates["divine"] == pytest.approx(369.7013690394179)
    assert snapshot.rates["chaos"] == pytest.approx(14.733937829751273)
    assert snapshot.divine_rate == pytest.approx(369.7013690394179)
    assert snapshot.fetched_at.tzinfo is not None
    assert again.divine_rate == snapshot.divine_rate
    # Catálogo de moedas: aug, transmute, regal, mirror... e referências têm prioridade em divine/chaos.
    assert snapshot.rates["aug"] == pytest.approx(0.2729455)
    assert snapshot.rates["transmute"] == pytest.approx(0.25782686)
    assert snapshot.rates["regal"] == pytest.approx(1.1291624)
    assert snapshot.rates["mirror"] == pytest.approx(745588.44)
    assert snapshot.to_exalted(10, "aug") == pytest.approx(2.729455)
    await http.aclose()


async def test_scout_snapshot_survives_catalog_failure(market_dir: Path) -> None:
    currencies = json.loads((market_dir / "scout_reference_currencies.json").read_text(encoding="utf-8"))

    def handler(request: httpx.Request) -> httpx.Response:
        if "ReferenceCurrencies" in str(request.url):
            return httpx.Response(200, json=currencies)
        return httpx.Response(400, json={"error": "bad category"})

    clock = FakeClock()
    http = _http(handler, clock)
    scout = ScoutClient(http, "https://api.poe2scout.com", InMemoryCache(clock=clock))
    snapshot = await scout.get_currency_snapshot("Conquerors of Wraeclast")
    assert snapshot.divine_rate == pytest.approx(369.7013690394179)
    assert "aug" not in snapshot.rates
    await http.aclose()


async def test_scout_without_divine_raises_market_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"ApiId": "exalted", "RelativePrice": 1}])

    clock = FakeClock()
    http = _http(handler, clock)
    scout = ScoutClient(http, "https://api.poe2scout.com", InMemoryCache(clock=clock))
    with pytest.raises(MarketError):
        await scout.get_currency_snapshot("Liga X")
    await http.aclose()

"""Cliente do PoE2Scout: ligas, moedas de referência e snapshot de câmbio."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any
from urllib.parse import quote

from poe2loot.market.http import Cache, MarketError, RateLimitedHttp
from poe2loot.models.market import CurrencySnapshot
from poe2loot.timeutil import utcnow


class ScoutClient:
    def __init__(
        self,
        http: RateLimitedHttp,
        base_url: str = "https://api.poe2scout.com",
        cache: Cache | None = None,
        *,
        realm: str = "poe2",
        currency_ttl_seconds: int = 1200,
        leagues_ttl_seconds: int = 900,
        now_fn: Callable[[], datetime] = utcnow,
    ) -> None:
        self._http = http
        self._base_url = base_url.rstrip("/")
        self._cache = cache
        self._realm = realm
        self._currency_ttl = currency_ttl_seconds
        self._leagues_ttl = leagues_ttl_seconds
        self._now = now_fn

    async def _get_json(self, path: str, *, ttl_seconds: int, use_cache: bool = True) -> Any:
        key = f"scout:{path}"
        if use_cache and self._cache is not None:
            cached = self._cache.get(key)
            if cached is not None and "data" in cached:
                return cached["data"]
        response = await self._http.request("GET", f"{self._base_url}{path}", bucket="scout")
        payload = response.json()
        if use_cache and self._cache is not None:
            self._cache.set(key, "scout", {"data": payload}, ttl_seconds)
        return payload

    async def get_leagues(self, realm: str | None = None, *, use_cache: bool = True) -> list[dict[str, Any]]:
        target = realm or self._realm
        payload = await self._get_json(
            f"/{quote(target, safe='')}/Leagues", ttl_seconds=self._leagues_ttl, use_cache=use_cache
        )
        return [entry for entry in payload if isinstance(entry, dict)] if isinstance(payload, list) else []

    async def get_reference_currencies(
        self, league: str, realm: str | None = None, *, use_cache: bool = True
    ) -> list[dict[str, Any]]:
        target = realm or self._realm
        path = f"/{quote(target, safe='')}/Leagues/{quote(league, safe='')}/ReferenceCurrencies"
        payload = await self._get_json(path, ttl_seconds=self._currency_ttl, use_cache=use_cache)
        return [entry for entry in payload if isinstance(entry, dict)] if isinstance(payload, list) else []

    async def get_currency_rates(
        self, league: str, realm: str | None = None, *, use_cache: bool = True
    ) -> dict[str, float]:
        """Obtém o preço atual (em Exalted) de todas as moedas do catálogo do PoE2Scout."""
        target = realm or self._realm
        rates: dict[str, float] = {}
        page = 1
        while True:
            path = (
                f"/{quote(target, safe='')}/Leagues/{quote(league, safe='')}/Currencies/ByCategory"
                f"?category=currency&perPage=100&page={page}"
            )
            payload = await self._get_json(path, ttl_seconds=self._currency_ttl, use_cache=use_cache)
            if not isinstance(payload, dict):
                break
            for entry in payload.get("Items", []) or []:
                if not isinstance(entry, dict):
                    continue
                api_id = entry.get("ApiId")
                logs = entry.get("PriceLogs") or []
                if not api_id or not logs:
                    continue
                valid_logs = [log for log in logs if isinstance(log, dict) and log.get("Price") is not None]
                if not valid_logs:
                    continue
                latest = max(valid_logs, key=lambda log: str(log.get("Time", "")))
                try:
                    rates[str(api_id).lower()] = float(latest["Price"])
                except (TypeError, ValueError):
                    continue
            pages = int(payload.get("Pages") or 1)
            if page >= pages or page >= 10:
                break
            page += 1
        return rates

    async def get_items(self, league: str, realm: str | None = None, *, use_cache: bool = True) -> list[dict[str, Any]]:
        """Catálogo de itens do PoE2Scout (Text, Name, Type, IconUrl...) — usado para ícones limpos no app."""
        target = realm or self._realm
        path = f"/{quote(target, safe='')}/Leagues/{quote(league, safe='')}/Items"
        payload = await self._get_json(path, ttl_seconds=21600, use_cache=use_cache)
        return [entry for entry in payload if isinstance(entry, dict)] if isinstance(payload, list) else []

    async def get_currency_snapshot(self, league: str, *, use_cache: bool = True) -> CurrencySnapshot:
        """Obtém taxas relativas ao Exalted Orb e congela um snapshot para a sessão."""
        key = f"scout:currency_snapshot:{self._realm}:{league}"
        if use_cache and self._cache is not None:
            cached = self._cache.get(key)
            if cached is not None:
                try:
                    return CurrencySnapshot.model_validate(cached)
                except Exception:  # noqa: BLE001 - cache corrompido é ignorado
                    pass

        currencies = await self.get_reference_currencies(league, use_cache=use_cache)
        rates: dict[str, float] = {}
        # Catálogo completo de moedas (aug, transmute, regal, alch...) em Exalted; se falhar, segue só com referências.
        try:
            rates.update(await self.get_currency_rates(league, use_cache=use_cache))
        except MarketError:
            pass
        for entry in currencies:
            api_id = entry.get("ApiId")
            price = entry.get("RelativePrice")
            if api_id is None or price is None:
                continue
            try:
                rates[str(api_id).lower()] = float(price)
            except (TypeError, ValueError):
                continue
        rates.setdefault("exalted", 1.0)
        divine = rates.get("divine")
        if divine is None or divine <= 0:
            raise MarketError("PoE2Scout não retornou a taxa do Divine Orb (ReferenceCurrencies)")

        snapshot = CurrencySnapshot(
            league=league,
            base="exalted",
            rates=rates,
            divine_rate=divine,
            fetched_at=self._now(),
            source="poe2scout",
        )
        if use_cache and self._cache is not None:
            self._cache.set(key, "scout", snapshot.model_dump(mode="json"), self._currency_ttl)
        return snapshot

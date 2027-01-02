"""Cliente da API oficial de Trade do PoE 2 (trade2): data, search e fetch."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import quote

from poe2loot.market.http import Cache, MarketApiError, RateLimitedHttp
from poe2loot.models.market import Listing, SearchResult
from poe2loot.timeutil import parse_iso_datetime

DEFAULT_SITE_BASE_URL = "https://www.pathofexile.com/trade2"


def normalize_listing(entry: Mapping[str, Any]) -> Listing | None:
    """Converte um item do array `result` do fetch em Listing; ignora entradas sem preço."""
    item = entry.get("item")
    listing = entry.get("listing")
    if not isinstance(item, Mapping) or not isinstance(listing, Mapping):
        return None
    price = listing.get("price")
    if not isinstance(price, Mapping):
        return None
    currency = price.get("currency")
    if currency is None or price.get("amount") is None:
        return None
    try:
        amount = float(price["amount"])
    except (TypeError, ValueError):
        return None
    if amount <= 0:
        return None
    account = listing.get("account")
    seller = str(account.get("name")) if isinstance(account, Mapping) and account.get("name") else None
    ilvl_raw = item.get("ilvl")
    explicit_mods: list[str] = []
    raw_mods = item.get("explicitMods")
    if isinstance(raw_mods, list):
        for mod in raw_mods:
            if isinstance(mod, Mapping) and isinstance(mod.get("description"), str):
                explicit_mods.append(mod["description"])
    return Listing(
        listing_id=str(entry["id"]) if entry.get("id") else None,
        item_name=str(item.get("name") or ""),
        type_line=str(item.get("typeLine") or ""),
        base_type=str(item.get("baseType") or ""),
        rarity=str(item.get("rarity") or ""),
        ilvl=int(ilvl_raw) if isinstance(ilvl_raw, int | float) else None,
        price_amount=amount,
        currency=str(currency).lower(),
        indexed_at=parse_iso_datetime(listing.get("indexed") if isinstance(listing.get("indexed"), str) else None),
        seller=seller,
        trade_type=str(price.get("type")) if price.get("type") else None,
        explicit_mods=explicit_mods,
    )


class Trade2Client:
    """Acesso de alto nível ao Trade2 com cache por TTL e orçamento controlado pelo chamador."""

    def __init__(
        self,
        http: RateLimitedHttp,
        base_url: str = "https://www.pathofexile.com/api/trade2",
        cache: Cache | None = None,
        *,
        data_ttl_seconds: int = 14400,
        search_ttl_seconds: int = 3600,
        fetch_ttl_seconds: int = 1800,
        site_base_url: str = DEFAULT_SITE_BASE_URL,
    ) -> None:
        self._http = http
        self._base_url = base_url.rstrip("/")
        self._cache = cache
        self._data_ttl = data_ttl_seconds
        self._search_ttl = search_ttl_seconds
        self._fetch_ttl = fetch_ttl_seconds
        self._site_base_url = site_base_url.rstrip("/")

    async def _get_json(self, path: str, *, bucket: str, ttl_seconds: int, source: str) -> dict[str, Any]:
        key = f"{source}:{path}"
        if self._cache is not None:
            cached = self._cache.get(key)
            if cached is not None:
                return cached
        response = await self._http.request("GET", f"{self._base_url}{path}", bucket=bucket)
        payload = response.json()
        if not isinstance(payload, dict):
            raise MarketApiError(response.status_code, "resposta JSON não é um objeto", str(response.request.url))
        if self._cache is not None:
            self._cache.set(key, source, payload, ttl_seconds)
        return payload

    async def get_leagues(self) -> list[dict[str, Any]]:
        payload = await self._get_json("/data/leagues", bucket="data", ttl_seconds=self._data_ttl, source="trade2")
        return [entry for entry in payload.get("result", []) if isinstance(entry, dict)]

    async def get_static(self) -> dict[str, Any]:
        return await self._get_json("/data/static", bucket="data", ttl_seconds=self._data_ttl, source="trade2")

    async def get_items(self) -> dict[str, Any]:
        return await self._get_json("/data/items", bucket="data", ttl_seconds=self._data_ttl, source="trade2")

    async def get_stats(self) -> dict[str, Any]:
        return await self._get_json("/data/stats", bucket="data", ttl_seconds=self._data_ttl, source="trade2")

    async def get_filters(self) -> dict[str, Any]:
        return await self._get_json("/data/filters", bucket="data", ttl_seconds=self._data_ttl, source="trade2")

    async def search(self, league: str, query: Mapping[str, Any], *, use_cache: bool = True) -> SearchResult:
        body = json.dumps(query, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        key = "trade2:search:" + league + ":" + hashlib.sha256(body.encode("utf-8")).hexdigest()
        if use_cache and self._cache is not None:
            cached = self._cache.get(key)
            if cached is not None:
                return SearchResult.model_validate(cached)
        url = f"{self._base_url}/search/{quote(league, safe='')}"
        response = await self._http.request("POST", url, bucket="search", json=query)
        payload = response.json()
        search_id = str(payload.get("id") or "")
        if not search_id:
            raise MarketApiError(response.status_code, "resposta de busca sem id", url)
        result = SearchResult(
            search_id=search_id,
            ids=[str(x) for x in payload.get("result", []) or []],
            total=int(payload.get("total") or 0),
            complexity=payload.get("complexity"),
        )
        if use_cache and self._cache is not None:
            self._cache.set(key, "trade2", result.model_dump(mode="json"), self._search_ttl)
        return result

    async def fetch(self, ids: Sequence[str], search_id: str, *, use_cache: bool = True) -> list[Listing]:
        if not ids:
            return []
        id_text = ",".join(ids)
        # v2: inclui `explicit_mods` no payload normalizado (invalida caches antigos sem mods).
        key = "trade2:fetch:v2:" + search_id + ":" + hashlib.sha256(id_text.encode("utf-8")).hexdigest()
        if use_cache and self._cache is not None:
            cached = self._cache.get(key)
            if cached is not None and isinstance(cached.get("listings"), list):
                return [Listing.model_validate(entry) for entry in cached["listings"]]
        url = f"{self._base_url}/fetch/{id_text}"
        response = await self._http.request("GET", url, bucket="fetch", params={"query": search_id})
        payload = response.json()
        entries = payload.get("result", []) or []
        listings = [
            listing
            for listing in (normalize_listing(entry) for entry in entries if isinstance(entry, Mapping))
            if listing is not None
        ]
        if use_cache and self._cache is not None:
            self._cache.set(
                key, "trade2", {"listings": [item.model_dump(mode="json") for item in listings]}, self._fetch_ttl
            )
        return listings

    def trade_url(self, league: str, search_id: str) -> str:
        return f"{self._site_base_url}/search/poe2/{quote(league, safe='')}/{search_id}"

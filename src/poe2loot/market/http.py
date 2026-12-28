"""Camada HTTP de mercado: erros tipados, cache em memória e cliente com rate-limit/retry."""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Protocol

import httpx

from poe2loot.market.rate_limit import RateLimiter, parse_retry_after
from poe2loot.timeutil import utcnow


class MarketError(RuntimeError):
    """Erro base de mercado."""


class MarketApiError(MarketError):
    """Resposta 4xx da API (ex.: query inválida). Não deve ser repetida às cegas."""

    def __init__(self, status_code: int, message: str, url: str = "") -> None:
        self.status_code = status_code
        self.detail = message
        self.url = url
        super().__init__(f"HTTP {status_code} em {url}: {message[:200]}")


class MarketUnavailableError(MarketError):
    """API indisponível/rate-limit persistente após esgotar tentativas."""


class Cache(Protocol):
    def get(self, key: str) -> dict[str, Any] | None: ...

    def set(self, key: str, source: str, payload: dict[str, Any], ttl_seconds: int) -> None: ...


class InMemoryCache:
    """Cache com TTL para testes e execuções curtas (o CLI usa SqliteMarketCache)."""

    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.time
        self._data: dict[str, tuple[float, dict[str, Any]]] = {}

    def get(self, key: str) -> dict[str, Any] | None:
        entry = self._data.get(key)
        if entry is None:
            return None
        expires_at, payload = entry
        if expires_at <= self._clock():
            self._data.pop(key, None)
            return None
        return payload

    def set(self, key: str, source: str, payload: dict[str, Any], ttl_seconds: int) -> None:
        self._data[key] = (self._clock() + ttl_seconds, payload)


RequestCallback = Callable[[dict[str, Any]], None]


class RateLimitedHttp:
    """Executa requisições respeitando o RateLimiter, com retry para 429/5xx/rede."""

    def __init__(
        self,
        limiter: RateLimiter,
        *,
        user_agent: str,
        timeout: float = 30.0,
        max_retries: int = 3,
        transport: httpx.AsyncBaseTransport | None = None,
        on_request: RequestCallback | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
        backoff_base_seconds: float = 0.5,
        backoff_max_seconds: float = 30.0,
        jitter: Callable[[], float] | None = None,
    ) -> None:
        self._limiter = limiter
        self._sleep = sleep or asyncio.sleep
        self._backoff_base = backoff_base_seconds
        self._backoff_max = backoff_max_seconds
        self._jitter = jitter or (lambda: random.uniform(0.05, 0.25))
        self._on_request = on_request
        self.max_retries = max_retries
        self._client = httpx.AsyncClient(
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            timeout=timeout,
            transport=transport,
        )

    async def request(
        self,
        method: str,
        url: str,
        *,
        bucket: str,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
    ) -> httpx.Response:
        last_error = "erro desconhecido"
        for attempt in range(self.max_retries + 1):
            await self._limiter.acquire(bucket)
            started = time.perf_counter()
            try:
                response = await self._client.request(method, url, params=params, json=json)
            except httpx.HTTPError as exc:
                self._emit(bucket, method, url, None, (time.perf_counter() - started) * 1000, {})
                last_error = f"rede: {exc}"
                if attempt >= self.max_retries:
                    raise MarketUnavailableError(f"falha de rede em {url}: {exc}") from exc
                await self._sleep(self._backoff(attempt))
                continue

            duration_ms = (time.perf_counter() - started) * 1000
            rate_headers = {
                key: value
                for key, value in response.headers.items()
                if key.lower().startswith("x-rate-limit") or key.lower() == "retry-after"
            }
            self._emit(bucket, method, url, response.status_code, duration_ms, rate_headers)
            self._limiter.update_from_headers(bucket, response.headers)

            if response.status_code == 429:
                await self._limiter.handle_rate_limited(
                    bucket,
                    retry_after=parse_retry_after(response.headers),
                    headers=response.headers,
                )
                last_error = "HTTP 429 (rate limit)"
                if attempt >= self.max_retries:
                    raise MarketUnavailableError(f"rate limit persistente em {url}")
                continue
            if response.status_code >= 500:
                last_error = f"HTTP {response.status_code}"
                if attempt >= self.max_retries:
                    raise MarketUnavailableError(f"{last_error} em {url}")
                await self._sleep(self._backoff(attempt))
                continue
            if response.status_code >= 400:
                raise MarketApiError(response.status_code, response.text[:500], str(response.request.url))

            self._limiter.note_success(bucket)
            return response

        raise MarketUnavailableError(f"tentativas esgotadas em {url}: {last_error}")

    def _backoff(self, attempt: int) -> float:
        return min(self._backoff_base * (2**attempt), self._backoff_max) + self._jitter()

    def _emit(
        self,
        bucket: str,
        method: str,
        url: str,
        status: int | None,
        duration_ms: float,
        rate_headers: dict[str, str],
    ) -> None:
        if self._on_request is None:
            return
        try:
            self._on_request(
                {
                    "ts": utcnow(),
                    "bucket": bucket,
                    "method": method,
                    "url": url,
                    "status": status,
                    "duration_ms": duration_ms,
                    "rate_headers": rate_headers,
                }
            )
        except Exception:  # noqa: BLE001 - logging nunca deve derrubar a requisição
            pass

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> RateLimitedHttp:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

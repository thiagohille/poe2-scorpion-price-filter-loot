"""Rate limiter persistente baseado nos headers X-Rate-Limit-* do Trade2."""

from __future__ import annotations

import asyncio
import random
import time
from collections import deque
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol


class RateLimitStore(Protocol):
    def load(self) -> dict[str, Any]: ...

    def save(self, state: dict[str, Any]) -> None: ...


@dataclass(frozen=True)
class RateRule:
    """Regra no formato max_requests:window_seconds:penalty_seconds."""

    max_requests: int
    window_seconds: int
    penalty_seconds: int

    @property
    def key(self) -> str:
        return f"{self.max_requests}:{self.window_seconds}:{self.penalty_seconds}"

    @classmethod
    def parse(cls, raw: str) -> RateRule:
        parts = raw.strip().split(":")
        if len(parts) != 3:
            raise ValueError(f"regra de rate-limit inválida: {raw!r}")
        max_requests, window_seconds, penalty_seconds = (int(part) for part in parts)
        if max_requests <= 0 or window_seconds <= 0 or penalty_seconds < 0:
            raise ValueError(f"regra de rate-limit inválida: {raw!r}")
        return cls(max_requests, window_seconds, penalty_seconds)


@dataclass(frozen=True)
class RateLimitInfo:
    policy: str | None
    ip_rules: list[RateRule]
    account_rules: list[RateRule]

    @property
    def rules(self) -> list[RateRule]:
        """União das regras de IP e conta (deduplicada, ordem preservada)."""
        seen: set[str] = set()
        merged: list[RateRule] = []
        for rule in (*self.ip_rules, *self.account_rules):
            if rule.key not in seen:
                seen.add(rule.key)
                merged.append(rule)
        return merged


def parse_rule_list(raw: str) -> list[RateRule]:
    rules: list[RateRule] = []
    for part in raw.split(","):
        token = part.strip()
        if not token:
            continue
        try:
            rules.append(RateRule.parse(token))
        except ValueError:
            continue
    return rules


def _header(headers: Mapping[str, str], name: str) -> str | None:
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return str(value)
    return None


def parse_rate_headers(headers: Mapping[str, str]) -> RateLimitInfo:
    return RateLimitInfo(
        policy=_header(headers, "x-rate-limit-policy"),
        ip_rules=parse_rule_list(_header(headers, "x-rate-limit-ip") or ""),
        account_rules=parse_rule_list(_header(headers, "x-rate-limit-account") or ""),
    )


def parse_retry_after(headers: Mapping[str, str]) -> float | None:
    raw = _header(headers, "retry-after")
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


@dataclass
class BucketState:
    rules: list[RateRule] = field(default_factory=list)
    timestamps: dict[str, deque[float]] = field(default_factory=dict)
    penalty_until: float = 0.0
    consecutive_429: int = 0


class RateLimiter:
    """Sliding-window por bucket ('search', 'fetch', 'data', 'scout'), persistido opcionalmente.

    Cada regra limita a quantidade de requisições na janela; a margem de segurança
    (default 80%) reduz o teto efetivo. Ao estourar, `handle_rate_limited` aplica
    penalidade/backoff e persiste o estado para sobreviver a reinícios.
    """

    def __init__(
        self,
        *,
        safety_margin_pct: float = 80.0,
        clock: Callable[[], float] | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
        store: RateLimitStore | None = None,
        jitter: Callable[[], float] | None = None,
        base_backoff_seconds: float = 45.0,
        max_backoff_seconds: float = 1800.0,
    ) -> None:
        self.safety_margin_pct = safety_margin_pct
        self._clock = clock or time.time
        self._sleep = sleep or asyncio.sleep
        self._store = store
        self._jitter = jitter or (lambda: random.uniform(0.05, 0.25))
        self._base_backoff = base_backoff_seconds
        self._max_backoff = max_backoff_seconds
        self._buckets: dict[str, BucketState] = {}
        if store is not None:
            self._restore(store.load())

    # ------------------------------------------------------------------ estado
    def _state(self, bucket: str) -> BucketState:
        state = self._buckets.get(bucket)
        if state is None:
            state = BucketState()
            self._buckets[bucket] = state
        return state

    def _allowed(self, rule: RateRule) -> int:
        return max(1, int(rule.max_requests * self.safety_margin_pct / 100.0))

    def _prune(self, state: BucketState, now: float) -> None:
        for rule in state.rules:
            deque_ts = state.timestamps.setdefault(rule.key, deque())
            cutoff = now - rule.window_seconds
            while deque_ts and deque_ts[0] <= cutoff:
                deque_ts.popleft()

    def _wait_needed(self, state: BucketState, now: float) -> float:
        wait = 0.0
        if state.penalty_until > now:
            wait = state.penalty_until - now
        for rule in state.rules:
            deque_ts = state.timestamps.setdefault(rule.key, deque())
            cutoff = now - rule.window_seconds
            while deque_ts and deque_ts[0] <= cutoff:
                deque_ts.popleft()
            allowed = self._allowed(rule)
            if len(deque_ts) >= allowed:
                # A requisição mais antiga entre as `allowed` mais recentes precisa expirar.
                oldest_blocking = list(deque_ts)[len(deque_ts) - allowed]
                need = oldest_blocking + rule.window_seconds - now
                wait = max(wait, need)
        return wait

    # ------------------------------------------------------------------ API
    async def acquire(self, bucket: str) -> None:
        """Aguarda até ser seguro enviar e registra a reserva do slot (antes do envio)."""
        while True:
            now = self._clock()
            state = self._state(bucket)
            wait = self._wait_needed(state, now)
            if wait <= 0:
                break
            await self._sleep(wait + self._jitter())
        now = self._clock()
        state = self._state(bucket)
        for rule in state.rules:
            state.timestamps.setdefault(rule.key, deque()).append(now)
        self._prune(state, now)
        self._persist()

    def update_from_headers(self, bucket: str, headers: Mapping[str, str]) -> RateLimitInfo:
        info = parse_rate_headers(headers)
        rules = info.rules
        if rules:
            self._state(bucket).rules = rules
            self._persist()
        return info

    def note_success(self, bucket: str) -> None:
        state = self._state(bucket)
        if state.consecutive_429:
            state.consecutive_429 = 0
            self._persist()

    async def handle_rate_limited(
        self,
        bucket: str,
        *,
        retry_after: float | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> float:
        """Aplica penalidade (Retry-After ou backoff exponencial) e retorna os segundos."""
        if headers is not None:
            self.update_from_headers(bucket, headers)
        state = self._state(bucket)
        state.consecutive_429 += 1
        now = self._clock()
        if retry_after is not None and retry_after > 0:
            delay = retry_after
        else:
            base = max((rule.penalty_seconds for rule in state.rules), default=0) or self._base_backoff
            delay = min(base * (2 ** (state.consecutive_429 - 1)), self._max_backoff)
        state.penalty_until = max(state.penalty_until, now + delay)
        self._persist()
        return delay

    def penalty_remaining(self, bucket: str) -> float:
        """Segundos restantes de penalidade (429/backoff) para o bucket, sem contar janelas deslizantes."""
        return max(0.0, self._state(bucket).penalty_until - self._clock())

    def snapshot(self, bucket: str) -> dict[str, Any]:
        state = self._state(bucket)
        return {
            "rules": [rule.key for rule in state.rules],
            "timestamps": {key: list(values) for key, values in state.timestamps.items()},
            "penalty_until": state.penalty_until,
            "consecutive_429": state.consecutive_429,
        }

    # ------------------------------------------------------------------ persistência
    def _persist(self) -> None:
        if self._store is None:
            return
        payload = {
            "buckets": {
                name: {
                    "rules": [[r.max_requests, r.window_seconds, r.penalty_seconds] for r in state.rules],
                    "timestamps": {key: list(values) for key, values in state.timestamps.items() if values},
                    "penalty_until": state.penalty_until,
                    "consecutive_429": state.consecutive_429,
                }
                for name, state in self._buckets.items()
            }
        }
        self._store.save(payload)

    def _restore(self, data: Mapping[str, Any]) -> None:
        buckets = data.get("buckets")
        if not isinstance(buckets, Mapping):
            return
        for name, raw in buckets.items():
            if not isinstance(raw, Mapping):
                continue
            state = BucketState()
            for rule_raw in raw.get("rules", []) or []:
                try:
                    max_r, win, pen = (int(x) for x in rule_raw)
                    if max_r > 0 and win > 0 and pen >= 0:
                        state.rules.append(RateRule(max_r, win, pen))
                except (TypeError, ValueError):
                    continue
            timestamps = raw.get("timestamps", {}) or {}
            if isinstance(timestamps, Mapping):
                for key, values in timestamps.items():
                    try:
                        state.timestamps[str(key)] = deque(float(v) for v in values)
                    except (TypeError, ValueError):
                        continue
            try:
                state.penalty_until = float(raw.get("penalty_until", 0.0) or 0.0)
                state.consecutive_429 = int(raw.get("consecutive_429", 0) or 0)
            except (TypeError, ValueError):
                pass
            self._buckets[str(name)] = state

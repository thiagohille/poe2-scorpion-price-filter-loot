"""Repositórios SQLite usados pelo núcleo (cache de mercado, rate-limit e log de requisições)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from typing import Any

from poe2loot.storage.db import Database
from poe2loot.timeutil import format_dt, parse_iso_datetime, utcnow


class SqliteMarketCache:
    """Cache persistente de respostas de mercado (tabela market_cache)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, key: str, now: datetime | None = None) -> dict[str, Any] | None:
        row = self._db.fetchone("SELECT payload_json, expires_at FROM market_cache WHERE cache_key = ?", (key,))
        if row is None:
            return None
        expires = parse_iso_datetime(row["expires_at"])
        if expires is None or expires <= (now or utcnow()):
            self._db.execute("DELETE FROM market_cache WHERE cache_key = ?", (key,))
            return None
        try:
            payload = json.loads(row["payload_json"])
        except json.JSONDecodeError:
            return None
        return payload if isinstance(payload, dict) else None

    def set(self, key: str, source: str, payload: dict[str, Any], ttl_seconds: int) -> None:
        now = utcnow()
        self._db.execute(
            """
            INSERT INTO market_cache(cache_key, source, payload_json, fetched_at, expires_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                source = excluded.source,
                payload_json = excluded.payload_json,
                fetched_at = excluded.fetched_at,
                expires_at = excluded.expires_at
            """,
            (
                key,
                source,
                json.dumps(payload, ensure_ascii=False),
                format_dt(now),
                format_dt(now + timedelta(seconds=ttl_seconds)),
            ),
        )

    def purge_expired(self, now: datetime | None = None) -> int:
        cursor = self._db.execute("DELETE FROM market_cache WHERE expires_at <= ?", (format_dt(now or utcnow()),))
        return int(cursor.rowcount)


class SqliteRateLimitStore:
    """Persistência do RateLimiter (tabela rate_limit_state, uma linha por bucket 'limiter')."""

    def __init__(self, db: Database, key: str = "limiter") -> None:
        self._db = db
        self._key = key

    def load(self) -> dict[str, Any]:
        row = self._db.fetchone("SELECT state_json FROM rate_limit_state WHERE bucket = ?", (self._key,))
        if row is None:
            return {}
        try:
            data = json.loads(row["state_json"])
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def save(self, state: dict[str, Any]) -> None:
        self._db.execute(
            """
            INSERT INTO rate_limit_state(bucket, state_json, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(bucket) DO UPDATE SET state_json = excluded.state_json, updated_at = excluded.updated_at
            """,
            (self._key, json.dumps(state, ensure_ascii=False), format_dt(utcnow())),
        )


class StashRepository:
    """Abas de stash e suas calibrações (tabela stashes)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def upsert(self, stash: Any, league: str, calibration: Any | None = None) -> int:
        row = self._db.fetchone("SELECT id FROM stashes WHERE name = ? AND folder IS ?", (stash.name, stash.folder))
        calibration_json = calibration.model_dump_json() if calibration is not None else None
        columns = int(stash.columns or 0)
        rows = int(stash.rows or 0)
        if row is None:
            cursor = self._db.execute(
                """
                INSERT INTO stashes(name, folder, tab_type, columns, rows, league, calibration_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (stash.name, stash.folder, stash.tab_type, columns, rows, league, calibration_json),
            )
            return int(cursor.lastrowid or 0)
        stash_id = int(row["id"])
        if calibration is not None:
            self._db.execute(
                "UPDATE stashes SET tab_type = ?, columns = ?, rows = ?, league = ?, calibration_json = ? WHERE id = ?",
                (stash.tab_type, columns, rows, league, calibration_json, stash_id),
            )
        else:
            self._db.execute(
                "UPDATE stashes SET tab_type = ?, columns = ?, rows = ?, league = ? WHERE id = ?",
                (stash.tab_type, columns, rows, league, stash_id),
            )
        return stash_id

    def get_calibration(self, name: str, folder: str | None = None) -> Any | None:
        from poe2loot.ingest.vision import GridCalibration

        row = self._db.fetchone("SELECT calibration_json FROM stashes WHERE name = ? AND folder IS ?", (name, folder))
        if row is None or not row["calibration_json"]:
            return None
        try:
            return GridCalibration.model_validate_json(row["calibration_json"])
        except Exception:  # noqa: BLE001 - calibração corrompida é ignorada
            return None


class ScanSessionRepository:
    """Sessões de escaneamento (tabela sessions)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def create(self, *, league: str, mode: str = "A", notes: str | None = None) -> int:
        cursor = self._db.execute(
            "INSERT INTO sessions(started_at, mode, league, status, notes) VALUES (?, ?, ?, 'running', ?)",
            (format_dt(utcnow()), mode, league, notes),
        )
        return int(cursor.lastrowid or 0)

    def mark_running(self, session_id: int) -> None:
        self._db.execute("UPDATE sessions SET status = 'running', finished_at = NULL WHERE id = ?", (session_id,))

    def finish(self, session_id: int, status: str, *, notes: str | None = None) -> None:
        self._db.execute(
            "UPDATE sessions SET finished_at = ?, status = ?, notes = COALESCE(?, notes) WHERE id = ?",
            (format_dt(utcnow()), status, notes, session_id),
        )

    def get(self, session_id: int) -> sqlite3.Row | None:
        return self._db.fetchone("SELECT * FROM sessions WHERE id = ?", (session_id,))

    def list_recent(self, limit: int = 10) -> list[sqlite3.Row]:
        return self._db.fetchall("SELECT * FROM sessions ORDER BY id DESC LIMIT ?", (limit,))


class CaptureRepository:
    """Capturas brutas por célula (tabela captures)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def add(
        self,
        *,
        session_id: int,
        stash_id: int,
        col: int,
        row: int,
        raw_text: str,
        source: str = "auto",
        status: str = "ok",
        error: str | None = None,
        captured_at: datetime | None = None,
        width: int = 1,
        height: int = 1,
        anchor_col: int | None = None,
        anchor_row: int | None = None,
    ) -> int:
        cursor = self._db.execute(
            """
            INSERT INTO captures(
                session_id, stash_id, col, row, width, height, anchor_col, anchor_row,
                raw_text, captured_at, source, status, error
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                stash_id,
                col,
                row,
                width,
                height,
                anchor_col if anchor_col is not None else col,
                anchor_row if anchor_row is not None else row,
                raw_text,
                format_dt(captured_at or utcnow()),
                source,
                status,
                error,
            ),
        )
        return int(cursor.lastrowid or 0)

    def update_capture_footprint(self, capture_id: int, *, row: int, col: int, width: int, height: int) -> int:
        """Atualiza a pegada (canto superior esquerdo + tamanho) de uma captura `ok` já existente."""
        cursor = self._db.execute(
            "UPDATE captures SET row = ?, col = ?, width = ?, height = ? WHERE id = ? AND status = 'ok'",
            (row, col, width, height, capture_id),
        )
        return int(cursor.rowcount)

    def list_for_session_stash(self, session_id: int, stash_id: int) -> list[sqlite3.Row]:
        return self._db.fetchall(
            "SELECT * FROM captures WHERE session_id = ? AND stash_id = ? ORDER BY id",
            (session_id, stash_id),
        )

    def list_for_session(self, session_id: int) -> list[sqlite3.Row]:
        return self._db.fetchall("SELECT * FROM captures WHERE session_id = ? ORDER BY id", (session_id,))


class SqliteRequestLog:
    """Registro de requisições HTTP para auditoria de orçamento/rate-limit."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def log(
        self,
        *,
        bucket: str,
        method: str,
        url: str,
        status: int | None,
        duration_ms: float | None,
        rate_headers: dict[str, str],
    ) -> None:
        self._db.execute(
            """
            INSERT INTO request_log(ts, bucket, method, url, status, duration_ms, rate_headers_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                format_dt(utcnow()),
                bucket,
                method,
                url,
                status,
                duration_ms,
                json.dumps(rate_headers, ensure_ascii=False),
            ),
        )

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from typer.testing import CliRunner

from poe2loot.cli import app
from poe2loot.storage import Database, SqliteMarketCache, SqliteRateLimitStore, SqliteRequestLog


def test_database_schema_is_created_in_memory() -> None:
    with Database(":memory:") as db:
        tables = {row["name"] for row in db.fetchall("SELECT name FROM sqlite_master WHERE type='table'")}
        expected = {
            "schema_version",
            "sessions",
            "stashes",
            "captures",
            "items",
            "valuations",
            "price_quotes",
            "price_queue",
            "market_cache",
            "currency_snapshots",
            "rate_limit_state",
            "request_log",
            "user_feedback",
            "events",
        }
        assert expected <= tables
        version = db.fetchone("SELECT MAX(version) AS v FROM schema_version")
        assert version is not None and version["v"] == 2


def test_sqlite_market_cache_respects_ttl() -> None:
    with Database(":memory:") as db:
        cache = SqliteMarketCache(db)
        assert cache.get("missing") is None
        cache.set("k1", "trade2", {"result": [1, 2, 3]}, 60)
        assert cache.get("k1") == {"result": [1, 2, 3]}
        assert cache.get("k1", now=datetime.now(UTC) + timedelta(seconds=61)) is None
        assert cache.get("k1") is None
        # Upsert de chave existente
        cache.set("k2", "scout", {"a": 1}, 60)
        cache.set("k2", "scout", {"a": 2}, 60)
        assert cache.get("k2") == {"a": 2}
        cache.set("ttl0", "x", {"v": 1}, -1)
        assert cache.get("ttl0") is None


def test_sqlite_rate_limit_store_roundtrip() -> None:
    with Database(":memory:") as db:
        store = SqliteRateLimitStore(db)
        assert store.load() == {}
        state = {
            "buckets": {
                "search": {
                    "rules": [[5, 10, 60]],
                    "timestamps": {"5:10:60": [100.0, 101.0]},
                    "penalty_until": 120.0,
                    "consecutive_429": 1,
                }
            }
        }
        store.save(state)
        assert store.load() == state
        store.save({"buckets": {}})
        assert store.load() == {"buckets": {}}


def test_sqlite_request_log() -> None:
    with Database(":memory:") as db:
        logger = SqliteRequestLog(db)
        logger.log(
            bucket="search",
            method="POST",
            url="https://example.test/search",
            status=200,
            duration_ms=12.5,
            rate_headers={"x-rate-limit-ip": "5:10:60"},
        )
        rows = db.fetchall("SELECT * FROM request_log")
        assert len(rows) == 1
        assert rows[0]["bucket"] == "search" and rows[0]["status"] == 200
        assert "5:10:60" in rows[0]["rate_headers_json"]


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


def _strip_ansi(text: str) -> str:
    import re

    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def test_cli_help_lists_phase2_commands(runner: CliRunner) -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    output = _strip_ansi(result.output)
    for command in ("doctor", "parse", "price", "rates"):
        assert command in output


def test_cli_doctor_offline(runner: CliRunner, project_config_path: str) -> None:
    result = runner.invoke(app, ["doctor", "--offline", "--config", project_config_path])
    output = _strip_ansi(result.output)
    assert result.exit_code == 0, output
    assert "Conquerors of Wraeclast" in output
    assert "12x12" in output
    assert "balanced" in output


def test_cli_parse_waystone_json(runner: CliRunner, clipboard_dir) -> None:
    result = runner.invoke(app, ["parse", str(clipboard_dir / "waystone_tier15.txt"), "--json"])
    assert result.exit_code == 0, _strip_ansi(result.output)
    output = _strip_ansi(result.output).strip()
    import json

    payload = json.loads(output[output.index("{") : output.rindex("}") + 1])
    assert payload["family"] == "waystone"
    assert payload["waystone_tier"] == 15
    assert payload["item_level"] == 82

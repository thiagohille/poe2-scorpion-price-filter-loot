# ruff: noqa: E501
"""ScorpioN Price Filter Loot — PoE 2 (100% manual e passivo).

Não envia nenhum input ao jogo: apenas observa o clipboard (uma leitura por Ctrl+Alt+C pressionado
manualmente pelo usuário) e a posição do cursor, precifica via API pública do Trade2/PoE2Scout e
exibe um painel local temático + ícone na bandeja do Windows.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import logging
import math
import os
import queue
import re
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from poe2loot import __version__
from poe2loot import updater as updater_mod
from poe2loot.config import AppConfig, load_config
from poe2loot.i18n import normalize_language, ui_text
from poe2loot.ingest.window import Win32WindowProbe
from poe2loot.ingest.winenv import get_clipboard_sequence, get_clipboard_text
from poe2loot.item_catalog import (
    ICON_SOURCE_VERSION,
    catalog_icon_url,
    catalog_icon_urls,
    catalog_lookup,
    icon_token,
    infer_base_type,
)
from poe2loot.item_sizes import expected_sizes_for_item
from poe2loot.market.currency import currency_triplet
from poe2loot.market.http import RateLimitedHttp
from poe2loot.market.rate_limit import RateLimiter
from poe2loot.market.scout import ScoutClient
from poe2loot.market.trade2 import Trade2Client
from poe2loot.models.item import ParsedItem
from poe2loot.models.valuation import Valuation
from poe2loot.parser import StatsIndex, parse_clipboard
from poe2loot.pricing.engine import PricingEngine
from poe2loot.pricing.queue import BudgetExhausted, RequestBudget
from poe2loot.pricing.statistics import PRICING_MODEL_VERSION
from poe2loot.sounds import (
    DEFAULT_ALERT_KIND,
    DEFAULT_CHAMPION_KIND,
    DEFAULT_COMPLETE_KIND,
    DEFAULT_HIGH_KIND,
    DEFAULT_MEDIUM_KIND,
    DEFAULT_RANK_KIND,
    normalize_sound_kind,
    play_sound,
    sound_duration,
)
from poe2loot.storage import Database, SqliteMarketCache, SqliteRateLimitStore, StashRepository
from poe2loot.storage.repositories import ScanSessionRepository
from poe2loot.timeutil import format_dt, utcnow

LOGGER = logging.getLogger("poe2loot.app")
FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path.cwd()
RES_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
STATIC_DIR = (
    (RES_DIR / "poe2loot" / "web" / "static") if FROZEN else (Path(__file__).resolve().parent / "web" / "static")
)

RATES_AUTO_MINUTES = 15
TIER_LABELS = {
    "junk": "🔴 Lixo",
    "medium": "🟡 Médio",
    "high": "🟢 Alto valor",
    "unknown": "⚪ Sem preço",
    None: "⏳ Analisando",
}
TABLES_SQL = """
CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS session_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER NOT NULL, tab TEXT NOT NULL, tab_index INTEGER,
    col INTEGER, row INTEGER, width INTEGER, height INTEGER, fingerprint TEXT NOT NULL, raw_text TEXT NOT NULL,
    name TEXT, base_type TEXT, rarity TEXT, family TEXT, item_class TEXT, ilvl INTEGER,
    status TEXT NOT NULL DEFAULT 'pending', tier TEXT, estimated_ex REAL, estimated_div REAL, estimated_chaos REAL,
    suggested_text TEXT, suggested_amount REAL, suggested_currency TEXT, confidence TEXT, low_ex REAL, high_ex REAL,
    trade_url TEXT, reason TEXT, error TEXT, valuation_json TEXT, created_at TEXT NOT NULL, updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_session_items_session ON session_items(session_id, id);
CREATE INDEX IF NOT EXISTS idx_session_items_fp ON session_items(fingerprint, status);
CREATE TABLE IF NOT EXISTS session_stashes (
    session_id INTEGER NOT NULL, page INTEGER NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY (session_id, page)
);
"""

THEMES = ("scorpion", "ember", "ivory", "obsidian")

# Grade 12x12 validada ao vivo em 2560x1440: referência para escala proporcional em 16:9.
REFERENCE_CLIENT_SIZE = (2560, 1440)
REFERENCE_GRID = (22.0, 214.0, 70.0, 70.0)  # grid_x, grid_y, cell_w, cell_h
# Grades medidas ao vivo por resolução (quando disponíveis). Outras resoluções 16:9 usam escala proporcional.
BUILTIN_CALIBRATIONS: dict[tuple[int, int], tuple[float, float, float, float]] = {
    REFERENCE_CLIENT_SIZE: REFERENCE_GRID,
    # 1920x1080 medido ao vivo em um monitor Full HD (Monitor2): linhas verticais 14..646, horizontais 160..790,
    # célula ~52.5 px - confirma a escala proporcional de 0,75 da grade de referência.
    (1920, 1080): (16.5, 160.5, 52.5, 52.5),
    # 3440x1440 (ultrawide 21:9) medido ao vivo em print fullscreen de tester: linhas verticais ~21..862,
    # horizontais ~167..1008, célula ~70,12 px. A grade fica ~47 px mais ALTA que a referência 2560x1440
    # (por isso a estimativa por altura em 214 deslocava as linhas em 1 célula).
    (3440, 1440): (21.0, 167.0, 70.12, 70.12),
}
LOCALIZED_ITEM_HEADERS: dict[str, tuple[str, ...]] = {
    "pt-BR": ("Classe do Item:", "Raridade:"),
    "es": ("Clase del objeto:", "Clase de objeto:", "Rareza:"),
    "de": ("Gegenstandsklasse:", "Seltenheit:"),
    "fr": ("Classe d'objet:", "Rareté:"),
}


def localized_item_header_language(text: str) -> str | None:
    """Detecta texto de item copiado em idioma diferente do inglês (o parser só entende EN)."""
    first_lines = [line.strip() for line in text.lstrip().splitlines()[:3] if line.strip()]
    for lang, prefixes in LOCALIZED_ITEM_HEADERS.items():
        if any(line.startswith(prefix) for line in first_lines for prefix in prefixes):
            return lang
    return None


def looks_like_item_text(text: str) -> bool:
    """True para texto de item em EN (aceito pelo parser) ou em idioma localizado (para avisar o usuário)."""
    stripped = text.lstrip()
    return stripped.startswith(("Item Class:", "Rarity:")) or localized_item_header_language(stripped) is not None


def normalize_theme(value: Any) -> str:
    """Normaliza o tema visual do painel (fallback: scorpion, o tema oficial da marca)."""
    text = str(value or "").strip().lower()
    if text == "twitch":  # nome antigo do tema oficial
        text = "scorpion"
    return text if text in THEMES else "scorpion"


def fingerprint_of(raw_text: str) -> str:
    import hashlib

    normalized = "\n".join(line.strip() for line in raw_text.splitlines() if line.strip())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class Pricer(threading.Thread):
    """Worker assíncrono: parse -> PricingEngine -> grava resultado no banco."""

    def __init__(self, app: AppState) -> None:
        super().__init__(daemon=True, name="pricer")
        self.app = app
        self.jobs: queue.Queue[tuple[int, str] | None] = queue.Queue()
        self._queued_ids: set[int] = set()
        self.http: RateLimitedHttp | None = None
        self.trade2: Trade2Client | None = None
        self.engine: PricingEngine | None = None
        self.stats_index: StatsIndex | None = None

    def enqueue(self, item_id: int, raw_text: str) -> None:
        if item_id in self._queued_ids:
            return
        self._queued_ids.add(item_id)
        self.jobs.put((item_id, raw_text))

    def stop(self) -> None:
        self.jobs.put(None)

    def run(self) -> None:
        while not self.app._stop.is_set():
            try:
                asyncio.run(self._main())
                return
            except Exception:  # noqa: BLE001
                LOGGER.exception("worker de precificação caiu; reiniciando em 2s")
                time.sleep(2.0)

    async def _setup(self) -> None:
        if self.engine is not None:
            return
        cfg = self.app.cfg
        if self.http is None:
            limiter = RateLimiter(
                safety_margin_pct=cfg.market.budget.safety_margin_pct, store=SqliteRateLimitStore(self.app.db)
            )
            self.http = RateLimitedHttp(limiter, user_agent=cfg.market.user_agent)
            self.app.limiter = limiter
        self.trade2 = Trade2Client(
            self.http,
            cfg.market.trade2_base_url,
            SqliteMarketCache(self.app.db),
            data_ttl_seconds=cfg.market.cache_ttl.static_data_hours * 3600,
            search_ttl_seconds=cfg.market.cache_ttl.search_minutes * 60,
            fetch_ttl_seconds=cfg.market.cache_ttl.listing_fetch_minutes * 60,
        )
        payload = await self.trade2.get_stats()
        self.stats_index = StatsIndex.from_trade_stats(payload)
        snapshot = self.app.rates()
        if snapshot is None:
            snapshot = await self.app.scout_snapshot(self.http, fetch_catalog=False)
        self.engine = PricingEngine(
            trade2=self.trade2,
            snapshot=snapshot,
            config=cfg,
            budget=RequestBudget(max_searches=cfg.market.budget.search_per_session),
        )

    async def _main(self) -> None:
        try:
            # ao abrir o app, atualiza o câmbio de verdade (não reaproveita o snapshot da última sessão)
            await self.app.refresh_rates(force=True)
            self.app._reset_rates_auto_timer()
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("não foi possível obter câmbio agora: %s", exc)
        asyncio.create_task(self.app.icon_backfill_loop())
        asyncio.create_task(self.app.refresh_catalog(self.http))
        asyncio.create_task(self.app.refresh_leagues(self.http))
        while True:
            job = await asyncio.to_thread(self.jobs.get)
            if job is None:
                break
            item_id, raw_text = job
            try:
                await self._price_one(item_id, raw_text)
            except BudgetExhausted as exc:
                self.app.update_item(item_id, status="pending", error=str(exc))
            except Exception as exc:  # noqa: BLE001
                LOGGER.exception("falha ao precificar item %s", item_id)
                self.app.update_item(item_id, status="error", error=f"{type(exc).__name__}: {exc}")
            finally:
                self._queued_ids.discard(item_id)
        if self.http is not None:
            await self.http.aclose()

    async def _price_one(self, item_id: int, raw_text: str) -> None:
        app = self.app
        cached = app.find_cached_valuation(fingerprint_of(raw_text), item_id)
        await self._setup()
        assert self.engine is not None and self.stats_index is not None
        if self.engine.snapshot.league != app.current_league():
            await app.refresh_rates(force=True)
        if cached is not None:
            app.save_valuation(item_id, Valuation.model_validate_json(cached), self.engine.snapshot)
            await app.resolve_icon_for_item(item_id)
            return
        item = parse_clipboard(raw_text, self.stats_index)
        valuation = await self.engine.price(item)
        app.save_valuation(item_id, valuation, self.engine.snapshot, item=item)
        await app.resolve_icon_for_item(item_id)


class AppState:
    def __init__(self, cfg: AppConfig, *, muted: bool = False) -> None:
        self.cfg = cfg
        self.base_dir = APP_DIR
        # Modo de teste/headless: silencioso (nenhum som disparado, nem por timers pendentes).
        self.muted = bool(muted) or os.environ.get("POE2LOOT_MUTE") == "1"
        db_path = Path(cfg.database.path)
        if not db_path.is_absolute():
            db_path = APP_DIR / db_path
        self.db = Database(db_path)
        # executa o DDL complementar via API pública do Database
        for statement in TABLES_SQL.split(";"):
            if statement.strip():
                self.db.execute(statement)
        existing_cols = {row["name"] for row in self.db.fetchall("PRAGMA table_info(session_items)")}
        if "image_b64" not in existing_cols:
            self.db.execute("ALTER TABLE session_items ADD COLUMN image_b64 TEXT")
        if "icon_url" not in existing_cols:
            self.db.execute("ALTER TABLE session_items ADD COLUMN icon_url TEXT")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS image_gallery (key TEXT PRIMARY KEY, image_b64 TEXT NOT NULL, quality REAL NOT NULL, updated_at TEXT NOT NULL)"
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS item_icons (token TEXT PRIMARY KEY, key TEXT NOT NULL UNIQUE, image_b64 TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        # troca de fonte/CDN dos ícones: limpa o cache antigo uma vez para rebaixar artes corrigidas
        if self.get_state_value("icon_source_version", "") != ICON_SOURCE_VERSION:
            self.db.execute("DELETE FROM item_icons")
            self.set_state_value("icon_source_version", ICON_SOURCE_VERSION)
        self._icon_tokens: dict[str, str] = {
            str(row["key"]): str(row["token"]) for row in self.db.fetchall("SELECT token, key FROM item_icons")
        }
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS podium_history ("
            "league TEXT NOT NULL, fingerprint TEXT NOT NULL, name TEXT, base_type TEXT, rarity TEXT, tier TEXT, "
            "estimated_ex REAL NOT NULL, suggested_text TEXT, icon_url TEXT, session_id INTEGER, tab TEXT, "
            "col INTEGER, row INTEGER, width INTEGER, height INTEGER, raw_text TEXT, recorded_at TEXT NOT NULL, "
            "PRIMARY KEY (league, fingerprint))"
        )
        podium_cols = {r["name"] for r in self.db.fetchall("PRAGMA table_info(podium_history)")}
        if "raw_text" not in podium_cols:
            self.db.execute("ALTER TABLE podium_history ADD COLUMN raw_text TEXT")
        # Pódio histórico é zerado quando o modelo de precificação muda (ex.: v4 na 0.8.5):
        # entradas antigas foram calculadas com comparações injustas (bases diferentes etc.).
        if self.get_state_value("podium_model_version", "") != PRICING_MODEL_VERSION:
            self.db.execute("DELETE FROM podium_history")
            # Buscas/listagens em cache do Trade2 também ficam velhas quando o modelo muda.
            self.db.execute(
                "DELETE FROM market_cache WHERE source='trade2' AND "
                "(cache_key LIKE 'trade2:search:%' OR cache_key LIKE 'trade2:fetch:%')"
            )
            self.set_state_value("podium_model_version", PRICING_MODEL_VERSION)
        self._lock = threading.RLock()
        self._probe = Win32WindowProbe()
        self._calibration_cache: dict[str, Any] = {}
        self._calibration_status: str = "unknown"  # exact | scaled | missing | unknown
        self._calibration_detected: tuple[int, int] | None = None
        self._pricer = Pricer(self)
        self._stop = threading.Event()
        self._shutdown_lock = threading.Lock()
        self._shutdown_done = False
        self._rates_auto_at: datetime = utcnow() + timedelta(minutes=RATES_AUTO_MINUTES)
        self._server: ThreadingHTTPServer | None = None
        self._http: RateLimitedHttp | None = None
        self._snapshot: Any = None
        self._icon_catalog: tuple[dict[str, str], dict[str, str]] | None = None
        self._webview_window: Any = None
        self._tray_rebuild: Any = None
        self._settings: dict[str, Any] | None = None
        self._update_info: dict[str, Any] | None = self._load_update_cache()
        self._update_runtime: dict[str, Any] = {"status": "idle", "progress": 0.0, "error": None}
        self._update_lock = threading.RLock()
        self._update_notified_version = ""
        self._tray_notify: Any = None
        self.limiter: RateLimiter | None = None
        self._stats_cache: dict[str, Any] = {}
        self._started = False
        self.port = int(os.environ.get("POE2LOOT_PORT", str(cfg.web.port)))
        self.cfg.league = self.current_league()
        self._ensure_session()
        self._pending_on_start = self._cleanup_session_rows()
        self._seed_podium_history()

    # ------------------------------------------------------------------ estado chave/valor
    def get_state_value(self, key: str, default: str = "") -> str:
        row = self.db.fetchone("SELECT value FROM app_state WHERE key = ?", (key,))
        return str(row["value"]) if row is not None else default

    def set_state_value(self, key: str, value: str) -> None:
        self.db.execute(
            "INSERT INTO app_state(key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (key, value, format_dt(utcnow())),
        )

    # ------------------------------------------------------------------ configurações (idioma, tema, liga, sons)
    def default_settings(self) -> dict[str, Any]:
        return {
            "language": "pt-BR",
            "theme": "scorpion",
            "league": self.cfg.league,
            "sound_medium": True,
            "sound_high": True,
            "sound_volume": 0.8,
            "sound_medium_kind": DEFAULT_MEDIUM_KIND,
            "sound_high_kind": DEFAULT_HIGH_KIND,
            "sound_rank": True,
            "sound_rank_kind": DEFAULT_RANK_KIND,
            "sound_champion": True,
            "sound_champion_kind": DEFAULT_CHAMPION_KIND,
            "sound_complete": True,
            "sound_complete_kind": DEFAULT_COMPLETE_KIND,
            "sound_alert": True,
            "sound_alert_kind": DEFAULT_ALERT_KIND,
            "sound_defaults_version": 4,
            "welcome_hidden": False,
        }

    def settings(self) -> dict[str, Any]:
        if self._settings is not None:
            return dict(self._settings)
        merged = self.default_settings()
        raw = self.get_state_value("settings_json")
        if raw:
            try:
                loaded = json.loads(raw)
            except Exception:  # noqa: BLE001
                loaded = None
            if isinstance(loaded, dict):
                merged["language"] = normalize_language(loaded.get("language"))
                merged["theme"] = normalize_theme(loaded.get("theme"))
                league = loaded.get("league")
                if isinstance(league, str) and league.strip():
                    merged["league"] = league.strip()[:80]
                for key in (
                    "sound_medium",
                    "sound_high",
                    "sound_rank",
                    "sound_champion",
                    "sound_complete",
                    "sound_alert",
                    "welcome_hidden",
                ):
                    if isinstance(loaded.get(key), bool):
                        merged[key] = loaded[key]
                try:
                    saved_sound_version = int(loaded.get("sound_defaults_version") or 0)
                except (TypeError, ValueError):
                    saved_sound_version = 0
                for key in (
                    "sound_medium_kind",
                    "sound_high_kind",
                    "sound_rank_kind",
                    "sound_champion_kind",
                    "sound_complete_kind",
                    "sound_alert_kind",
                ):
                    value = normalize_sound_kind(loaded.get(key), str(merged[key]))
                    # Antes da v4 os 6 sons classicos (sparkle/medium/tritone/bell/podium/
                    # champion) eram a sintese propria. Quem os tinha salvos recebe o novo
                    # padrao NeverSink na primeira carga; depois de salvar na v4, escolhas
                    # explicitas dos classicos (agora opcionais) sao preservadas.
                    if saved_sound_version < 4 and not value.startswith("ns_"):
                        value = str(merged[key])
                    merged[key] = value
                volume = loaded.get("sound_volume")
                if isinstance(volume, (int, float)):
                    merged["sound_volume"] = max(0.0, min(1.0, float(volume)))
        self._settings = merged
        return dict(merged)

    def update_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        current = self.settings()
        if "language" in payload:
            current["language"] = normalize_language(str(payload.get("language") or current.get("language")))
        if "theme" in payload:
            current["theme"] = normalize_theme(payload.get("theme"))
        old_league = str(current.get("league") or self.cfg.league)
        if "league" in payload:
            league = str(payload.get("league") or "").strip()[:80]
            if league:
                current["league"] = league
        for key in (
            "sound_medium",
            "sound_high",
            "sound_rank",
            "sound_champion",
            "sound_complete",
            "sound_alert",
            "welcome_hidden",
        ):
            if key in payload:
                current[key] = bool(payload[key])
        for key in (
            "sound_medium_kind",
            "sound_high_kind",
            "sound_rank_kind",
            "sound_champion_kind",
            "sound_complete_kind",
            "sound_alert_kind",
        ):
            if key in payload:
                current[key] = normalize_sound_kind(payload.get(key), str(current[key]))
        if "sound_volume" in payload:
            try:
                current["sound_volume"] = max(0.0, min(1.0, float(payload["sound_volume"])))
            except (TypeError, ValueError):
                pass
        self._settings = current
        self.set_state_value("settings_json", json.dumps(current, ensure_ascii=False))
        if current.get("league") != old_league:
            self._apply_league_change(str(current.get("league") or self.cfg.league))
        if callable(self._tray_rebuild):
            try:
                self._tray_rebuild()
            except Exception:  # noqa: BLE001
                LOGGER.debug("não foi possível atualizar o menu da bandeja", exc_info=True)
        return dict(current)

    def language(self) -> str:
        return normalize_language(self.settings().get("language"))

    def support_links(self) -> list[dict[str, str]]:
        """Links de apoio ao projeto configurados em config.yaml (apenas http/https)."""

        def clean(value: str) -> str:
            url = str(value or "").strip()
            return url[:300] if url.lower().startswith(("https://", "http://")) else ""

        links: list[dict[str, str]] = []
        coffee = clean(self.cfg.support.buy_me_a_coffee)
        if coffee:
            links.append({"id": "coffee", "url": coffee})
        patreon = clean(self.cfg.support.patreon)
        if patreon:
            links.append({"id": "patreon", "url": patreon})
        paypal = clean(self.cfg.support.paypal)
        if paypal:
            links.append({"id": "paypal", "url": paypal})
        return links

    def bitcoin_address(self) -> str:
        """Endereço Bitcoin (legacy/bech32/taproot), Lightning address ou LNURL (lnurl1...) configurado."""
        text = str(self.cfg.support.bitcoin or "").strip()
        for prefix in ("bitcoin:", "lightning:"):
            if text.lower().startswith(prefix):
                text = text[len(prefix) :].strip()
        if not text or len(text) > 1024 or any(ch.isspace() for ch in text):
            return ""
        if re.fullmatch(r"(bc1[a-z0-9]{6,87}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})", text):
            return text
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
            return text
        if re.fullmatch(r"lnurl1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{20,1023}", text.lower()):
            return text.lower()
        return ""

    def pix_key(self) -> str:
        """Chave Pix configurada (EVP aleatória, e-mail, CPF/CNPJ ou telefone); vazio se inválida."""
        text = str(self.cfg.support.pix_key or "").strip()
        if not text or len(text) > 140 or any(ch.isspace() for ch in text):
            return ""
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
            return text
        # chave aleatória (EVP) no formato UUID
        if re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", text):
            return text
        # CPF (11), CNPJ (14) ou telefone (10-13 dígitos), com ou sem pontuação
        if re.fullmatch(r"[\d+().\-/ ]+", text):
            digits = re.sub(r"\D", "", text)
            if 10 <= len(digits) <= 14:
                return text
        return ""

    def current_league(self) -> str:
        return str(self.settings().get("league") or self.cfg.league)

    def default_leagues(self) -> list[dict[str, str]]:
        league = self.cfg.league
        names = [league, "Standard", "Hardcore"]
        if league and not league.lower().startswith("hc "):
            names.append(f"HC {league}")
        out: list[dict[str, str]] = []
        seen: set[str] = set()
        for name in names:
            if name and name not in seen:
                seen.add(name)
                out.append({"id": name, "text": name})
        return out

    def available_leagues(self) -> list[dict[str, str]]:
        raw = self.get_state_value("leagues_json")
        leagues: list[dict[str, str]] = []
        if raw:
            try:
                loaded = json.loads(raw)
            except Exception:  # noqa: BLE001
                loaded = None
            if isinstance(loaded, list):
                for entry in loaded:
                    if isinstance(entry, dict) and entry.get("id"):
                        leagues.append({"id": str(entry["id"]), "text": str(entry.get("text") or entry["id"])})
                    elif isinstance(entry, str) and entry:
                        leagues.append({"id": entry, "text": entry})
        if not leagues:
            leagues = self.default_leagues()
        current = self.current_league()
        if current and not any(item["id"] == current for item in leagues):
            leagues.insert(0, {"id": current, "text": current})
        return leagues

    async def refresh_leagues(self, http: RateLimitedHttp | None = None) -> None:
        """Atualiza a lista de ligas disponíveis no Trade oficial (Standard, Hardcore, liga atual…)."""
        close = False
        try:
            if http is None:
                http = RateLimitedHttp(RateLimiter(), user_agent=self.cfg.market.user_agent, timeout=15.0)
                close = True
            client = Trade2Client(
                http,
                self.cfg.market.trade2_base_url,
                SqliteMarketCache(self.db),
                data_ttl_seconds=self.cfg.market.cache_ttl.static_data_hours * 3600,
                search_ttl_seconds=self.cfg.market.cache_ttl.search_minutes * 60,
                fetch_ttl_seconds=self.cfg.market.cache_ttl.listing_fetch_minutes * 60,
            )
            entries = await client.get_leagues()
            slim: list[dict[str, str]] = []
            for entry in entries:
                if not isinstance(entry, dict) or not entry.get("id"):
                    continue
                realm = str(entry.get("realm") or "poe2")
                if realm and realm != "poe2":
                    continue
                slim.append({"id": str(entry["id"]), "text": str(entry.get("text") or entry["id"])})
            if slim:
                self.set_state_value("leagues_json", json.dumps(slim, ensure_ascii=False))
        except Exception:  # noqa: BLE001 - lista de ligas é opcional
            LOGGER.debug("lista de ligas indisponível", exc_info=True)
        finally:
            if close and http is not None:
                await http.aclose()

    def _apply_league_change(self, league: str) -> None:
        """Troca a liga usada em preço/câmbio/histórico e invalida o câmbio em cache."""
        self.cfg.league = league
        self._snapshot = None
        try:
            self.set_state_value("rates_json", "")
        except Exception:  # noqa: BLE001
            pass
        try:
            self.db.execute("UPDATE sessions SET league = ? WHERE id = ?", (league, self.current_session_id()))
        except Exception:  # noqa: BLE001
            LOGGER.debug("não foi possível atualizar a liga da sessão", exc_info=True)
        if self._started:
            threading.Thread(target=self._refresh_rates_bg, daemon=True, name="rates-league").start()

    def _reset_rates_auto_timer(self) -> None:
        self._rates_auto_at = utcnow() + timedelta(minutes=RATES_AUTO_MINUTES)

    def _refresh_rates_bg(self) -> None:
        try:
            asyncio.run(self.refresh_rates(force=True))
        except Exception:  # noqa: BLE001
            LOGGER.debug("falha ao atualizar câmbio em segundo plano", exc_info=True)
        finally:
            self._reset_rates_auto_timer()

    def refresh_rates_sync(self) -> bool:
        try:
            asyncio.run(self.refresh_rates(force=True))
        except Exception:  # noqa: BLE001
            LOGGER.debug("falha ao atualizar câmbio", exc_info=True)
        finally:
            self._reset_rates_auto_timer()
        snapshot = self.rates()
        return snapshot is not None and snapshot.league == self.current_league()

    def _auto_refresh_rates_if_due(self) -> bool:
        """Dispara o auto-update do câmbio quando o prazo (15 min) venceu."""
        if utcnow() < self._rates_auto_at:
            return False
        self._reset_rates_auto_timer()
        self._refresh_rates_bg()
        return True

    def _rates_auto_loop(self) -> None:
        while not self._stop.is_set():
            try:
                if self._auto_refresh_rates_if_due():
                    continue
                remaining = (self._rates_auto_at - utcnow()).total_seconds()
                self._stop.wait(min(max(remaining, 1.0), 15.0))
            except Exception:  # noqa: BLE001
                LOGGER.debug("loop de auto-update do câmbio", exc_info=True)
                self._stop.wait(15.0)

    def rates_auto_state(self) -> dict[str, Any]:
        remaining = max(0, int((self._rates_auto_at - utcnow()).total_seconds()))
        return {"minutes": RATES_AUTO_MINUTES, "next_in": remaining}

    # ------------------------------------------------------------------ atualização automática / What's new
    def _load_update_cache(self) -> dict[str, Any] | None:
        raw = self.get_state_value("update_check_json")
        if not raw:
            return None
        try:
            loaded = json.loads(raw)
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(loaded, dict):
            return None
        if not loaded.get("latest_version") or not loaded.get("exe_url") or not loaded.get("sha_url"):
            return None
        return loaded

    def whats_new_state(self) -> dict[str, Any] | None:
        if self.get_state_value("last_seen_version") == __version__:
            return None
        repo = self.cfg.update.repo if self.cfg.update.enabled else updater_mod.DEFAULT_REPO
        return updater_mod.load_whats_new(__version__, self.language(), repo=repo)

    def ack_whats_new(self) -> None:
        self.set_state_value("last_seen_version", __version__)

    def update_install_supported(self) -> bool:
        if not FROZEN:
            return False
        exe = Path(sys.executable).resolve()
        return exe.suffix.lower() == ".exe" and exe.exists()

    def update_state(self) -> dict[str, Any]:
        info = self._update_info or {}
        latest = str(info.get("latest_version") or "") or None
        available = bool(latest and updater_mod.is_newer_version(latest, __version__))
        with self._update_lock:
            runtime = dict(self._update_runtime)
        status = str(runtime.get("status") or "idle")
        if status == "idle":
            if available:
                status = "available"
            elif info:
                status = "up_to_date"
        dismissed = bool(latest and self.get_state_value("update_dismissed_version") == latest)
        return {
            "enabled": bool(self.cfg.update.enabled),
            "current": __version__,
            "latest": latest,
            "available": available,
            "status": status,
            "progress": float(runtime.get("progress") or 0.0),
            "error": runtime.get("error"),
            "tag": info.get("tag"),
            "name": info.get("name"),
            "url": info.get("html_url"),
            "published_at": info.get("published_at"),
            "size": info.get("asset_size"),
            "checked_at": info.get("checked_at"),
            "install_supported": self.update_install_supported(),
            "dismissed": dismissed,
            "repo": info.get("repo") or self.cfg.update.repo,
        }

    def dismiss_update(self) -> None:
        latest = str((self._update_info or {}).get("latest_version") or "")
        if latest:
            self.set_state_value("update_dismissed_version", latest)

    def refresh_update_info(self, *, force: bool = False) -> dict[str, Any]:
        if not self.cfg.update.enabled:
            raise updater_mod.UpdateError("atualizações desabilitadas na configuração")
        if (
            not force
            and self._update_info is not None
            and updater_mod.cache_is_fresh(self._update_info, self.cfg.update.check_interval_hours)
        ):
            return dict(self._update_info)
        info = updater_mod.check_for_update(
            __version__,
            self.cfg.update.repo,
            timeout=self.cfg.update.timeout_seconds,
        )
        info["available"] = updater_mod.is_newer_version(info.get("latest_version"), __version__)
        self._update_info = info
        self.set_state_value("update_check_json", json.dumps(info, ensure_ascii=False))
        return dict(info)

    def start_update_check(self, *, force: bool = True) -> bool:
        if not self.cfg.update.enabled:
            raise updater_mod.UpdateError("atualizações desabilitadas na configuração")
        with self._update_lock:
            status = str(self._update_runtime.get("status") or "idle")
            if status in ("checking", "downloading", "verifying", "installing"):
                return False
            self._update_runtime = {"status": "checking", "progress": 0.0, "error": None}
        threading.Thread(target=self._update_check_worker, args=(force,), daemon=True, name="update-check").start()
        return True

    def _notify_update_once(self, info: dict[str, Any]) -> None:
        latest = str(info.get("latest_version") or "")
        if not latest or latest == self._update_notified_version:
            return
        if self.get_state_value("update_dismissed_version") == latest:
            return
        self._update_notified_version = latest
        notify = self._tray_notify
        if callable(notify):
            try:
                notify(
                    ui_text(self.language(), "update_notify_title"),
                    ui_text(self.language(), "update_notify_body", version=latest, current=__version__),
                )
            except Exception:  # noqa: BLE001
                LOGGER.debug("não foi possível notificar atualização na bandeja", exc_info=True)

    def _update_check_worker(self, force: bool) -> None:
        try:
            info = self.refresh_update_info(force=force)
            with self._update_lock:
                self._update_runtime = {"status": "idle", "progress": 0.0, "error": None}
            if info.get("available"):
                self._notify_update_once(info)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("falha ao verificar atualizações: %s", exc)
            with self._update_lock:
                self._update_runtime = {"status": "error", "progress": 0.0, "error": str(exc)}

    def start_update_install(self) -> bool:
        info = self._update_info
        if not info:
            raise updater_mod.UpdateError("nenhuma atualização verificada ainda; busque uma atualização primeiro")
        latest = str(info.get("latest_version") or "")
        if not updater_mod.is_newer_version(latest, __version__):
            raise updater_mod.UpdateError("você já está na versão mais recente")
        if not self.update_install_supported():
            raise updater_mod.UpdateError(
                "atualização automática disponível apenas no executável (.exe); baixe a release pelo GitHub"
            )
        with self._update_lock:
            status = str(self._update_runtime.get("status") or "idle")
            if status in ("downloading", "verifying", "installing"):
                return False
            self._update_runtime = {"status": "downloading", "progress": 0.0, "error": None}
        threading.Thread(target=self._install_update_worker, args=(dict(info),), daemon=True, name="update-install").start()
        return True

    def _install_update_worker(self, info: dict[str, Any]) -> None:
        try:
            dest = updater_mod.ensure_update_dir(self.base_dir)

            def report_progress(fraction: float) -> None:
                with self._update_lock:
                    self._update_runtime["status"] = "downloading"
                    self._update_runtime["progress"] = round(max(0.0, min(1.0, fraction)) * 100.0, 1)

            new_exe = updater_mod.download_update(
                info,
                dest,
                progress=report_progress,
                timeout=max(60.0, self.cfg.update.timeout_seconds),
            )
            with self._update_lock:
                self._update_runtime = {"status": "verifying", "progress": 100.0, "error": None}
            target = Path(sys.executable).resolve()
            parent_pid = os.getppid() if FROZEN else None
            script = updater_mod.write_update_script(
                dest, target, new_exe, os.getpid(), args=sys.argv[1:], parent_pid=parent_pid
            )
            with self._update_lock:
                self._update_runtime = {"status": "installing", "progress": 100.0, "error": None}
            updater_mod.launch_updater(script)
            LOGGER.info("atualização %s pronta; reiniciando o app via %s", info.get("latest_version"), script.name)
            try:
                self.shutdown()
            except Exception:  # noqa: BLE001
                LOGGER.debug("falha no shutdown antes de atualizar", exc_info=True)
            time.sleep(0.5)
            _force_exit(0)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("falha ao instalar atualização: %s", exc)
            with self._update_lock:
                self._update_runtime = {"status": "error", "progress": 0.0, "error": str(exc)}

    def _update_auto_loop(self) -> None:
        if not (self.cfg.update.enabled and self.cfg.update.auto_check):
            return
        if self._stop.wait(4.0):
            return
        while not self._stop.is_set():
            try:
                self.start_update_check(force=False)
            except Exception:  # noqa: BLE001
                LOGGER.debug("verificação automática de atualização falhou", exc_info=True)
            if self._stop.wait(1800.0):
                break

    # ------------------------------------------------------------------ stashes da sessão (mapas 12x12)
    def _init_stash_pages(self, session_id: int) -> None:
        """Garante ao menos a Stash 1; migra sessões antigas com abas numéricas (coluna `tab`)."""
        rows = self.db.fetchall("SELECT page FROM session_stashes WHERE session_id = ? ORDER BY page", (session_id,))
        if rows:
            return
        tab_rows = self.db.fetchall(
            "SELECT DISTINCT tab FROM session_items WHERE session_id = ? AND tab IS NOT NULL", (session_id,)
        )
        pages = sorted({int(str(r["tab"]).strip()) for r in tab_rows if str(r["tab"]).strip().isdigit()})
        if not pages:
            pages = [1]
        now = format_dt(utcnow())
        for page in pages:
            self.db.execute(
                "INSERT OR IGNORE INTO session_stashes(session_id, page, created_at) VALUES (?, ?, ?)",
                (session_id, page, now),
            )
        current = self.get_state_value("active_stash", "")
        if current not in {str(page) for page in pages}:
            legacy = self.get_state_value("active_tab", "").strip()
            chosen = int(legacy) if legacy.isdigit() and int(legacy) in pages else pages[0]
            self.set_state_value("active_stash", str(chosen))

    def stashes(self, session_id: int | None = None) -> list[int]:
        sid = session_id if session_id is not None else self._ensure_session()
        self._init_stash_pages(sid)
        rows = self.db.fetchall("SELECT page FROM session_stashes WHERE session_id = ? ORDER BY page", (sid,))
        return [int(r["page"]) for r in rows]

    def get_active_stash(self) -> int:
        sid = self._ensure_session()
        pages = self.stashes(sid)
        raw = self.get_state_value("active_stash", str(pages[0]))
        try:
            page = int(raw)
        except (TypeError, ValueError):
            page = pages[0]
        return page if page in pages else pages[0]

    def set_active_stash(self, page: int) -> None:
        pages = self.stashes()
        if page not in pages:
            raise ValueError(f"stash inválida: {page}")
        self.set_state_value("active_stash", str(page))

    def add_stash(self) -> int:
        """Adiciona a próxima Stash (mapa 12x12) na sessão atual e a deixa ativa."""
        with self._lock:
            sid = self._ensure_session()
            pages = self.stashes(sid)
            next_page = (max(pages) + 1) if pages else 1
            self.db.execute(
                "INSERT INTO session_stashes(session_id, page, created_at) VALUES (?, ?, ?)",
                (sid, next_page, format_dt(utcnow())),
            )
            self.set_state_value("active_stash", str(next_page))
            return next_page

    def clear_stash(self) -> int:
        """Limpa os itens da stash ativa desta sessão (mantém a página vazia e o histórico)."""
        with self._lock:
            sid = self._ensure_session()
            page = self.get_active_stash()
            cursor = self.db.execute("DELETE FROM session_items WHERE session_id = ? AND tab = ?", (sid, str(page)))
            return int(cursor.rowcount or 0)

    def _audio_enabled(self) -> bool:
        """False em modo headless/mudo ou apos shutdown (evita sons tardios de timers)."""
        return not self.muted and not self._stop.is_set()

    def play_tier_sound(self, tier: str) -> bool:
        if not self._audio_enabled():
            return False
        cfg = self.settings()
        if tier == "high":
            if not cfg.get("sound_high", True):
                return False
            kind = normalize_sound_kind(cfg.get("sound_high_kind"), DEFAULT_HIGH_KIND)
        elif tier == "medium":
            if not cfg.get("sound_medium", True):
                return False
            kind = normalize_sound_kind(cfg.get("sound_medium_kind"), DEFAULT_MEDIUM_KIND)
        else:
            return False
        return play_sound(kind, float(cfg.get("sound_volume", 0.8)), self.base_dir / "data" / "sounds")

    def play_ranking_sound(self, event: str) -> bool:
        """Som de ranking histórico: `rank` (novo 2º/3º lugar) ou `champion` (novo Top 1 da liga)."""
        if not self._audio_enabled():
            return False
        cfg = self.settings()
        if event == "champion":
            if not cfg.get("sound_champion", True):
                return False
            kind = normalize_sound_kind(cfg.get("sound_champion_kind"), DEFAULT_CHAMPION_KIND)
        elif event == "rank":
            if not cfg.get("sound_rank", True):
                return False
            kind = normalize_sound_kind(cfg.get("sound_rank_kind"), DEFAULT_RANK_KIND)
        else:
            return False
        return play_sound(kind, float(cfg.get("sound_volume", 0.8)), self.base_dir / "data" / "sounds")

    def _play_ranking_sound_safe(self, event: str) -> None:
        try:
            self.play_ranking_sound(event)
        except Exception:  # noqa: BLE001
            LOGGER.debug("falha ao tocar som de ranking", exc_info=True)

    def play_complete_sound(self) -> bool:
        """Toque único quando todas as análises pendentes da sessão terminam."""
        if not self._audio_enabled():
            return False
        cfg = self.settings()
        if not cfg.get("sound_complete", True):
            return False
        kind = normalize_sound_kind(cfg.get("sound_complete_kind"), DEFAULT_COMPLETE_KIND)
        return play_sound(kind, float(cfg.get("sound_volume", 0.8)), self.base_dir / "data" / "sounds")

    def _play_complete_sound_safe(self) -> None:
        try:
            self.play_complete_sound()
        except Exception:  # noqa: BLE001
            LOGGER.debug("falha ao tocar som de análises concluídas", exc_info=True)

    def play_alert_sound(self) -> bool:
        """Som de alerta quando algo não pode ser feito (ex.: item copiado com cliente fora do inglês)."""
        if not self._audio_enabled():
            return False
        cfg = self.settings()
        if not cfg.get("sound_alert", True):
            return False
        kind = normalize_sound_kind(cfg.get("sound_alert_kind"), DEFAULT_ALERT_KIND)
        return play_sound(kind, float(cfg.get("sound_volume", 0.8)), self.base_dir / "data" / "sounds")

    def _play_alert_sound_safe(self) -> None:
        try:
            self.play_alert_sound()
        except Exception:  # noqa: BLE001
            LOGGER.debug("falha ao tocar som de alerta", exc_info=True)

    def _tier_sound_kind(self, tier: str) -> str:
        cfg = self.settings()
        if tier == "high":
            return normalize_sound_kind(cfg.get("sound_high_kind"), DEFAULT_HIGH_KIND)
        return normalize_sound_kind(cfg.get("sound_medium_kind"), DEFAULT_MEDIUM_KIND)

    def _ranking_sound_kind(self, event: str) -> str:
        cfg = self.settings()
        if event == "champion":
            return normalize_sound_kind(cfg.get("sound_champion_kind"), DEFAULT_CHAMPION_KIND)
        return normalize_sound_kind(cfg.get("sound_rank_kind"), DEFAULT_RANK_KIND)

    def _ranking_sound_enabled(self, event: str) -> bool:
        cfg = self.settings()
        if event == "champion":
            return bool(cfg.get("sound_champion", True))
        return bool(cfg.get("sound_rank", True))

    def test_sound(self, kind: str) -> bool:
        if not self._audio_enabled():
            return False
        sound = normalize_sound_kind(kind, DEFAULT_MEDIUM_KIND)
        return play_sound(sound, float(self.settings().get("sound_volume", 0.8)), self.base_dir / "data" / "sounds")

    # ------------------------------------------------------------------ sessão
    def _ensure_session(self) -> int:
        with self._lock:
            current = self.get_state_value("current_session_id")
            if current:
                row = ScanSessionRepository(self.db).get(int(current))
                if row is not None and row["status"] == "running":
                    sid = int(current)
                    self._init_stash_pages(sid)
                    return sid
            session_id = ScanSessionRepository(self.db).create(
                league=self.current_league(), mode="A", notes="Modo Manual (observador passivo de clipboard)"
            )
            self.set_state_value("current_session_id", str(session_id))
            self.db.execute(
                "INSERT OR IGNORE INTO session_stashes(session_id, page, created_at) VALUES (?, 1, ?)",
                (session_id, format_dt(utcnow())),
            )
            self.set_state_value("active_stash", "1")
            return session_id

    def new_session(self) -> int:
        with self._lock:
            current = self.get_state_value("current_session_id")
            if current:
                ScanSessionRepository(self.db).finish(int(current), "completed", notes="sessão encerrada pelo usuário")
            self.set_state_value("current_session_id", "")
            return self._ensure_session()

    # ------------------------------------------------------------------ ícones (PoE2Scout /Items)
    def _catalog(self) -> tuple[dict[str, str], dict[str, str]]:
        if self._icon_catalog is not None:
            return self._icon_catalog
        by_name: dict[str, str] = {}
        by_type: dict[str, str] = {}
        raw = self.get_state_value("scout_items_json")
        if raw:
            try:
                entries = json.loads(raw)
            except Exception:  # noqa: BLE001
                entries = []
            for entry in entries if isinstance(entries, list) else []:
                icon = entry.get("IconUrl")
                if not icon:
                    continue
                text = str(entry.get("Text") or "").strip().lower()
                name = str(entry.get("Name") or "").strip().lower()
                typ = str(entry.get("Type") or "").strip().lower()
                for key in (name, text):
                    if key:
                        by_name.setdefault(key, icon)
                if typ:
                    by_type.setdefault(typ, icon)
        self._icon_catalog = (by_name, by_type)
        return self._icon_catalog

    def resolve_icon(self, name: str | None, base_type: str | None) -> str | None:
        by_name, by_type = self._catalog()
        for key in ((name or "").strip().lower(), (base_type or "").strip().lower()):
            if key and key in by_name:
                return by_name[key]
        for key in ((base_type or "").strip().lower(), (name or "").strip().lower()):
            if key and key in by_type:
                return by_type[key]
        return None

    # ------------------------------------------------------------------ ícones (catálogo ExileData + arte oficial)
    def apply_catalog_icon_url(
        self,
        item_id: int,
        name: str | None,
        base_type: str | None,
        rarity: str | None,
        raw_text: str | None = None,
    ) -> None:
        cat = catalog_lookup(name, base_type, rarity, raw_text=raw_text)
        if cat is None:
            return
        self.db.execute("UPDATE session_items SET icon_url = ? WHERE id = ?", (catalog_icon_url(cat[0]), item_id))

    def fetch_icon_data(self, dds: str) -> str | None:
        """Baixa a arte oficial (webp/png) do CDN e guarda em `item_icons`; devolve o token local."""
        existing = self.db.fetchone("SELECT token FROM item_icons WHERE key = ?", (dds,))
        if existing is not None:
            token = str(existing["token"])
            self._icon_tokens[dds] = token
            return token
        payload: bytes | None = None
        for url in catalog_icon_urls(dds):
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "PoE2-Scorpion-PriceFilterLoot/0.8"})
                with urllib.request.urlopen(request, timeout=10) as response:
                    data = response.read()
                if data and len(data) > 100:
                    payload = data
                    break
            except Exception:  # noqa: BLE001
                continue
        if payload is None:
            return None
        token = icon_token(dds)
        mime = "image/webp" if payload[:4] == b"RIFF" else "image/png"
        data_url = f"data:{mime};base64," + base64.b64encode(payload).decode("ascii")
        self.db.execute(
            "INSERT INTO item_icons(token, key, image_b64, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET image_b64 = excluded.image_b64, updated_at = excluded.updated_at",
            (token, dds, data_url, format_dt(utcnow())),
        )
        self._icon_tokens[dds] = token
        return token

    def icon_data_url(self, token: str) -> str | None:
        row = self.db.fetchone("SELECT image_b64 FROM item_icons WHERE token = ?", (token,))
        return str(row["image_b64"]) if row is not None and row["image_b64"] else None

    def state_icon(self, item: dict[str, Any]) -> tuple[str | None, str]:
        cat = catalog_lookup(item.get("name"), item.get("base_type"), item.get("rarity"), raw_text=item.get("raw_text"))
        url = str(item.get("icon_url") or "")
        src = ""
        if cat is not None:
            url = catalog_icon_url(cat[0])
            token = self._icon_tokens.get(cat[0])
            if token:
                src = f"/api/icon/{token}"
        if not url:
            url = self.resolve_icon(item.get("name"), item.get("base_type")) or ""
        return (url or None), src

    # ------------------------------------------------------------------ taxas
    async def scout_snapshot(
        self, http: RateLimitedHttp | None = None, *, fetch_catalog: bool = True, use_cache: bool = True
    ) -> Any:
        close = False
        if http is None:
            http = RateLimitedHttp(RateLimiter(), user_agent=self.cfg.market.user_agent)
            close = True
        try:
            scout = ScoutClient(
                http,
                self.cfg.market.scout_base_url,
                SqliteMarketCache(self.db),
                currency_ttl_seconds=self.cfg.market.cache_ttl.scout_minutes * 60,
            )
            snapshot = await scout.get_currency_snapshot(self.current_league(), use_cache=use_cache)
            self._snapshot = snapshot
            self.set_state_value("rates_json", snapshot.model_dump_json())
            if fetch_catalog:
                await self.refresh_catalog(http)
            return snapshot
        finally:
            if close:
                await http.aclose()

    async def refresh_catalog(self, http: RateLimitedHttp | None = None) -> None:
        """Busca o catálogo de ícones do Scout em segundo plano (nunca bloqueia a precificação)."""
        close = False
        try:
            if http is None:
                http = RateLimitedHttp(RateLimiter(), user_agent=self.cfg.market.user_agent, timeout=15.0)
                close = True
            scout = ScoutClient(
                http,
                self.cfg.market.scout_base_url,
                SqliteMarketCache(self.db),
                currency_ttl_seconds=self.cfg.market.cache_ttl.scout_minutes * 60,
            )
            catalog = await scout.get_items(self.current_league())
            slim = [
                {"Text": e.get("Text"), "Name": e.get("Name"), "Type": e.get("Type"), "IconUrl": e.get("IconUrl")}
                for e in catalog
                if e.get("IconUrl")
            ]
            if slim:
                self.set_state_value("scout_items_json", json.dumps(slim, ensure_ascii=False))
                self._icon_catalog = None
        except Exception:  # noqa: BLE001 - catálogo é opcional
            LOGGER.debug("catálogo de ícones indisponível", exc_info=True)
        finally:
            if close and http is not None:
                await http.aclose()

    async def refresh_rates(self, *, force: bool = False) -> None:
        league = self.current_league()
        if not force and self._snapshot is not None and getattr(self._snapshot, "league", league) == league:
            return
        if not force:
            row = self.get_state_value("rates_json")
            if row:
                try:
                    from poe2loot.models.market import CurrencySnapshot

                    snapshot = CurrencySnapshot.model_validate_json(row)
                    if snapshot.league == league:
                        self._snapshot = snapshot
                        return
                except Exception:  # noqa: BLE001
                    pass
        try:
            snapshot = await self.scout_snapshot(fetch_catalog=False, use_cache=not force)
            engine = getattr(self._pricer, "engine", None)
            if engine is not None:
                engine.set_snapshot(snapshot)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("não foi possível obter câmbio agora: %s", exc)

    def rates(self) -> Any:
        league = self.current_league()
        if self._snapshot is not None and getattr(self._snapshot, "league", league) == league:
            return self._snapshot
        row = self.get_state_value("rates_json")
        if row:
            try:
                from poe2loot.models.market import CurrencySnapshot

                snapshot = CurrencySnapshot.model_validate_json(row)
                if snapshot.league == league:
                    self._snapshot = snapshot
                    return self._snapshot
            except Exception:  # noqa: BLE001
                return None
        return None

    # ------------------------------------------------------------------ cursor / grade 12x12
    def calibration_profiles(self) -> dict[str, dict[str, Any]]:
        """Perfis de grade 12x12 salvos manualmente por resolução (app_state.calibration_json)."""
        raw = self.get_state_value("calibration_json")
        if not raw:
            return {}
        try:
            loaded = json.loads(raw)
        except Exception:  # noqa: BLE001
            return {}
        profiles = loaded.get("profiles") if isinstance(loaded, dict) else None
        if not isinstance(profiles, dict):
            return {}
        out: dict[str, dict[str, Any]] = {}
        for key, value in profiles.items():
            if isinstance(value, dict):
                try:
                    int(value["client_width"])
                    int(value["client_height"])
                    float(value["grid_x"])
                    float(value["grid_y"])
                    float(value["cell_w"])
                    float(value["cell_h"])
                except (KeyError, TypeError, ValueError):
                    continue
                out[str(key)] = value
        return out

    def save_calibration_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Salva uma grade 12x12 manual para uma resolução do cliente (ex.: 1920x1080)."""
        try:
            width = int(payload["client_width"])
            height = int(payload["client_height"])
            gx, gy = float(payload["grid_x"]), float(payload["grid_y"])
            cw, ch = float(payload["cell_w"]), float(payload["cell_h"])
            cols = int(payload.get("columns") or 12)
            rows = int(payload.get("rows") or 12)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                "calibração inválida: informe client_width, client_height, grid_x, grid_y, cell_w e cell_h numéricos"
            ) from exc
        if width < 640 or height < 480 or width > 16384 or height > 16384:
            raise ValueError("resolução de cliente inválida")
        if cols != 12 or rows != 12:
            raise ValueError("a grade da stash padrão deve ser 12x12")
        if not all(math.isfinite(v) for v in (gx, gy, cw, ch)):
            raise ValueError("valores de calibração inválidos")
        if cw < 8 or ch < 8 or cw > 400 or ch > 400:
            raise ValueError("dimensões de célula inválidas")
        if gx < 0 or gy < 0 or gx + cols * cw > width + 1 or gy + rows * ch > height + 1:
            raise ValueError("grade fora da área cliente do jogo")
        key = f"{width}x{height}"
        profiles = self.calibration_profiles()
        profile = {
            "client_width": width,
            "client_height": height,
            "grid_x": round(gx, 2),
            "grid_y": round(gy, 2),
            "cell_w": round(cw, 2),
            "cell_h": round(ch, 2),
            "columns": cols,
            "rows": rows,
            "source": "manual",
        }
        profiles[key] = profile
        self.set_state_value("calibration_json", json.dumps({"profiles": profiles}, ensure_ascii=False))
        self._calibration_cache.clear()
        self._set_calibration_state("exact", (width, height))
        return profile

    def _set_calibration_state(self, status: str, size: tuple[int, int] | None) -> None:
        self._calibration_status = status
        self._calibration_detected = size

    def calibration_state(self) -> dict[str, Any]:
        detected = (
            f"{self._calibration_detected[0]}x{self._calibration_detected[1]}" if self._calibration_detected else ""
        )
        profiles = {f"{p['client_width']}x{p['client_height']}" for p in self.calibration_profiles().values()}
        builtins = {f"{w}x{h}" for w, h in BUILTIN_CALIBRATIONS}
        return {
            "status": self._calibration_status,
            "detected": detected,
            "reference": f"{REFERENCE_CLIENT_SIZE[0]}x{REFERENCE_CLIENT_SIZE[1]}",
            "profiles": sorted(profiles | builtins),
        }

    def calibration_for(self, tab: str | None = None, client_size: tuple[int, int] | None = None) -> Any:
        """Grade 12x12 da stash para a resolução atual do cliente do jogo.

        Ordem: perfil manual salvo para a resolução > grade embutida medida ao vivo >
        escala proporcional da grade de referência (mesma proporção 16:9) > sem grade (None).
        """
        from poe2loot.ingest.vision import GridCalibration

        cache_key = f"__stash__:{client_size[0]}x{client_size[1]}" if client_size else "__stash__:unknown"
        if cache_key in self._calibration_cache:
            return self._calibration_cache[cache_key]
        calibration = None
        if client_size is not None:
            width, height = int(client_size[0]), int(client_size[1])
            key = f"{width}x{height}"
            profile = self.calibration_profiles().get(key)
            if profile is not None:
                calibration = GridCalibration(
                    columns=int(profile.get("columns", 12)),
                    rows=int(profile.get("rows", 12)),
                    grid_x=float(profile["grid_x"]),
                    grid_y=float(profile["grid_y"]),
                    cell_w=float(profile["cell_w"]),
                    cell_h=float(profile["cell_h"]),
                    client_width=int(profile["client_width"]),
                    client_height=int(profile["client_height"]),
                )
                self._set_calibration_state("exact", (width, height))
            elif (width, height) in BUILTIN_CALIBRATIONS:
                gx, gy, cw, ch = BUILTIN_CALIBRATIONS[(width, height)]
                calibration = GridCalibration(
                    columns=12,
                    rows=12,
                    grid_x=gx,
                    grid_y=gy,
                    cell_w=cw,
                    cell_h=ch,
                    client_width=width,
                    client_height=height,
                )
                self._set_calibration_state("exact", (width, height))
            else:
                # Estimativa proporcional pela ALTURA (UI do jogo escala com a altura; stash ancorada no topo/esquerda).
                # Em 16:9 equivale a largura/2560 (validado em 1440p e 1080p); cobre também 16:10 e ultrawide 21:9
                # como estimativa (`scaled`, com aviso no mapa) até validação/medição própria.
                ref_w, ref_h = REFERENCE_CLIENT_SIZE
                gx, gy, cw, ch = REFERENCE_GRID
                scale = height / ref_h if height > 0 else 0.0
                if (
                    scale > 0
                    and gx * scale + 12 * cw * scale <= width + 1
                    and gy * scale + 12 * ch * scale <= height + 1
                ):
                    calibration = GridCalibration(
                        columns=12,
                        rows=12,
                        grid_x=gx * scale,
                        grid_y=gy * scale,
                        cell_w=cw * scale,
                        cell_h=ch * scale,
                        client_width=width,
                        client_height=height,
                    )
                    self._set_calibration_state("scaled", (width, height))
                else:
                    self._set_calibration_state("missing", (width, height))
            self._calibration_cache[cache_key] = calibration
            return calibration
        # compatibilidade: sem resolução detectada, tenta a calibração antiga salva no banco
        try:
            first = self.cfg.stashes[0]
            calibration = StashRepository(self.db).get_calibration(first.name, first.folder)
        except Exception:  # noqa: BLE001
            calibration = None
        self._calibration_cache[cache_key] = calibration
        return calibration

    def _game_window_rect(self) -> tuple[int, int, int, int] | None:
        """Retângulo (left, top, width, height) da área cliente da janela do jogo, se aberta."""
        try:
            hwnd = self._probe.find_game_window(
                self.cfg.game.process_name, self.cfg.game.window_title
            ) or self._probe.find_game_window(self.cfg.game.process_name)
            if hwnd is None:
                return None
            left, top, width, height = self._probe.client_screen_rect(hwnd)
            return int(left), int(top), int(width), int(height)
        except Exception:  # noqa: BLE001
            return None

    def cursor_cell(self, tab: str | None = None) -> tuple[int | None, int | None]:
        try:
            import win32api

            rect = self._game_window_rect()
            if rect is None:
                return None, None
            left, top, width, height = rect
            calibration = self.calibration_for(tab, (width, height))
            if calibration is None:
                return None, None
            cursor_x, cursor_y = win32api.GetCursorPos()
            client_x, client_y = cursor_x - left, cursor_y - top
            col = int((client_x - calibration.grid_x) // calibration.cell_w)
            row = int((client_y - calibration.grid_y) // calibration.cell_h)
            if 0 <= col < calibration.columns and 0 <= row < calibration.rows:
                return col, row
        except Exception:  # noqa: BLE001
            return None, None
        return None, None

    def screen_scan(
        self, cursor_col: int, cursor_row: int, expected: Any | None
    ) -> tuple[int, int, int, int, str | None, float] | None:
        """UMA leitura de tela por tecla manual (regra de overlay da GGG):
        1) mede evidência de destaque verde por célula;
        2) escolhe a posição do retângulo do item: usa o prior de tamanho (classe/base, ex.: Helmets=2x2) e,
           entre as posições possíveis ao redor do cursor, maximiza a evidência verde (robusto a tooltip);
        3) recorta a arte do item do próprio screenshot para exibir no mapa/tabela.
        Retorna (row, col, height, width, imagem_data_url) ou None."""
        try:
            rect = self._game_window_rect()
            if rect is None:
                return None
            left, top, width_px, height_px = rect
            calibration = self.calibration_for(None, (width_px, height_px))
            if calibration is None:
                return None
            import base64
            import io

            import numpy as np
            from PIL import Image, ImageGrab

            img = ImageGrab.grab(bbox=(left, top, left + width_px, top + height_px), all_screens=True).convert("RGB")
            rgb = np.asarray(img, dtype=np.float32)
        except Exception:  # noqa: BLE001
            return None
        rows, cols = calibration.rows, calibration.columns
        dom = np.zeros((rows, cols), dtype=np.float32)
        frac = np.zeros((rows, cols), dtype=np.float32)
        for r in range(rows):
            for c in range(cols):
                x0 = max(0, int(round(calibration.grid_x + (c + 0.15) * calibration.cell_w)))
                y0 = max(0, int(round(calibration.grid_y + (r + 0.15) * calibration.cell_h)))
                x1 = min(width_px, int(round(calibration.grid_x + (c + 0.85) * calibration.cell_w)))
                y1 = min(height_px, int(round(calibration.grid_y + (r + 0.85) * calibration.cell_h)))
                if x1 <= x0 or y1 <= y0:
                    continue
                patch = rgb[y0:y1, x0:x1]
                red, green, blue = patch[:, :, 0], patch[:, :, 1], patch[:, :, 2]
                dom[r, c] = float((green - np.maximum(red, blue)).mean())
                frac[r, c] = float(((green > red + 15) & (green > blue + 15)).mean())
        evidence = np.maximum(dom, 0.0) + frac * 8.0
        chosen: tuple[int, int, int, int] | None = None
        if expected is not None and expected.sizes:
            occupied: set[tuple[int, int]] = set()
            for row in self.db.fetchall(
                "SELECT row, col, width, height FROM session_items WHERE session_id = ? AND tab = ?",
                (self.current_session_id(), str(self.get_active_stash())),
            ):
                if row["row"] is None or row["col"] is None:
                    continue
                for dr in range(int(row["height"] or 1)):
                    for dc in range(int(row["width"] or 1)):
                        occupied.add((int(row["row"]) + dr, int(row["col"]) + dc))
            best_key: tuple[float, int, int, int] | None = None
            for w, h in expected.sizes:
                row_lo = max(0, cursor_row - h + 1)
                row_hi = min(cursor_row, rows - h)
                col_lo = max(0, cursor_col - w + 1)
                col_hi = min(cursor_col, cols - w)
                for origin_row in range(row_lo, row_hi + 1):
                    for origin_col in range(col_lo, col_hi + 1):
                        score = float(evidence[origin_row : origin_row + h, origin_col : origin_col + w].sum())
                        overlap = sum(
                            1
                            for rr in range(origin_row, origin_row + h)
                            for cc in range(origin_col, origin_col + w)
                            if (rr, cc) in occupied
                        )
                        # maior evidência verde; desempate: menos sobreposição; depois canto superior esquerdo mais próximo do cursor
                        key = (round(score, 3), -overlap, -origin_row, -origin_col)
                        if best_key is None or key > best_key:
                            best_key = key
                            chosen = (origin_row, origin_col, h, w)
            if chosen is not None and best_key is not None and best_key[0] <= 0.5:
                # sem nenhuma evidência verde: mantém o prior ancorado na célula do cursor
                w, h = expected.sizes[0]
                chosen = (max(0, min(cursor_row, rows - h)), max(0, min(cursor_col, cols - w)), h, w)
        if chosen is None:
            # classe desconhecida: componente conexo do verde (estrito -> frouxo) contendo o cursor
            for dom_min, frac_min in ((6.0, 0.30), (1.5, 0.08)):
                mask = (dom >= dom_min) & (frac >= frac_min)
                if not (0 <= cursor_row < rows and 0 <= cursor_col < cols) or not mask[cursor_row, cursor_col]:
                    continue
                stack = [(cursor_row, cursor_col)]
                visited = {(cursor_row, cursor_col)}
                cells: list[tuple[int, int]] = []
                while stack:
                    r, c = stack.pop()
                    cells.append((r, c))
                    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < rows and 0 <= nc < cols and mask[nr, nc] and (nr, nc) not in visited:
                            visited.add((nr, nc))
                            stack.append((nr, nc))
                r0 = min(cell[0] for cell in cells)
                c0 = min(cell[1] for cell in cells)
                chosen = (r0, c0, max(cell[0] for cell in cells) - r0 + 1, max(cell[1] for cell in cells) - c0 + 1)
                break
        if chosen is None:
            return None
        r0, c0, h, w = chosen
        image_b64: str | None = None
        x0 = max(0, int(round(calibration.grid_x + c0 * calibration.cell_w)))
        y0 = max(0, int(round(calibration.grid_y + r0 * calibration.cell_h)))
        x1 = min(width_px, int(round(calibration.grid_x + (c0 + w) * calibration.cell_w)))
        y1 = min(height_px, int(round(calibration.grid_y + (r0 + h) * calibration.cell_h)))
        if x1 > x0 and y1 > y0:
            crop = img.crop((x0, y0, x1, y1))
            if max(crop.size) < 110:
                crop = crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            crop.save(buffer, format="JPEG", quality=82)
            image_b64 = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
        try:
            quality = float(frac[r0 : r0 + h, c0 : c0 + w].mean())
        except Exception:  # noqa: BLE001
            quality = 0.0
        return r0, c0, h, w, image_b64, quality

    def _cleanup_session_rows(self) -> list[tuple[int, str]]:
        """Remove duplicatas exatas da sessão (mesmo item/aba/célula) e devolve pendentes para reenfileirar."""
        session_id = self.current_session_id()
        rows = self.db.fetchall("SELECT * FROM session_items WHERE session_id = ? ORDER BY id", (session_id,))
        groups: dict[tuple[Any, ...], list[Any]] = {}
        for row in rows:
            groups.setdefault((row["fingerprint"], row["tab"], row["col"], row["row"]), []).append(row)
        requeue: list[tuple[int, str]] = []
        for group in groups.values():
            if len(group) > 1:
                keep = next((row for row in reversed(group) if row["status"] == "done"), group[-1])
                for row in group:
                    if row["id"] != keep["id"]:
                        self.db.execute("DELETE FROM session_items WHERE id = ?", (row["id"],))
                group = [keep]
            row = group[0]
            if row["status"] in ("pending", "error") and row["raw_text"]:
                self.db.execute("UPDATE session_items SET status = 'pending', error = NULL WHERE id = ?", (row["id"],))
                requeue.append((int(row["id"]), str(row["raw_text"])))
        return requeue

    def _icon_cache(self) -> dict[str, str]:
        raw = self.get_state_value("icon_map_json")
        if not raw:
            return {}
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    def lookup_icon_url(self, name: str | None, base_type: str | None, rarity: str | None = None) -> str | None:
        """Ícone atual (PoE2DB 1.0) por base type/nome; cache persistente no app_state; Scout como fallback."""
        cache = self._icon_cache()
        candidates = [base_type, name] if (rarity or "").lower() != "unique" else [name, base_type]
        keys = [c.strip() for c in candidates if c and c.strip()]
        changed = False
        for key in keys:
            lookup = key.lower()
            if lookup in cache:
                if cache[lookup]:
                    return cache[lookup]
                continue
            slug = re.sub(r"[^A-Za-z0-9]+", "_", key).strip("_")
            icon = ""
            try:
                import urllib.request

                req = urllib.request.Request(
                    f"https://poe2db.tw/us/{slug}",
                    headers={"User-Agent": "Mozilla/5.0 (PoE2-Scorpion-PriceFilterLoot/0.8)"},
                )
                html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", "ignore")
                found = re.findall(r"https://cdn\.poe2db\.tw/image/Art/2DItems/[^\"'\s<>]+?\.(?:webp|png)", html)
                icon = found[0] if found else ""
            except Exception:  # noqa: BLE001
                icon = ""
            cache[lookup] = icon
            changed = True
            if icon:
                break
        if changed:
            try:
                self.set_state_value("icon_map_json", json.dumps(cache, ensure_ascii=False))
            except Exception:  # noqa: BLE001
                pass
        for key in keys:
            cached_icon = cache.get(key.lower())
            if cached_icon:
                return cached_icon
        return self.resolve_icon(name, base_type)

    async def resolve_icon_for_item(self, item_id: int) -> None:
        row = self.db.fetchone(
            "SELECT name, base_type, rarity, icon_url, raw_text FROM session_items WHERE id = ?", (item_id,)
        )
        if row is None:
            return
        base_type = str(row["base_type"] or "")
        if not base_type and str(row["rarity"] or "").lower() != "unique":
            inferred = infer_base_type(row["name"])
            if inferred:
                base_type = inferred
                self.db.execute("UPDATE session_items SET base_type = ? WHERE id = ?", (inferred, item_id))
        cat = catalog_lookup(row["name"], base_type or row["base_type"], row["rarity"], raw_text=row["raw_text"])
        if cat is not None:
            dds = cat[0]
            url = catalog_icon_url(dds)
            if row["icon_url"] != url:
                self.db.execute("UPDATE session_items SET icon_url = ? WHERE id = ?", (url, item_id))
            if dds not in self._icon_tokens:
                try:
                    await asyncio.to_thread(self.fetch_icon_data, dds)
                except Exception:  # noqa: BLE001
                    LOGGER.debug("arte oficial indisponível para %s", dds, exc_info=True)
            return
        if row["icon_url"]:
            return
        fallback_url = await asyncio.to_thread(self.lookup_icon_url, row["name"], row["base_type"], row["rarity"])
        if fallback_url:
            self.db.execute("UPDATE session_items SET icon_url = ? WHERE id = ?", (fallback_url, item_id))

    async def backfill_icons(self) -> None:
        rows = self.db.fetchall(
            "SELECT id FROM session_items WHERE session_id = ? ORDER BY id", (self.current_session_id(),)
        )
        for row in rows:
            try:
                await self.resolve_icon_for_item(int(row["id"]))
            except Exception:  # noqa: BLE001
                continue

    async def icon_backfill_loop(self) -> None:
        while not self._stop.is_set():
            try:
                await self.backfill_icons()
            except Exception:  # noqa: BLE001
                LOGGER.debug("backfill de ícones", exc_info=True)
            await asyncio.sleep(4.0)

    # ------------------------------------------------------------------ captura manual
    def _remove_overlapping_rows(
        self, session_id: int, tab: str, row: int, col: int, height: int, width: int, keep_id: int | None = None
    ) -> None:
        """Remove registros antigos da mesma aba/sessão cuja pegada cruza a do item recém-capturado.

        Itens não podem ocupar as mesmas células na stash; sobreposição indica captura antiga
        (item movido/removido). O registro mais recente vale.
        """
        new_cells = {(row + dr, col + dc) for dr in range(max(1, height)) for dc in range(max(1, width))}
        rows = self.db.fetchall(
            "SELECT id, row, col, width, height FROM session_items WHERE session_id = ? AND tab = ?",
            (session_id, tab),
        )
        removed: list[int] = []
        for other in rows:
            other_id = int(other["id"])
            if keep_id is not None and other_id == keep_id:
                continue
            if other["row"] is None or other["col"] is None:
                continue
            other_cells = {
                (int(other["row"]) + dr, int(other["col"]) + dc)
                for dr in range(max(1, int(other["height"] or 1)))
                for dc in range(max(1, int(other["width"] or 1)))
            }
            if new_cells & other_cells:
                self.db.execute("DELETE FROM session_items WHERE id = ?", (other_id,))
                removed.append(other_id)
        if removed:
            LOGGER.info("captura aba=%s removeu %s registro(s) sobreposto(s): %s", tab, len(removed), removed)

    def set_notice(self, key: str, **params: Any) -> dict[str, Any]:
        """Aviso transitório para o painel (ex.: item copiado com cliente em idioma não-inglês)."""
        notice = {"id": time.time_ns(), "key": key, "params": params, "ts": time.time(), "at": format_dt(utcnow())}
        self.set_state_value("notice_json", json.dumps(notice, ensure_ascii=False))
        return notice

    def notice(self) -> dict[str, Any] | None:
        raw = self.get_state_value("notice_json")
        if not raw:
            return None
        try:
            loaded = json.loads(raw)
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(loaded, dict) or not loaded.get("key"):
            return None
        ts = loaded.get("ts")
        if not isinstance(ts, (int, float)) or time.time() - float(ts) > 120:
            return None
        loaded.setdefault("params", {})
        return loaded

    def capture_text(self, raw_text: str) -> int:
        text = raw_text.replace("\r\n", "\n").strip()
        if not text.startswith(("Item Class:", "Rarity:")):
            lang = localized_item_header_language(text)
            if lang is not None:
                self.set_notice("noticeClientEnglish", lang=lang)
                self._play_alert_sound_safe()
            return 0
        with self._lock:
            session_id = self._ensure_session()
            stash_page = self.get_active_stash()
            tab = str(stash_page)
            col, row = self.cursor_cell(tab)
            width, height = 1, 1
            image_b64: str | None = None
            quality = 0.0
            preview = None
            expected = None
            try:
                preview = parse_clipboard(text)
                expected = expected_sizes_for_item(
                    preview.item_class, preview.base_type, preview.display_name, preview.rarity.value
                )
                if expected is not None and expected.exact and len(expected.sizes) == 1:
                    width, height = expected.sizes[0]
            except Exception:  # noqa: BLE001
                preview = None
            if col is not None and row is not None:
                scan = self.screen_scan(col, row, expected)
                if scan is not None:
                    row, col, height, width, image_b64, quality = scan
            if preview is not None and image_b64:
                # Nossa base própria de imagens: guarda o recorte mais limpo por base type e reutiliza.
                gallery_key = (preview.base_type or preview.name or "").strip().lower()
                if gallery_key:
                    gallery_row = self.db.fetchone(
                        "SELECT image_b64, quality FROM image_gallery WHERE key = ?", (gallery_key,)
                    )
                    if (
                        gallery_row is not None
                        and float(gallery_row["quality"]) >= quality
                        and gallery_row["image_b64"]
                    ):
                        image_b64 = str(gallery_row["image_b64"])
                    else:
                        self.db.execute(
                            "INSERT INTO image_gallery(key, image_b64, quality, updated_at) VALUES (?, ?, ?, ?) "
                            "ON CONFLICT(key) DO UPDATE SET image_b64 = excluded.image_b64, quality = excluded.quality, updated_at = excluded.updated_at",
                            (gallery_key, image_b64, quality, format_dt(utcnow())),
                        )
            fingerprint = fingerprint_of(text)
            existing = self.db.fetchone(
                "SELECT id, status FROM session_items WHERE session_id = ? AND fingerprint = ? AND tab = ? "
                "AND col IS ? AND row IS ? ORDER BY id DESC LIMIT 1",
                (session_id, fingerprint, tab, col, row),
            )
            if col is not None and row is not None:
                self._remove_overlapping_rows(
                    session_id,
                    tab,
                    int(row),
                    int(col),
                    int(height or 1),
                    int(width or 1),
                    int(existing["id"]) if existing is not None else None,
                )
            if existing is not None:
                existing_id = int(existing["id"])
                # Recópia do mesmo item na mesma âncora: atualiza a pegada (ex.: Sceptre 1x3 -> 2x3) sem duplicar linha
                self.db.execute(
                    "UPDATE session_items SET col = ?, row = ?, width = ?, height = ?, image_b64 = COALESCE(?, image_b64) WHERE id = ?",
                    (col, row, width, height, image_b64, existing_id),
                )
                if preview is not None:
                    self.apply_catalog_icon_url(
                        existing_id, preview.display_name, preview.base_type, preview.rarity.value, text
                    )
                if existing["status"] in ("pending", "error"):
                    self.update_item(existing_id, status="pending", error=None)
                    self._pricer.enqueue(existing_id, text)
                return existing_id
            now = format_dt(utcnow())
            cursor = self.db.execute(
                """
                INSERT INTO session_items(
                    session_id, tab, tab_index, col, row, width, height, fingerprint, raw_text,
                    name, base_type, rarity, family, item_class, ilvl, status, image_b64, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)
                """,
                (
                    session_id,
                    tab,
                    stash_page,
                    col,
                    row,
                    width,
                    height,
                    fingerprint,
                    text,
                    preview.display_name if preview else None,
                    preview.base_type if preview else None,
                    preview.rarity.value if preview else None,
                    preview.family.value if preview else None,
                    preview.item_class if preview else None,
                    preview.item_level if preview else None,
                    image_b64,
                    now,
                    now,
                ),
            )
            item_id = int(cursor.lastrowid or 0)
            if preview is not None:
                self.apply_catalog_icon_url(
                    item_id, preview.display_name, preview.base_type, preview.rarity.value, text
                )
        LOGGER.info(
            "captura aba=%s (%s,%s) %sx%s item=%s id=%s",
            tab,
            col,
            row,
            width,
            height,
            preview.display_name if preview else "?",
            item_id,
        )
        self._pricer.enqueue(item_id, text)
        return item_id

    def update_item(self, item_id: int, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = format_dt(utcnow())
        columns = ", ".join(f"{key} = ?" for key in fields)
        self.db.execute(f"UPDATE session_items SET {columns} WHERE id = ?", (*fields.values(), item_id))

    def find_cached_valuation(self, fingerprint: str, exclude_id: int) -> str | None:
        # Reaproveita apenas valuations da MESMA sessão (mesmo câmbio/mercado da captura).
        # Entre sessões o item é recalculado para não reaproveitar preço antigo indefinidamente.
        rows = self.db.fetchall(
            "SELECT si.valuation_json FROM session_items si LEFT JOIN sessions s ON s.id = si.session_id "
            "WHERE si.fingerprint = ? AND si.id <> ? AND si.status = 'done' "
            "AND si.session_id = ? AND si.valuation_json IS NOT NULL AND (s.league = ? OR s.league IS NULL) "
            "ORDER BY si.id DESC LIMIT 50",
            (fingerprint, exclude_id, self.current_session_id(), self.current_league()),
        )
        for row in rows:
            raw = row["valuation_json"]
            if not raw:
                continue
            try:
                data = json.loads(raw)
            except (TypeError, ValueError):
                continue
            if str((data.get("details") or {}).get("pricing_version") or "") == PRICING_MODEL_VERSION:
                return str(raw)
        return None

    # ------------------------------------------------------------------ pódio histórico (por liga, não reseta)
    def _seed_podium_history(self) -> None:
        """Popula o pódio histórico a partir das sessões já existentes (apenas na primeira vez)."""
        try:
            row = self.db.fetchone("SELECT COUNT(*) AS n FROM podium_history")
            if row is not None and int(row["n"]) > 0:
                return
            self.db.execute(
                "INSERT OR IGNORE INTO podium_history(league, fingerprint, name, base_type, rarity, tier, estimated_ex, "
                "suggested_text, icon_url, session_id, tab, col, row, width, height, raw_text, recorded_at) "
                "SELECT s.league, si.fingerprint, si.name, si.base_type, si.rarity, si.tier, si.estimated_ex, "
                "si.suggested_text, si.icon_url, si.session_id, si.tab, si.col, si.row, si.width, si.height, si.raw_text, "
                "COALESCE(si.updated_at, si.created_at) "
                "FROM session_items si JOIN sessions s ON s.id = si.session_id "
                "WHERE si.status = 'done' AND si.estimated_ex IS NOT NULL "
                "AND COALESCE(si.tier, '') NOT IN ('', 'unknown') "
                "AND COALESCE(si.fingerprint, '') <> '' "
                "AND (CASE WHEN json_valid(si.valuation_json) "
                "THEN json_extract(si.valuation_json, '$.details.pricing_version') ELSE NULL END) = ? "
                "ORDER BY si.estimated_ex DESC, si.id DESC",
                (PRICING_MODEL_VERSION,),
            )
        except Exception:  # noqa: BLE001 - pódio histórico é opcional
            LOGGER.debug("não foi possível semear o pódio histórico", exc_info=True)

    def record_podium_entry(self, item_id: int) -> str | None:
        """Registra/atualiza o item no pódio histórico da liga.

        Retorna `"champion"` se o item virou novo Top 1, `"rank"` se entrou/subiu para 2º/3º,
        ou `None` quando o pódio não mudou (usado para os sons de ranking).
        """
        row = self.db.fetchone(
            "SELECT fingerprint, name, base_type, rarity, tier, estimated_ex, suggested_text, icon_url, "
            "session_id, tab, col, row, width, height, raw_text FROM session_items WHERE id = ?",
            (item_id,),
        )
        if row is None or row["estimated_ex"] is None or not row["fingerprint"]:
            return None
        if str(row["tier"] or "") in ("", "unknown"):
            return None
        league = self.current_league()
        old_rows = self.db.fetchall(
            "SELECT fingerprint FROM podium_history WHERE league = ? "
            "ORDER BY estimated_ex DESC, recorded_at DESC LIMIT 3",
            (league,),
        )
        old_top = [str(r["fingerprint"]) for r in old_rows]
        self.db.execute(
            "INSERT INTO podium_history(league, fingerprint, name, base_type, rarity, tier, estimated_ex, "
            "suggested_text, icon_url, session_id, tab, col, row, width, height, raw_text, recorded_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(league, fingerprint) DO UPDATE SET name=excluded.name, base_type=excluded.base_type, "
            "rarity=excluded.rarity, tier=excluded.tier, estimated_ex=excluded.estimated_ex, "
            "suggested_text=excluded.suggested_text, icon_url=COALESCE(excluded.icon_url, podium_history.icon_url), "
            "session_id=excluded.session_id, tab=excluded.tab, col=excluded.col, row=excluded.row, "
            "width=excluded.width, height=excluded.height, raw_text=excluded.raw_text, recorded_at=excluded.recorded_at "
            "WHERE excluded.estimated_ex > podium_history.estimated_ex",
            (
                league,
                str(row["fingerprint"]),
                row["name"],
                row["base_type"],
                row["rarity"],
                row["tier"],
                row["estimated_ex"],
                row["suggested_text"],
                row["icon_url"],
                row["session_id"],
                row["tab"],
                row["col"],
                row["row"],
                row["width"],
                row["height"],
                row["raw_text"],
                format_dt(utcnow()),
            ),
        )
        new_rows = self.db.fetchall(
            "SELECT fingerprint FROM podium_history WHERE league = ? "
            "ORDER BY estimated_ex DESC, recorded_at DESC LIMIT 3",
            (league,),
        )
        new_top = [str(r["fingerprint"]) for r in new_rows]
        fp = str(row["fingerprint"])
        if fp not in new_top:
            return None
        new_rank = new_top.index(fp)
        old_rank = old_top.index(fp) if fp in old_top else None
        if new_rank == 0 and old_rank != 0:
            return "champion"
        if new_rank in (1, 2) and new_rank != old_rank:
            return "rank"
        return None

    def podium_history_top(self, league: str | None = None, limit: int = 3) -> list[dict[str, Any]]:
        target = league or self.current_league()
        rows = self.db.fetchall(
            "SELECT * FROM podium_history WHERE league = ? ORDER BY estimated_ex DESC, recorded_at DESC LIMIT ?",
            (target, limit),
        )
        out: list[dict[str, Any]] = []
        for row in rows:
            data = dict(row)
            item: dict[str, Any] = {
                "id": str(data.get("fingerprint") or ""),
                "name": data.get("name"),
                "base_type": data.get("base_type"),
                "rarity": data.get("rarity"),
                "tier": data.get("tier") or "unknown",
                "status": "done",
                "estimated_ex": data.get("estimated_ex"),
                "suggested_text": data.get("suggested_text"),
                "icon_url": data.get("icon_url"),
                "image_b64": None,
                "raw_text": data.get("raw_text"),
            }
            icon_url, icon_src = self.state_icon(item)
            item["icon_url"] = icon_url
            item["icon_src"] = icon_src
            out.append(item)
        return out

    def save_valuation(self, item_id: int, valuation: Valuation, snapshot: Any, item: ParsedItem | None = None) -> None:
        chaos_rate = snapshot.rates.get("chaos") if snapshot is not None else None
        est_ex = valuation.estimated_ex
        est_chaos = est_ex / chaos_rate if (est_ex is not None and chaos_rate and chaos_rate > 0) else None
        fields: dict[str, Any] = dict(
            status="done",
            tier=valuation.tier.value,
            estimated_ex=est_ex,
            estimated_div=valuation.estimated_div,
            estimated_chaos=est_chaos,
            suggested_text=valuation.suggested_text,
            suggested_amount=valuation.suggested_amount,
            suggested_currency=valuation.suggested_currency,
            confidence=valuation.confidence.value,
            low_ex=valuation.low_ex,
            high_ex=valuation.high_ex,
            trade_url=valuation.trade_url,
            reason=valuation.reason,
            valuation_json=valuation.model_dump_json(),
            error=None,
        )
        if item is not None:
            fields.update(
                name=item.display_name,
                base_type=item.base_type,
                rarity=item.rarity.value,
                family=item.family.value,
                item_class=item.item_class,
                ilvl=item.item_level,
            )
        previous = self.db.fetchone("SELECT status, tier, session_id FROM session_items WHERE id = ?", (item_id,))
        if previous is None:
            return  # item foi limpo da sessão enquanto ainda estava na fila
        self.update_item(item_id, **fields)
        tier = str(fields.get("tier") or "")
        newly_done = previous["status"] != "done"
        tier_played = False
        if newly_done and tier in ("medium", "high"):
            try:
                tier_played = self.play_tier_sound(tier)
            except Exception:  # noqa: BLE001
                LOGGER.debug("falha ao tocar alerta sonoro", exc_info=True)
        rank_event: str | None = None
        if tier in ("junk", "medium", "high") and est_ex is not None:
            try:
                rank_event = self.record_podium_entry(item_id)
            except Exception:  # noqa: BLE001
                LOGGER.debug("falha ao registrar pódio histórico", exc_info=True)
        # "análises concluídas": o último item que estava pendente na sessão acabou de ser analisado
        complete_event = False
        if previous is not None and previous["status"] == "pending":
            sid = previous["session_id"] if previous["session_id"] is not None else self.current_session_id()
            left = self.db.fetchone(
                "SELECT COUNT(*) AS n FROM session_items WHERE session_id = ? AND status = 'pending'",
                (sid,),
            )
            complete_event = left is not None and int(left["n"]) == 0
        # sequencia os sons sem cortar um ao outro: faixa -> ranking -> análises concluídas
        delay = 0.0
        if tier_played:
            delay = sound_duration(self._tier_sound_kind(tier)) + 0.18
        if rank_event and self._ranking_sound_enabled(rank_event):
            if delay > 0:
                timer = threading.Timer(delay, lambda ev=rank_event: self._play_ranking_sound_safe(str(ev)))
                timer.daemon = True
                timer.start()
            else:
                self._play_ranking_sound_safe(rank_event)
            delay += sound_duration(self._ranking_sound_kind(rank_event)) + 0.15
        if complete_event and self.settings().get("sound_complete", True):
            if delay > 0:
                timer = threading.Timer(delay, self._play_complete_sound_safe)
                timer.daemon = True
                timer.start()
            else:
                self._play_complete_sound_safe()

    # ------------------------------------------------------------------ relatório / estado
    def current_session_id(self) -> int:
        return self._ensure_session()

    def _items(self, session_id: int) -> list[dict[str, Any]]:
        rows = self.db.fetchall("SELECT * FROM session_items WHERE session_id = ? ORDER BY id", (session_id,))
        return [dict(row) for row in rows]

    def report_markdown(self) -> str:
        session_id = self.current_session_id()
        items = self._items(session_id)
        snapshot = self.rates()
        done = [item for item in items if item["status"] == "done" and item["estimated_ex"] is not None]
        unknown_items = [
            item
            for item in items
            if item["status"] == "done" and (item["tier"] == "unknown" or item["estimated_ex"] is None)
        ]
        pending_items = [item for item in items if item["status"] != "done"]
        total_ex = sum(float(item["estimated_ex"]) for item in done)
        triplet = (
            currency_triplet(total_ex, snapshot)
            if snapshot is not None
            else {"exalted": total_ex, "chaos": 0.0, "divine": 0.0}
        )
        lang = self.language()
        ex_text = f"{triplet['exalted']:,.2f}"
        chaos_text = f"{triplet['chaos']:,.2f}"
        div_text = f"{triplet['divine']:,.2f}"

        def tr(key: str, **values: object) -> str:
            return ui_text(lang, key, **values)

        lines = [
            f"# {tr('report_title')}",
            "",
            tr(
                "report_meta",
                league=self.current_league(),
                when=datetime.now(UTC).strftime("%d/%m/%Y %H:%M UTC"),
            ),
            "",
            f"## {tr('report_summary')}",
            f"- {tr('report_total', ex=ex_text, chaos=chaos_text, div=div_text)}",
            f"- {tr('report_counted', total=len(items), priced=len(done), unknown=len(unknown_items), pending=len(pending_items))}",
            "",
        ]
        for tier, title_key in (
            ("junk", "report_tier_junk"),
            ("medium", "report_tier_medium"),
            ("high", "report_tier_high"),
        ):
            group = sorted([i for i in done if i["tier"] == tier], key=lambda i: -(i["estimated_ex"] or 0))
            lines += [
                f"## {tr(title_key)} ({len(group)})",
                "",
                tr("report_table_head"),
                "|---|---|---|---|---|---|---|---|",
            ]
            for i in group:
                if i["col"] is not None:
                    cell = f"{tr('report_tab', tab=i['tab'])} ({i['col']},{i['row']})"
                else:
                    cell = tr("report_tab", tab=i["tab"])
                spread = (
                    f"{i['low_ex']:,.2f}–{i['high_ex']:,.2f} Ex"
                    if i["low_ex"] is not None and i["high_ex"] is not None
                    else "—"
                )
                lines.append(
                    f"| {i['name'] or '?'} | {i['base_type'] or ''} | {i['width']}x{i['height']} | {cell} | **{i['suggested_text'] or '—'}** | {spread} | {i['confidence'] or '—'} | {i['trade_url'] or ''} |"
                )
            if not group:
                lines.append("| — | — | — | — | — | — | — | — |")
            lines.append("")
        if unknown_items:
            lines += [f"## {tr('report_no_price')}", ""]
            for i in unknown_items:
                lines.append(
                    f"- **{i['name'] or '?'}** ({i['base_type'] or ''}) — {i['reason'] or tr('report_no_price_default')}"
                )
            lines.append("")
        if pending_items:
            lines += [f"## {tr('report_pending')}", ""]
            for i in pending_items:
                lines.append(f"- **{i['name'] or 'item'}** - {i['status']}: {i['error'] or ''}")
            lines.append("")
        return "\n".join(lines)

    def _state_item(self, item: dict[str, Any]) -> dict[str, Any]:
        payload = {
            key: item[key]
            for key in (
                "id",
                "tab",
                "col",
                "row",
                "width",
                "height",
                "name",
                "base_type",
                "rarity",
                "family",
                "item_class",
                "ilvl",
                "status",
                "tier",
                "estimated_ex",
                "estimated_div",
                "estimated_chaos",
                "suggested_text",
                "confidence",
                "low_ex",
                "high_ex",
                "trade_url",
                "reason",
                "error",
                "image_b64",
            )
        }
        icon_url, icon_src = self.state_icon(item)
        payload["icon_url"] = icon_url
        payload["icon_src"] = icon_src
        return payload

    def get_state(self) -> dict[str, Any]:
        session_id = self.current_session_id()
        items = self._items(session_id)
        snapshot = self.rates()
        session_row = self.db.fetchone("SELECT started_at FROM sessions WHERE id = ?", (session_id,))
        done = [i for i in items if i["status"] == "done" and i["estimated_ex"] is not None]
        unknown_items = [
            i for i in items if i["status"] == "done" and (i["tier"] == "unknown" or i["estimated_ex"] is None)
        ]
        total_ex = sum(float(i["estimated_ex"]) for i in done)
        rates = {
            "exalted": 1.0,
            "chaos": snapshot.rates.get("chaos") if snapshot else None,
            "divine": snapshot.divine_rate if snapshot else None,
        }
        triplet = (
            currency_triplet(total_ex, snapshot)
            if snapshot is not None
            else {"exalted": total_ex, "chaos": 0.0, "divine": 0.0}
        )
        return {
            "app": "ScorpioN Price Filter Loot",
            "version": __version__,
            "league": self.current_league(),
            "leagues": self.available_leagues(),
            "active_stash": self.get_active_stash(),
            "stashes": self.stashes(session_id),
            "session_started_at": str(session_row["started_at"]) if session_row is not None else "",
            "settings": self.settings(),
            "support": self.support_links(),
            "support_bitcoin": self.bitcoin_address(),
            "support_pix": self.pix_key(),
            "update": self.update_state(),
            "whats_new": self.whats_new_state(),
            "calibration": self.calibration_state(),
            "notice": self.notice(),
            "history": self.podium_history_top(),
            "session_id": session_id,
            "rates": rates,
            "rates_auto": self.rates_auto_state(),
            "totals": {"exalted": triplet["exalted"], "chaos": triplet["chaos"], "divine": triplet["divine"]},
            "counts": {
                "items": len(items),
                "done": len(done) + len(unknown_items),
                "junk": sum(1 for i in done if i["tier"] == "junk"),
                "medium": sum(1 for i in done if i["tier"] == "medium"),
                "high": sum(1 for i in done if i["tier"] == "high"),
                "unknown": len(unknown_items),
                "pending": sum(1 for i in items if i["status"] == "pending"),
                "error": sum(1 for i in items if i["status"] == "error"),
            },
            "thresholds": {
                "junk_below_exalted": self.cfg.pricing.junk_below_exalted,
                "high_from_divine": self.cfg.pricing.high_from_divine,
            },
            "rate_limit_wait": (
                round(max(self.limiter.penalty_remaining("search"), self.limiter.penalty_remaining("fetch")), 1)
                if self.limiter is not None
                else 0
            ),
            "items": [self._state_item(item) for item in reversed(items)],
        }

    # ------------------------------------------------------------------ ciclo de vida
    def _pending_watchdog(self) -> None:
        while not self._stop.wait(10.0):
            try:
                rows = self.db.fetchall(
                    "SELECT id, raw_text FROM session_items WHERE session_id = ? AND status = 'pending' ORDER BY id",
                    (self.current_session_id(),),
                )
                for row in rows:
                    self._pricer.enqueue(int(row["id"]), str(row["raw_text"]))
            except Exception:  # noqa: BLE001
                LOGGER.debug("watchdog de pendentes", exc_info=True)

    def start(self, *, background: bool = True, process_pending: bool = True) -> None:
        """Inicia threads de fundo; `background=False` (headless/testes) nao inicia pricer/watchdogs."""
        self._started = True
        if not background:
            return
        self._pricer.start()
        if process_pending:
            for item_id, raw_text in self._pending_on_start:
                self._pricer.enqueue(item_id, raw_text)
            threading.Thread(target=self._pending_watchdog, daemon=True, name="pending-watchdog").start()
        threading.Thread(target=self._rates_auto_loop, daemon=True, name="rates-auto").start()
        threading.Thread(target=self._update_auto_loop, daemon=True, name="update-auto").start()

    def shutdown(self) -> None:
        with self._shutdown_lock:
            if self._shutdown_done:
                return
            self._shutdown_done = True
        self._stop.set()
        self._pricer.stop()
        if self._server is not None:
            try:
                self._server.shutdown()
            except Exception:  # noqa: BLE001
                pass
        try:
            ScanSessionRepository(self.db).finish(self.current_session_id(), "completed", notes="aplicativo encerrado")
        except Exception:  # noqa: BLE001
            pass


class ClipboardWatcher(threading.Thread):
    """Observa o clipboard: lê UMA vez por Ctrl+Alt+C manual. Não envia nenhum input ao jogo."""

    def __init__(self, app: AppState) -> None:
        super().__init__(daemon=True, name="clipboard-watcher")
        self.app = app
        self._last_text_fp = ""

    def run(self) -> None:
        try:
            last_sequence = get_clipboard_sequence()
        except Exception:  # noqa: BLE001
            last_sequence = 0
        while not self.app._stop.is_set():
            try:
                sequence = get_clipboard_sequence()
                if sequence != last_sequence:
                    last_sequence = sequence
                    text = get_clipboard_text().strip()
                    if text and looks_like_item_text(text):
                        self.app.capture_text(text)
            except Exception:  # noqa: BLE001
                LOGGER.exception("erro ao capturar item do clipboard")
            time.sleep(0.12)


class Handler(BaseHTTPRequestHandler):
    app: AppState

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _bound_port(self) -> int:
        try:
            address = getattr(self.server, "server_address", None)
            if isinstance(address, tuple) and len(address) > 1:
                return int(address[1])
        except Exception:  # noqa: BLE001
            pass
        return int(self.app.port)

    def _host_allowed(self) -> bool:
        """Aceita apenas Host local (127.0.0.1/localhost/[::1] na porta do servidor) - bloqueia DNS rebinding."""
        host = (self.headers.get("Host") or "").strip().lower()
        port = self._bound_port()
        return host in {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}

    def _origin_allowed(self) -> bool:
        """Em POSTs, bloqueia chamadas cross-site (CSRF de páginas abertas no navegador do usuário)."""
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return False
        origin = (self.headers.get("Origin") or "").strip().lower().rstrip("/")
        if not origin:
            return True
        port = self._bound_port()
        return origin in {f"http://127.0.0.1:{port}", f"http://localhost:{port}", f"http://[::1]:{port}"}

    def _json(self, payload: dict[str, Any], status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _file(self, path: Path, content_type: str) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_allowed():
            self._json({"error": "host não permitido"}, status=403)
            return
        route = urlparse(self.path).path
        if route == "/api/state":
            self._json(self.app.get_state())
            return
        if route.startswith("/api/icon/"):
            token = route.rsplit("/", 1)[-1]
            data_url = self.app.icon_data_url(token)
            if not data_url or "," not in data_url:
                self.send_error(404)
                return
            header, encoded = data_url.split(",", 1)
            try:
                data = base64.b64decode(encoded)
            except Exception:  # noqa: BLE001
                self.send_error(404)
                return
            content_type = header[5:].split(";", 1)[0] if header.startswith("data:") else "image/webp"
            self.send_response(200)
            self.send_header("Content-Type", content_type or "image/webp")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(data)
            return
        if route == "/api/report.md":
            data = self.app.report_markdown().encode("utf-8")
            stamp = datetime.now().strftime("%Y%m%d-%H%M")
            filename = f"relatorio-poe2-{stamp}.md"
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/index.html": ("index.html", "text/html; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/app.js": ("app.js", "application/javascript; charset=utf-8"),
            "/i18n.js": ("i18n.js", "application/javascript; charset=utf-8"),
            "/assets/bg.jpg": ("assets/bg.jpg", "image/jpeg"),
            "/assets/logo.jpg": ("assets/logo.jpg", "image/jpeg"),
            "/assets/logo_scorpion.png": ("assets/logo_scorpion.png", "image/png"),
            "/assets/icon.png": ("assets/icon.png", "image/png"),
            "/assets/currency/exalted.png": ("assets/currency/exalted.png", "image/png"),
            "/assets/currency/chaos.png": ("assets/currency/chaos.png", "image/png"),
            "/assets/currency/divine.png": ("assets/currency/divine.png", "image/png"),
            "/favicon.ico": ("assets/icon.png", "image/png"),
        }
        if route in files:
            name, ctype = files[route]
            self._file(STATIC_DIR / name, ctype)
            return
        self.send_error(404)

    def do_POST(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        if not self._host_allowed() or not self._origin_allowed():
            self._json({"error": "origem não permitida"}, status=403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = json.loads(self.rfile.read(length) or b"{}")
            if route == "/api/stash/select":
                self.app.set_active_stash(int(body.get("page", 1)))
            elif route == "/api/stash/add":
                self.app.add_stash()
            elif route == "/api/stash/clear":
                deleted = self.app.clear_stash()
                state = self.app.get_state()
                state["stash_cleared"] = deleted
                self._json(state)
                return
            elif route == "/api/session/new":
                self.app.new_session()
            elif route == "/api/settings":
                self.app.update_settings(body if isinstance(body, dict) else {})
            elif route == "/api/rates/refresh":
                ok = self.app.refresh_rates_sync()
                state = self.app.get_state()
                state["rates_refreshed"] = ok
                self._json(state)
                return
            elif route == "/api/sound/test":
                if self.app.muted:
                    self._json({"ok": False})
                    return
                kind = normalize_sound_kind(str(body.get("kind") or DEFAULT_MEDIUM_KIND), DEFAULT_MEDIUM_KIND)
                volume = body.get("volume")
                if isinstance(volume, (int, float)):
                    ok = play_sound(
                        kind,
                        max(0.0, min(1.0, float(volume))),
                        self.app.base_dir / "data" / "sounds",
                    )
                else:
                    ok = self.app.test_sound(kind)
                self._json({"ok": ok})
                return
            elif route == "/api/calibration":
                if not isinstance(body, dict):
                    raise ValueError("corpo inválido")
                profile = self.app.save_calibration_profile(body)
                state = self.app.get_state()
                state["calibration_saved"] = profile
                self._json(state)
                return
            elif route == "/api/update/check":
                self.app.start_update_check(force=True)
            elif route == "/api/update/install":
                self.app.start_update_install()
            elif route == "/api/update/dismiss":
                self.app.dismiss_update()
            elif route == "/api/whats-new/ack":
                self.app.ack_whats_new()
            else:
                self._json({"error": "rota desconhecida"}, status=404)
                return
        except Exception as exc:  # noqa: BLE001
            self._json({"error": str(exc)}, status=400)
            return
        self._json(self.app.get_state())


def serve_http(app: AppState, port: int) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    app._server = server
    thread = threading.Thread(target=server.serve_forever, daemon=True, name="http")
    thread.start()
    return server


def run_tray(app: AppState, url: str) -> None:
    import pystray
    from PIL import Image

    icon_path = STATIC_DIR / "assets" / "icon.png"
    image = (
        Image.open(icon_path).convert("RGBA") if icon_path.exists() else Image.new("RGBA", (64, 64), (24, 18, 8, 255))
    )

    def open_panel(icon: Any = None, item: Any = None) -> None:
        window = getattr(app, "_webview_window", None)
        if window is not None:
            try:
                window.show()
                window.restore()
                return
            except Exception:  # noqa: BLE001
                pass
        webbrowser.open(url)

    def new_session(icon: Any, item: Any) -> None:
        app.new_session()

    def open_support(icon: Any, item: Any) -> None:
        links = app.support_links()
        if links:
            webbrowser.open(links[0]["url"])
        else:
            open_panel()

    def quit_app(icon: Any, item: Any) -> None:
        LOGGER.info("saida solicitada pela bandeja (pid=%s)", os.getpid())
        app.shutdown()
        icon.stop()
        _force_exit(0)

    def build_menu() -> Any:
        lang = app.language()
        entries: list[Any] = [
            pystray.MenuItem(ui_text(lang, "tray_open"), open_panel, default=True),
            pystray.MenuItem(ui_text(lang, "tray_new_session"), new_session),
        ]
        if app.support_links() or app.bitcoin_address() or app.pix_key():
            entries.append(pystray.MenuItem(ui_text(lang, "tray_support"), open_support))
        entries.extend(
            [
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(ui_text(lang, "tray_quit"), quit_app),
            ]
        )
        return pystray.Menu(*entries)

    icon = pystray.Icon("poe2loot", image, ui_text(app.language(), "tray_title"), build_menu())

    def rebuild_menu() -> None:
        icon.menu = build_menu()
        icon.update_menu()

    def notify_update(title: str, message: str) -> None:
        try:
            icon.notify(message, title)
        except Exception:  # noqa: BLE001
            LOGGER.debug("notificação da bandeja indisponível", exc_info=True)

    app._tray_rebuild = rebuild_menu
    app._tray_notify = notify_update
    LOGGER.info("bandeja iniciada (pid=%s)", os.getpid())
    icon.run()


def _tray_worker(app: AppState, url: str) -> None:
    try:
        run_tray(app, url)
    except Exception:  # noqa: BLE001
        LOGGER.exception("bandeja indisponivel; encerrando sem interface")


def _start_tray_background(app: AppState, url: str) -> threading.Thread:
    thread = threading.Thread(target=_tray_worker, args=(app, url), daemon=True, name="tray")
    thread.start()
    return thread


def _force_exit(code: int = 0) -> None:
    """Encerra o processo imediatamente (nao deixa threads do pythonnet/WebView2 segurarem o processo)."""
    try:
        logging.shutdown()
    except Exception:  # noqa: BLE001
        pass
    os._exit(code)


def _start_parent_watchdog(app: AppState) -> threading.Thread | None:
    """No executavel PyInstaller onefile, encerra o filho se o bootloader pai for morto (ex.: Gerenciador de Tarefas)."""
    if not FROZEN or sys.platform != "win32":
        return None
    parent_pid = os.getppid()
    if parent_pid <= 0 or parent_pid == os.getpid():
        return None

    def watch() -> None:
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            kernel32.WaitForSingleObject.restype = wintypes.DWORD
            kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            process_synchronize = 0x00100000
            handle = kernel32.OpenProcess(process_synchronize, False, parent_pid)
            if not handle:
                LOGGER.debug("watchdog do pai: OpenProcess(%s) falhou", parent_pid)
                return
            try:
                while not app._stop.is_set():
                    result = kernel32.WaitForSingleObject(handle, 1000)
                    if result == 0:
                        LOGGER.warning(
                            "processo pai (pid=%s) encerrado; finalizando app filho (pid=%s)", parent_pid, os.getpid()
                        )
                        app.shutdown()
                        _force_exit(0)
                        return
                    if result == 0xFFFFFFFF:
                        LOGGER.debug("watchdog do pai: WaitForSingleObject falhou")
                        return
            finally:
                kernel32.CloseHandle(handle)
        except Exception:  # noqa: BLE001
            LOGGER.debug("watchdog do processo pai indisponivel", exc_info=True)

    thread = threading.Thread(target=watch, daemon=True, name="parent-watchdog")
    thread.start()
    return thread


def run_native(app: AppState, url: str) -> None:
    """Janela nativa do Windows via WebView2 (pywebview), sem aba de navegador nem barra de endereco."""
    import webview

    # sem isso o pywebview cancela silenciosamente downloads (ex.: botão "Baixar relatório .md")
    webview.settings["ALLOW_DOWNLOADS"] = True
    window = webview.create_window(
        "ScorpioN PoE 2 Price Filter Loot",
        url,
        width=1280,
        height=900,
        min_size=(960, 640),
        background_color="#0A0714",
        text_select=True,
    )
    if window is None:
        raise RuntimeError("WebView2 indisponível")
    app._webview_window = window

    def on_closed() -> None:
        LOGGER.info("janela nativa fechada; encerrando processo (pid=%s)", os.getpid())
        try:
            app.shutdown()
        finally:
            _force_exit(0)

    try:
        window.events.closed += on_closed
    except Exception:  # noqa: BLE001
        pass
    icon_file = STATIC_DIR / "assets" / "icon.ico"
    webview.start(gui="edgechromium", icon=str(icon_file) if icon_file.exists() else None)


def find_config_path(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    candidates = [APP_DIR / "config.yaml", Path.cwd() / "config.yaml", RES_DIR / "config.yaml"]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return Path("config.yaml")


_INSTANCE_MUTEX_NAME = "Local\\ScorpioNPriceFilterLoot"
_MUTEX_UNAVAILABLE = object()


class _InstanceLock:
    """Guarda o arquivo travado (data/app.lock) e o mutex global por sessao do Windows."""

    def __init__(self, file_handle: Any, mutex_handle: Any | None = None) -> None:
        self._file_handle = file_handle
        self._mutex_handle = mutex_handle

    def close(self) -> None:
        if self._mutex_handle is not None:
            try:
                import ctypes

                ctypes.windll.kernel32.CloseHandle(self._mutex_handle)
            except Exception:  # noqa: BLE001
                pass
            self._mutex_handle = None
        if self._file_handle is not None:
            try:
                self._file_handle.close()
            except Exception:  # noqa: BLE001
                pass
            self._file_handle = None


def _acquire_instance_mutex() -> Any:
    """Mutex nomeado por usuario: impede uma segunda copia (outra pasta/exe de teste) rodando invisivel."""
    if sys.platform != "win32":
        return _MUTEX_UNAVAILABLE
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.CreateMutexW(None, False, _INSTANCE_MUTEX_NAME)
        if not handle:
            return _MUTEX_UNAVAILABLE
        if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return None
        return handle
    except Exception:  # noqa: BLE001
        LOGGER.debug("mutex global de instancia indisponivel", exc_info=True)
        return _MUTEX_UNAVAILABLE


def _acquire_single_instance_lock() -> _InstanceLock | None:
    """Trava de instancia unica: arquivo em data/app.lock + mutex nomeado do Windows (qualquer pasta)."""
    handle = None
    try:
        import msvcrt

        lock_dir = APP_DIR / "data"
        lock_dir.mkdir(parents=True, exist_ok=True)
        handle = open(lock_dir / "app.lock", "a+b")
        handle.seek(0)
        if handle.read(1) == b"":
            handle.write(b"lock")
            handle.flush()
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except Exception:  # noqa: BLE001
        if handle is not None:
            try:
                handle.close()
            except Exception:  # noqa: BLE001
                pass
        return None
    mutex = _acquire_instance_mutex()
    if mutex is None:
        try:
            handle.close()
        except Exception:  # noqa: BLE001
            pass
        return None
    return _InstanceLock(handle, None if mutex is _MUTEX_UNAVAILABLE else mutex)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ScorpioN Price Filter Loot - PoE 2 (100% manual, passivo)")
    parser.add_argument("--config", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--browser", action="store_true", help="abre no navegador em vez da janela nativa WebView2")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="servidor local de testes: sem janela/bandeja, clipboard, sons ou processamento automatico",
    )
    args = parser.parse_args(argv)

    config_path = find_config_path(args.config)
    cfg = load_config(config_path)
    instance_lock = _acquire_single_instance_lock()
    if instance_lock is None:
        if not args.headless and not args.no_browser:
            webbrowser.open(f"http://127.0.0.1:{args.port or cfg.web.port}/")
        elif args.headless:
            print("ScorpioN Price Filter Loot ja esta em execucao.", file=sys.stderr)
        return 0
    log_dir = APP_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, cfg.logging.level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[logging.FileHandler(log_dir / "app.log", encoding="utf-8"), logging.StreamHandler()],
    )
    app = AppState(cfg, muted=args.headless)
    if args.port:
        app.port = args.port
    serve_http(app, app.port)
    url = f"http://127.0.0.1:{app.port}/"
    LOGGER.info(
        "iniciando v%s pid=%s ppid=%s headless=%s args=%s",
        __version__,
        os.getpid(),
        os.getppid(),
        args.headless,
        sys.argv[1:],
    )
    _start_parent_watchdog(app)
    if args.headless:
        app.start(background=False)
        LOGGER.info(
            "Painel de testes em %s - modo headless: sem clipboard, sem sons, sem processamento automatico.", url
        )
    else:
        app.start(background=True, process_pending=True)
        ClipboardWatcher(app).start()
        LOGGER.info("Painel em %s — modo Manual (passivo). Ctrl+Alt+C copia o item sob o cursor.", url)
    use_native = False
    if not args.headless and not args.browser:
        try:
            import webview  # noqa: F401

            use_native = True
        except Exception:  # noqa: BLE001
            use_native = False
    try:
        if args.headless:
            while not app._stop.wait(1.0):
                pass
        elif use_native:
            tray_thread = _start_tray_background(app, url)
            try:
                run_native(app, url)
                LOGGER.info("janela nativa encerrada")
            except Exception:  # noqa: BLE001
                LOGGER.exception("WebView2 indisponivel; abrindo no navegador (com bandeja)")
                if not args.no_browser:
                    webbrowser.open(url)
                # sem loop invisivel: permanece apenas enquanto a bandeja existir; se ela falhar, encerra
                tray_thread.join()
        else:
            if not args.no_browser:
                threading.Timer(0.8, lambda: webbrowser.open(url)).start()
            try:
                run_tray(app, url)
                LOGGER.info("bandeja encerrada")
            except Exception:  # noqa: BLE001
                LOGGER.exception("bandeja indisponivel; encerrando")
    except KeyboardInterrupt:
        LOGGER.info("interrompido por teclado")
    finally:
        app.shutdown()
    if not args.headless:
        LOGGER.info("finalizando processo pid=%s", os.getpid())
        _force_exit(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

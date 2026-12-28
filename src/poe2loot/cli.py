"""CLI do ScorpioN Price Filter Loot - PoE 2 (Typer + Rich)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

import typer
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from poe2loot import __version__
from poe2loot.config import AppConfig, ConfigError, load_config
from poe2loot.logging_setup import setup_logging
from poe2loot.market.http import MarketError, RateLimitedHttp
from poe2loot.market.rate_limit import RateLimiter
from poe2loot.market.scout import ScoutClient
from poe2loot.market.trade2 import Trade2Client
from poe2loot.models.item import ParsedItem
from poe2loot.models.valuation import Tier, Valuation
from poe2loot.parser import StatsIndex, parse_clipboard
from poe2loot.pricing.engine import PricingEngine
from poe2loot.pricing.queue import BudgetExhausted
from poe2loot.storage import Database, SqliteMarketCache, SqliteRateLimitStore, SqliteRequestLog

try:  # Console do Windows pode não estar em UTF-8; garante emojis/acentos.
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
except Exception:  # noqa: BLE001
    pass

app = typer.Typer(
    add_completion=False, no_args_is_help=True, help="ScorpioN Price Filter Loot - PoE 2 (manual, passive)."
)
console = Console()

TIER_DISPLAY: dict[Tier, tuple[str, str]] = {
    Tier.JUNK: ("🔴", "red"),
    Tier.MEDIUM: ("🟡", "yellow"),
    Tier.HIGH: ("🟢", "green"),
    Tier.UNKNOWN: ("⚪", "dim"),
}
CONFIDENCE_DISPLAY: dict[str, str] = {"high": "alta", "medium": "média", "low": "baixa"}
OPTIONAL_DEPS: list[tuple[str, str]] = [
    ("cv2", "OpenCV (Fase 3 — visão)"),
    ("mss", "captura de tela (Fase 3)"),
    ("win32gui", "pywin32 (Fase 3 — janela/clipboard)"),
    ("fastapi", "FastAPI (Fase 4 — dashboard)"),
    ("uvicorn", "Uvicorn (Fase 4 — servidor local)"),
]
DEFAULT_CACHED_STATS = Path("data/cache/phase0/data_stats.json")


# --------------------------------------------------------------------------- utilidades
def _load_cfg(config_path: Path) -> AppConfig:
    try:
        return load_config(config_path)
    except ConfigError as exc:
        console.print(f"[bold red]Erro de configuração:[/] {exc}")
        raise typer.Exit(code=1) from exc


def _read_item_text(file: Path | None, text: str | None) -> str:
    if text:
        return text
    if file is not None:
        if not file.exists():
            console.print(f"[bold red]Arquivo não encontrado:[/] {file}")
            raise typer.Exit(code=1)
        return file.read_text(encoding="utf-8")
    if sys.stdin.isatty():
        console.print("[bold red]Informe --file, --text ou envie o texto via stdin.[/]")
        raise typer.Exit(code=1)
    return sys.stdin.read()


def _process_running(image_name: str) -> bool:
    try:
        completed = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {image_name}", "/NH"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return image_name.lower() in completed.stdout.lower()


def _dependency_installed(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def _make_http(cfg: AppConfig, db: Database, *, use_cache: bool) -> tuple[RateLimitedHttp, SqliteMarketCache | None]:
    cache = SqliteMarketCache(db) if use_cache else None
    limiter = RateLimiter(
        safety_margin_pct=cfg.market.budget.safety_margin_pct,
        store=SqliteRateLimitStore(db),
    )
    request_log = SqliteRequestLog(db)

    def on_request(event: dict[str, Any]) -> None:
        request_log.log(
            bucket=event["bucket"],
            method=event["method"],
            url=event["url"],
            status=event["status"],
            duration_ms=event["duration_ms"],
            rate_headers=event["rate_headers"],
        )

    http = RateLimitedHttp(limiter, user_agent=cfg.market.user_agent, on_request=on_request)
    return http, cache


# --------------------------------------------------------------------------- doctor
@app.command()
def doctor(
    config: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Caminho do config.yaml"),
    offline: bool = typer.Option(False, "--offline", help="Não faz chamadas de rede"),
) -> None:
    """Audita ambiente, configuração, dependências opcionais, jogo e APIs."""
    console.print(Panel.fit(f"[bold]PoE 2 Loot & Pricing Engine[/] v{__version__} — diagnóstico", box=box.ROUNDED))

    env_table = Table(title="Ambiente", box=box.SIMPLE)
    env_table.add_column("Item")
    env_table.add_column("Valor")
    env_table.add_row("Python", platform.python_version())
    env_table.add_row("Sistema", f"{platform.system()} {platform.release()}")
    env_table.add_row("Executável", sys.executable)
    console.print(env_table)

    cfg = _load_cfg(config)
    console.print(
        Panel.fit(
            f"Liga: [bold]{cfg.league}[/]  |  Idioma do cliente: {cfg.app.language}\n"
            f"Grade da stash: {cfg.stashes[0].columns}x{cfg.stashes[0].rows} (padrão 12x12)\n"
            f"Estratégia de preço: [bold]{cfg.pricing.strategy}[/]  |  🔴 < {cfg.pricing.junk_below_exalted:g} Ex  |  "
            f"🟢 ≥ {cfg.pricing.high_from_divine:g} Div  |  "
            f"Orçamento: {cfg.market.budget.search_per_session} buscas/sessão",
            title="Configuração",
            box=box.ROUNDED,
        )
    )

    deps = Table(title="Dependências opcionais", box=box.SIMPLE)
    deps.add_column("Módulo")
    deps.add_column("Status")
    deps.add_column("Uso")
    for module, purpose in OPTIONAL_DEPS:
        status = "[green]instalado[/]" if _dependency_installed(module) else "[dim]ausente (instalar na fase)[/]"
        deps.add_row(module, status, purpose)
    console.print(deps)

    game_ok = _process_running(cfg.game.process_name)
    console.print(
        f"Jogo: [bold]{cfg.game.process_name}[/] → "
        + ("[green]em execução[/]" if game_ok else "[yellow]não está rodando agora[/]")
        + "  |  grade da stash: 12x12 (ref. 2560x1440; outras 16:9 proporcionais)"
    )

    db = Database(cfg.database.path)
    row = db.fetchone("SELECT MAX(version) AS v FROM schema_version")
    console.print(f"Banco: [bold]{cfg.database.path}[/] (schema v{row['v'] if row else '?'}) — ok")

    if offline:
        db.close()
        console.print("[dim]--offline: checagens de rede ignoradas.[/]")
        return

    try:
        asyncio.run(_doctor_live(cfg, db))
    except MarketError as exc:
        console.print(f"[bold red]Falha na checagem ao vivo:[/] {exc}")
    finally:
        db.close()


async def _doctor_live(cfg: AppConfig, db: Database) -> None:
    http, cache = _make_http(cfg, db, use_cache=True)
    try:
        trade2 = Trade2Client(http, cfg.market.trade2_base_url, cache)
        leagues = await trade2.get_leagues()
        league_ids = [str(entry.get("id")) for entry in leagues]
        league_ok = cfg.league in league_ids
        console.print(
            f"Trade2: [green]online[/] — {len(leagues)} ligas retornadas; "
            f"liga configurada {'[green]encontrada[/]' if league_ok else '[red]não encontrada[/]'}: {cfg.league}"
        )
        scout = ScoutClient(
            http, cfg.market.scout_base_url, cache, currency_ttl_seconds=cfg.market.cache_ttl.scout_minutes * 60
        )
        snapshot = await scout.get_currency_snapshot(cfg.league)
        rates = Table(title="Câmbio atual (PoE2Scout, base Exalted)", box=box.SIMPLE)
        rates.add_column("Moeda")
        rates.add_column("Em Exalted", justify="right")
        for key in ("exalted", "chaos", "divine"):
            if key in snapshot.rates:
                rates.add_row(key, f"{snapshot.rates[key]:,.2f}")
        console.print(rates)
    finally:
        await http.aclose()


# --------------------------------------------------------------------------- parse
@app.command()
def parse(
    source: str = typer.Argument(..., help="Arquivo com o texto copiado do item, ou '-' para stdin"),
    stats: Path | None = typer.Option(None, "--stats", help="JSON do /data/stats para canonicalizar mods"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Saída JSON"),
) -> None:
    """Interpreta o texto do clipboard do PoE 2 e mostra o ParsedItem."""
    text = _read_item_text(None if source == "-" else Path(source), None)
    stats_path = stats or (DEFAULT_CACHED_STATS if DEFAULT_CACHED_STATS.exists() else None)
    index: StatsIndex | None = None
    if stats_path is not None and stats_path.exists():
        index = StatsIndex.from_trade_stats(json.loads(stats_path.read_text(encoding="utf-8")))
    try:
        item = parse_clipboard(text, index)
    except ValueError as exc:
        console.print(f"[bold red]Falha no parse:[/] {exc}")
        raise typer.Exit(code=1) from exc

    if json_output:
        console.print_json(item.model_dump_json(exclude={"raw_text"}))
        return
    _print_item(item, index is not None)


def _print_item(item: ParsedItem, canonicalized: bool) -> None:
    header = Table.grid(padding=(0, 2))
    header.add_column(style="bold")
    header.add_column()
    header.add_row("Nome", item.display_name)
    header.add_row("Base", item.base_type or "—")
    header.add_row("Classe", item.item_class or "—")
    header.add_row(
        "Raridade / Família",
        f"{item.rarity.value} / {item.family.value}" + (f" (slot: {item.slot})" if item.slot else ""),
    )
    extras: list[str] = []
    if item.item_level is not None:
        extras.append(f"ilvl {item.item_level}")
    if item.quality is not None:
        extras.append(f"qualidade {item.quality}%")
    if item.stack_size is not None:
        extras.append(f"stack {item.stack_size}" + (f"/{item.max_stack_size}" if item.max_stack_size else ""))
    if item.waystone_tier is not None:
        extras.append(f"waystone tier {item.waystone_tier}")
    if item.gem_level is not None:
        extras.append(f"gem level {item.gem_level}")
    if item.spirit is not None:
        extras.append(f"spirit {item.spirit}")
    if item.soul_cores:
        extras.append("soul cores: " + ", ".join(item.soul_cores))
    if item.flags:
        extras.append("flags: " + ", ".join(item.flags))
    header.add_row("Atributos", " · ".join(extras) or "—")
    console.print(Panel(header, title="Item interpretado", box=box.ROUNDED))

    mods = Table(title="Modificadores", box=box.SIMPLE, show_lines=False)
    mods.add_column("Tipo")
    mods.add_column("Tier", justify="right")
    mods.add_column("Stat ID")
    mods.add_column("Valores")
    mods.add_column("Texto")
    for modifier in item.modifiers:
        mods.add_row(
            modifier.kind.value,
            str(modifier.tier) if modifier.tier is not None else "—",
            modifier.stat_id or "[dim]—[/]",
            ", ".join(f"{value:g}" for value in modifier.values) or "—",
            modifier.text,
        )
    console.print(mods)
    if not canonicalized:
        console.print("[dim]Canonicalização desligada (sem /data/stats). Use --stats ou rode `poe2loot price`.[/]")
    if item.warnings:
        console.print("[yellow]Avisos:[/] " + "; ".join(item.warnings))


# --------------------------------------------------------------------------- price
@app.command()
def price(
    file: Path | None = typer.Option(None, "--file", "-f", help="Arquivo com o texto do item"),
    text: str | None = typer.Option(None, "--text", "-t", help="Texto do item inline"),
    config: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Caminho do config.yaml"),
    strategy: str | None = typer.Option(None, "--strategy", help="balanced | quick_sale | patient"),
    json_output: bool = typer.Option(False, "--json", "-j", help="Saída JSON (valuation completa)"),
    no_cache: bool = typer.Option(False, "--no-cache", help="Ignora cache de mercado"),
) -> None:
    """Precifica um item ao vivo usando Trade2 + PoE2Scout (parser incluso)."""
    item_text = _read_item_text(file, text)
    cfg = _load_cfg(config)
    if strategy is not None:
        if strategy not in ("balanced", "quick_sale", "patient"):
            console.print("[bold red]--strategy deve ser balanced, quick_sale ou patient.[/]")
            raise typer.Exit(code=1)
        cfg = cfg.model_copy(update={"pricing": cfg.pricing.model_copy(update={"strategy": strategy})})
    setup_logging(cfg.logging.level, cfg.logging.dir)

    try:
        result = asyncio.run(_price_live(cfg, item_text, use_cache=not no_cache))
    except (ConfigError, MarketError, BudgetExhausted, ValueError) as exc:
        console.print(f"[bold red]Falha ao precificar:[/] {exc}")
        raise typer.Exit(code=1) from exc

    item, valuation, budget = result
    if json_output:
        console.print_json(valuation.model_dump_json())
        return
    _print_valuation(item, valuation, budget)


async def _price_live(
    cfg: AppConfig, item_text: str, *, use_cache: bool
) -> tuple[ParsedItem, Valuation, dict[str, int]]:
    db = Database(cfg.database.path)
    http, cache = _make_http(cfg, db, use_cache=use_cache)
    try:
        trade2 = Trade2Client(
            http,
            cfg.market.trade2_base_url,
            cache,
            data_ttl_seconds=cfg.market.cache_ttl.static_data_hours * 3600,
            search_ttl_seconds=cfg.market.cache_ttl.search_minutes * 60,
            fetch_ttl_seconds=cfg.market.cache_ttl.listing_fetch_minutes * 60,
        )
        scout = ScoutClient(
            http,
            cfg.market.scout_base_url,
            cache,
            currency_ttl_seconds=cfg.market.cache_ttl.scout_minutes * 60,
        )
        stats_payload = await trade2.get_stats()
        item = parse_clipboard(item_text, StatsIndex.from_trade_stats(stats_payload))
        snapshot = await scout.get_currency_snapshot(cfg.league)
        engine = PricingEngine(trade2=trade2, snapshot=snapshot, config=cfg)
        valuation = await engine.price(item)
        return item, valuation, engine.budget.snapshot()
    finally:
        await http.aclose()
        db.close()


def _print_valuation(item: ParsedItem, valuation: Valuation, budget: dict[str, int]) -> None:
    icon, color = TIER_DISPLAY.get(valuation.tier, ("⚪", "dim"))
    tier_label = {"junk": "LIXO", "medium": "VALOR MÉDIO", "high": "ALTO VALOR", "unknown": "SEM PREÇO"}[
        valuation.tier.value
    ]
    body = Table.grid(padding=(0, 2))
    body.add_column(style="bold")
    body.add_column()
    body.add_row("Item", f"{item.display_name} — {item.base_type or item.item_class}")
    body.add_row("Família / Estratégia", f"{valuation.family.value} / {valuation.strategy}")
    body.add_row("Classificação", f"[{color}]{icon} {tier_label}[/]")
    body.add_row("Confiança", CONFIDENCE_DISPLAY.get(valuation.confidence.value, valuation.confidence.value))
    body.add_row("Preço sugerido", f"[bold]{valuation.suggested_text or '—'}[/]")
    if valuation.estimated_ex is not None:
        chaos_rate = valuation.details.get("chaos_rate")
        chaos_part = (
            f"  ≈  {valuation.estimated_ex / float(chaos_rate):,.2f} Chaos"
            if isinstance(chaos_rate, (int, float)) and chaos_rate
            else ""
        )
        body.add_row(
            "Estimativa",
            f"{valuation.estimated_ex:,.2f} Ex{chaos_part}  ≈  {valuation.estimated_div or 0:,.2f} Div"
            + (
                f"  (faixa p25–p75: {valuation.low_ex:,.2f}–{valuation.high_ex:,.2f} Ex)"
                if valuation.low_ex is not None
                else ""
            ),
        )
    body.add_row(
        "Amostras",
        f"{valuation.samples_used} válidas / {valuation.samples_total} convertidas"
        + (f" · {valuation.outliers_removed} descartadas" if valuation.outliers_removed else ""),
    )
    body.add_row("Tentativa", f"nível {valuation.relaxation_level} — {valuation.details.get('label') or '—'}")
    body.add_row(
        "Orçamento",
        f"{budget['searches_used']}/{budget['max_searches']} buscas · {budget['fetch_batches_used']} lotes de fetch",
    )
    body.add_row("Motivo", valuation.reason)
    if valuation.trade_url:
        body.add_row("Trade", valuation.trade_url)
    console.print(Panel(body, title=f"Valuation — {item.display_name}", box=box.ROUNDED))

    if valuation.quotes:
        quotes = Table(title="Amostras coletadas (ordem de coleta)", box=box.SIMPLE)
        quotes.add_column("#", justify="right")
        quotes.add_column("Preço (Ex)", justify="right")
        quotes.add_column("Original")
        quotes.add_column("Vendedor")
        quotes.add_column("Idade (h)", justify="right")
        quotes.add_column("Status")
        for idx, quote in enumerate(valuation.quotes[:20], start=1):
            status = "[green]incluída[/]" if quote.included else f"[red]descartada[/] [dim]({quote.reason})[/]"
            price_text = f"{quote.price_ex:,.2f}" if quote.price_ex is not None else "—"
            age_text = f"{quote.age_hours:,.1f}" if quote.age_hours is not None else "—"
            quotes.add_row(
                str(idx),
                price_text,
                f"{quote.amount:g} {quote.currency}",
                quote.seller or "—",
                age_text,
                status,
            )
        console.print(quotes)
        if len(valuation.quotes) > 20:
            console.print(f"[dim]… {len(valuation.quotes) - 20} amostras omitidas.[/]")


# --------------------------------------------------------------------------- rates
@app.command()
def rates(
    config: Path = typer.Option(Path("config.yaml"), "--config", "-c", help="Caminho do config.yaml"),
) -> None:
    """Mostra o câmbio atual do PoE2Scout para a liga configurada."""
    cfg = _load_cfg(config)
    db = Database(cfg.database.path)
    try:
        snapshot = asyncio.run(_fetch_rates(cfg, db))
    except MarketError as exc:
        console.print(f"[bold red]Falha ao consultar câmbio:[/] {exc}")
        raise typer.Exit(code=1) from exc
    finally:
        db.close()
    table = Table(title=f"Câmbio — {snapshot.league} ({snapshot.source})", box=box.SIMPLE)
    table.add_column("Moeda")
    table.add_column("Em Exalted", justify="right")
    table.add_column("Em Divine", justify="right")
    for key, value in sorted(snapshot.rates.items()):
        table.add_row(key, f"{value:,.2f}", f"{value / snapshot.divine_rate:,.4f}" if snapshot.divine_rate else "—")
    console.print(table)
    console.print(f"[dim]Snapshot em {snapshot.fetched_at.isoformat()}[/]")


async def _fetch_rates(cfg: AppConfig, db: Database) -> Any:
    http, cache = _make_http(cfg, db, use_cache=True)
    try:
        scout = ScoutClient(
            http, cfg.market.scout_base_url, cache, currency_ttl_seconds=cfg.market.cache_ttl.scout_minutes * 60
        )
        return await scout.get_currency_snapshot(cfg.league)
    finally:
        await http.aclose()


if __name__ == "__main__":
    app()

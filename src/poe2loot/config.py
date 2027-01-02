"""Configuração da aplicação: modelos Pydantic + carregamento de config.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

TAB_DIMENSIONS: dict[str, tuple[int, int]] = {
    "normal": (12, 12),
    "premium": (12, 12),
    "quad": (24, 24),
}


class ConfigError(RuntimeError):
    """Erro de leitura/validação do config.yaml."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AppSection(_Model):
    language: str = "en"
    timezone: str = "America/Sao_Paulo"


class GameSection(_Model):
    process_name: str = "PathOfExileSteam.exe"
    window_title: str = "Path of Exile 2"
    client_width: int = 2560
    client_height: int = 1440
    require_foreground: bool = True
    pause_on_focus_loss: bool = True


class StashConfig(_Model):
    name: str
    folder: str | None = None
    index: int | None = None
    tab_type: Literal["normal", "premium", "quad", "custom"] = "normal"
    columns: int | None = None
    rows: int | None = None
    calibration: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _fill_dimensions(self) -> StashConfig:
        if self.columns is None or self.rows is None:
            if self.tab_type == "custom":
                raise ValueError(f"aba '{self.name}': tab_type 'custom' exige columns e rows")
            cols, rows = TAB_DIMENSIONS[self.tab_type]
            self.columns = self.columns or cols
            self.rows = self.rows or rows
        if self.columns <= 0 or self.rows <= 0:
            raise ValueError(f"aba '{self.name}': columns/rows devem ser positivos")
        return self

    @property
    def cell_count(self) -> int:
        assert self.columns is not None and self.rows is not None
        return self.columns * self.rows


class VisionSection(_Model):
    """Limiares de detecção de célula ocupada (calibráveis com a captura real do cliente)."""

    # Calibrado na captura real (2560x1440): células vazias têm std ≤ 2,7 e saturação alta (>220);
    # células com item têm std ≥ 5,8. Por isso o critério decisivo é std_gray ≈ 4,2 e a saturação fica desligada (255).
    std_gray: float = Field(default=4.2, ge=0.0)
    mean_saturation: float = Field(default=255.0, ge=0.0)
    bright_fraction: float = Field(default=0.10, ge=0.0, le=1.0)
    bright_value: int = Field(default=110, ge=0, le=255)
    inner_margin_pct: float = Field(default=0.15, ge=0.0, lt=0.5)
    # Destaque verde da pegada (footprint) enquanto o mouse está sobre o item.
    # Medido na captura real 2560x1440: células destacadas gdom ≥ +13 e gfrac ≥ 0,44; fora ≤ -5 / 0,0.
    highlight_green_dominance: float = Field(default=6.0)
    highlight_green_fraction: float = Field(default=0.30, ge=0.0, le=1.0)
    highlight_margin: int = Field(default=15, ge=0, le=255)


class IngestSection(_Model):
    """Ingestão manual e passiva: uma leitura de clipboard por Ctrl+Alt+C pressionado pelo usuário."""

    strategy: str = "manual_clipboard"
    hotkey: str = "ctrl+alt+c"
    clipboard_timeout_ms: int = 1500
    vision: VisionSection = Field(default_factory=VisionSection)


class CacheTtlSection(_Model):
    static_data_hours: int = 4
    # Buscas/listagens frescas: evita reaproveitar anúncios antigos entre sessões/capturas.
    search_minutes: int = 10
    listing_fetch_minutes: int = 10
    scout_minutes: int = 20


class BudgetSection(_Model):
    search_per_session: int = 500
    fetch_batches_per_item: int = 2
    max_relaxations_per_item: int = 3
    safety_margin_pct: float = 80.0


class QuerySection(_Model):
    # "any" inclui anúncios de vendedores offline (como o Mercado do jogo); "online" restringe demais a amostra.
    status: Literal["online", "any"] = "any"
    collapse_by_account: bool = True
    sort: Literal["price_asc"] = "price_asc"


class MarketSection(_Model):
    trade2_base_url: str = "https://www.pathofexile.com/api/trade2"
    scout_base_url: str = "https://api.poe2scout.com"
    user_agent: str = "PoE2-Scorpion-PriceFilterLoot/0.9 (local; passive price checker)"
    cache_ttl: CacheTtlSection = Field(default_factory=CacheTtlSection)
    budget: BudgetSection = Field(default_factory=BudgetSection)
    query: QuerySection = Field(default_factory=QuerySection)


class PricingSection(_Model):
    base_currency: str = "exalted"
    display_currencies: list[str] = Field(default_factory=lambda: ["exalted", "chaos", "divine"])
    strategy: Literal["balanced", "quick_sale", "patient"] = "balanced"
    similarity_ratio: float = Field(default=0.80, gt=0, le=1)
    #: Faixa de defesa total / DPS total para comparar raros (piso = valor*razão; teto = valor/razão).
    defence_band_ratio: float = Field(default=0.75, gt=0, le=1)
    top_k_mods: int = Field(default=4, ge=1, le=10)
    min_samples: int = Field(default=5, ge=1)
    max_listing_age_days: int = Field(default=5, ge=1)
    #: Piso anti-price-fixer: descarta anúncios abaixo desta fração do p25 da amostra.
    price_fixer_floor_ratio: float = Field(default=0.02, gt=0, lt=1)
    outlier_iqr_factor: float = Field(default=1.5, gt=0)
    junk_below_exalted: float = Field(default=10.0, ge=0)
    high_from_divine: float = Field(default=1.0, gt=0)
    divine_display_threshold: float = Field(default=1.0, gt=0)
    weights: dict[str, dict[str, float]] = Field(default_factory=dict)


class UpdateSection(_Model):
    """Atualização automática via GitHub Releases (apenas releases públicas)."""

    enabled: bool = True
    repo: str = "thiagohille/poe2-scorpion-price-filter-loot"
    auto_check: bool = True
    check_interval_hours: float = Field(default=6.0, gt=0, le=168)
    timeout_seconds: float = Field(default=15.0, gt=0, le=60)


class ReportSection(_Model):
    output_dir: str = "reports"
    top_n: int = 10


class WebSection(_Model):
    host: str = "127.0.0.1"
    port: int = 8765


class LoggingSection(_Model):
    level: str = "INFO"
    dir: str = "logs"


class DatabaseSection(_Model):
    path: str = "data/poe2loot.db"


class SupportSection(_Model):
    """Links de apoio ao projeto (opcionais). O botão só aparece no painel se houver ao menos um."""

    buy_me_a_coffee: str = ""
    patreon: str = ""
    # link PayPal (ex.: https://paypal.me/usuario ou https://www.paypal.com/donate/?hosted_button_id=...)
    paypal: str = ""
    # endereço BTC (legacy/bech32/taproot), Lightning address (usuario@dominio) ou LNURL (lnurl1...)
    bitcoin: str = ""
    # chave Pix (preferência: chave aleatória/EVP para não expor CPF/telefone)
    pix_key: str = ""


class AppConfig(_Model):
    app: AppSection = Field(default_factory=AppSection)
    league: str
    game: GameSection = Field(default_factory=GameSection)
    stashes: list[StashConfig]
    ingest: IngestSection = Field(default_factory=IngestSection)
    market: MarketSection = Field(default_factory=MarketSection)
    pricing: PricingSection = Field(default_factory=PricingSection)
    update: UpdateSection = Field(default_factory=UpdateSection)
    report: ReportSection = Field(default_factory=ReportSection)
    web: WebSection = Field(default_factory=WebSection)
    logging: LoggingSection = Field(default_factory=LoggingSection)
    database: DatabaseSection = Field(default_factory=DatabaseSection)
    support: SupportSection = Field(default_factory=SupportSection)

    @model_validator(mode="after")
    def _validate_stashes(self) -> AppConfig:
        if not self.stashes:
            raise ValueError("stashes: configure pelo menos uma aba")
        names = [s.name for s in self.stashes]
        if len(set(names)) != len(names):
            raise ValueError("stashes: nomes de abas devem ser únicos")
        return self

    def stash_by_name(self, name: str) -> StashConfig:
        for stash in self.stashes:
            if stash.name == name:
                return stash
        raise KeyError(f"aba '{name}' não existe na configuração")

    @property
    def total_cells(self) -> int:
        return sum(s.cell_count for s in self.stashes)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    """Carrega config.yaml, aplica config.local.yaml (se existir) e valida."""
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise ConfigError(f"arquivo de configuração não encontrado: {cfg_path}")
    try:
        raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"YAML inválido em {cfg_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{cfg_path}: a raiz do YAML deve ser um mapa")

    local_path = cfg_path.with_name("config.local.yaml")
    if local_path.exists():
        try:
            local_raw = yaml.safe_load(local_path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            raise ConfigError(f"YAML inválido em {local_path}: {exc}") from exc
        if not isinstance(local_raw, dict):
            raise ConfigError(f"{local_path}: a raiz do YAML deve ser um mapa")
        raw = _deep_merge(raw, local_raw)

    try:
        return AppConfig.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"configuração inválida ({cfg_path}):\n{exc}") from exc

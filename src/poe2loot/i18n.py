"""Textos do app fora da interface web (bandeja do Windows e relatório .md) em PT-BR / EN / ES.

A interface web tem o próprio dicionário em `web/static/i18n.js`; itens e bases continuam sempre em inglês.
"""

from __future__ import annotations

SUPPORTED_LANGUAGES: tuple[str, ...] = ("pt-BR", "en", "es")
DEFAULT_LANGUAGE = "pt-BR"

_TEXTS: dict[str, dict[str, str]] = {
    "pt-BR": {
        "tray_open": "Abrir painel",
        "tray_new_session": "Nova sessão",
        "tray_support": "☕ Apoie este projeto",
        "tray_active_tab": "Aba ativa (Ctrl+Alt+C captura nesta aba)",
        "tray_tab": "Aba {tab}",
        "tray_quit": "Sair",
        "tray_title": "ScorpioN Price Filter Loot — Modo Manual",
        "update_notify_title": "Atualização disponível",
        "update_notify_body": "Nova versão v{version} disponível (você está na v{current}). Abra o painel para atualizar.",  # noqa: E501
        "report_title": "Relatório da Sessão",
        "report_meta": "Liga: **{league}** · Modo: **A Manual (read-only)** · Gerado em {when}",
        "report_summary": "Resumo financeiro",
        "report_total": "Total estimado: **{ex} Ex** ≈ **{chaos} Chaos** ≈ **{div} Divine**",
        "report_counted": "Itens analisados: {total} (precificados: {priced}, sem preço: {unknown}, pendentes/erro: {pending})",  # noqa: E501
        "report_tier_junk": "🔴 Lixo (< 10 Ex) — vender/desencantar",
        "report_tier_medium": "🟡 Valor médio",
        "report_tier_high": "🟢 Alto valor — vender",
        "report_table_head": "| Item | Base | Tam. | Stash/Célula | Sugerido | Faixa (p25–p75) | Confiança | Trade |",
        "report_no_price": "⚪ Sem preço",
        "report_no_price_default": "sem anúncios válidos",
        "report_pending": "⏳ Pendentes / erros",
        "report_tab": "Stash {tab}",
    },
    "en": {
        "tray_open": "Open panel",
        "tray_new_session": "New session",
        "tray_support": "☕ Support this project",
        "tray_active_tab": "Active tab (Ctrl+Alt+C captures into this tab)",
        "tray_tab": "Tab {tab}",
        "tray_quit": "Exit",
        "tray_title": "ScorpioN Price Filter Loot - Manual Mode",
        "update_notify_title": "Update available",
        "update_notify_body": "New version v{version} available (you are on v{current}). Open the panel to update.",
        "report_title": "Session Report",
        "report_meta": "League: **{league}** · Mode: **A Manual (read-only)** · Generated at {when}",
        "report_summary": "Financial summary",
        "report_total": "Estimated total: **{ex} Ex** ≈ **{chaos} Chaos** ≈ **{div} Divine**",
        "report_counted": "Items analyzed: {total} (priced: {priced}, no price: {unknown}, pending/error: {pending})",
        "report_tier_junk": "🔴 Junk (< 10 Ex) — sell/disenchant",
        "report_tier_medium": "🟡 Medium value",
        "report_tier_high": "🟢 High value — sell",
        "report_table_head": "| Item | Base | Size | Stash/Cell | Suggested | Range (p25–p75) | Confidence | Trade |",
        "report_no_price": "⚪ No price",
        "report_no_price_default": "no valid listings",
        "report_pending": "⏳ Pending / errors",
        "report_tab": "Stash {tab}",
    },
    "es": {
        "tray_open": "Abrir panel",
        "tray_new_session": "Nueva sesión",
        "tray_support": "☕ Apoya este proyecto",
        "tray_active_tab": "Pestaña activa (Ctrl+Alt+C captura en esta pestaña)",
        "tray_tab": "Pestaña {tab}",
        "tray_quit": "Salir",
        "tray_title": "ScorpioN Price Filter Loot — Modo Manual",
        "update_notify_title": "Actualización disponible",
        "update_notify_body": "Nueva versión v{version} disponible (estás en v{current}). Abre el panel para actualizar.",  # noqa: E501
        "report_title": "Informe de la Sesión",
        "report_meta": "Liga: **{league}** · Modo: **A Manual (read-only)** · Generado el {when}",
        "report_summary": "Resumen financiero",
        "report_total": "Total estimado: **{ex} Ex** ≈ **{chaos} Chaos** ≈ **{div} Divine**",
        "report_counted": "Objetos analizados: {total} (con precio: {priced}, sin precio: {unknown}, pendientes/error: {pending})",  # noqa: E501
        "report_tier_junk": "🔴 Basura (< 10 Ex) — vender/desencantar",
        "report_tier_medium": "🟡 Valor medio",
        "report_tier_high": "🟢 Alto valor — vender",
        "report_table_head": "| Objeto | Base | Tam. | Stash/Celda | Sugerido | Rango (p25–p75) | Confianza | Trade |",  # noqa: E501
        "report_no_price": "⚪ Sin precio",
        "report_no_price_default": "sin anuncios válidos",
        "report_pending": "⏳ Pendientes / errores",
        "report_tab": "Stash {tab}",
    },
}


def normalize_language(value: str | None) -> str:
    text = str(value or "").strip()
    if text in SUPPORTED_LANGUAGES:
        return text
    low = text.lower()
    if low.startswith("pt"):
        return "pt-BR"
    if low.startswith("en"):
        return "en"
    if low.startswith("es"):
        return "es"
    return DEFAULT_LANGUAGE


def ui_text(language: str | None, key: str, **values: object) -> str:
    lang = normalize_language(language)
    template = _TEXTS[lang].get(key) or _TEXTS[DEFAULT_LANGUAGE].get(key) or key
    if not values:
        return template
    try:
        return template.format(**values)
    except Exception:  # noqa: BLE001
        return template

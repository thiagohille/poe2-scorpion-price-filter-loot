# Changelog

All notable changes to **ScorpioN Price Filter Loot** are documented here.
Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [SemVer](https://semver.org/).

## [0.6.4] — 2026-12-28 (public beta)

- **"How to use" updated:** the welcome/help steps now explicitly require the game in **borderless/windowed fullscreen** mode, the **game client in English**, and a **standard 12×12 stash tab** (plus the existing steps for Ctrl+Alt+C, sounds and sessions).
- **Blocking warning popup for non-English items:** copying an item with the client in PT-BR/ES/DE/FR now opens a modal warning that must be acknowledged with **Got it / Entendi** (cannot be dismissed by clicking outside or Esc), stating clearly that the item was not captured. Replaces the old auto-hiding toast.
- **System Alert sound:** new `alert` sound (inspired by the Windows alert tone, 12th sound in the catalog) played together with blocked-action notices. New **Settings → App alerts** card with enable toggle, sound selector and Test button (`sound_alert`, `sound_alert_kind` settings; enabled by default).
- 142 tests passing (new coverage for the alert sound and settings toggle).

[0.6.4]: ../../releases/tag/v0.6.4

## [0.6.3] — 2026-12-28 (public beta)

- **Height-based proportional grid estimate for non-16:9 resolutions:** grid fallback now scales from the 2560×1440 reference by `client_height / 1440` and accepts any window where the 12×12 grid fits (not only 16:9). This covers 16:10 (e.g. 1920×1200, 2560×1600) and 21:9 ultrawide (e.g. 3440×1440, 2560×1080) as an estimate (`scaled` status + banner on the map) until validated per aspect ratio; 1920×1080 and 2560×1440 remain exact. Narrow/portrait windows where the grid does not fit stay `missing`.
- Community testers with ultrawide/16:10 monitors can verify positions and report back (or use manual profiles via `POST /api/calibration`).

[0.6.3]: ../../releases/tag/v0.6.3

## [0.6.2] — 2026-12-27 (public beta)

- **1920×1080 exact built-in grid:** captured the game client area on a real Full HD monitor (Monitor2, borderless 1920×1080) and measured the 12×12 stash grid: origin `(16.5, 160.5)`, cells `52.5×52.5` px — exactly 0.75× the validated 2560×1440 reference, confirming proportional scaling. 1920×1080 now reports `exact` (no warning banner); 3840×2160 and other 16:9 resolutions remain `scaled` estimates.
- Repository history rewritten to a single clean initial release commit (early internal automation prototypes and docs removed from history); Release notes rewritten with install/compliance/support info. Code, tests and functionality unchanged from 0.6.1.

[0.6.2]: ../../releases/tag/v0.6.2

## [0.6.1] — 2026-12-27 (public beta)

### Branding: 100% manual, no "assistant"
- Project renamed to **ScorpioN Price Filter Loot** (repository `poe2-scorpion-price-filter-loot`) — removed "Loot Assistant" from the title, GitHub README, in-app header and CLI text to make clear this is **not an AI assistant/bot**. Executable renamed to `ScorpioNPriceFilterLoot.exe`.
- README (EN + PT-BR) and user guides now open with a **"100% manual, player-driven — nothing is automated"** section and a *you do / the app does* table: stash organization, `Ctrl+Alt+C`, reading mods/filters and prices in the app, Trade listing and vendoring "Junk" for gold are all done by the user.

### Support the project
- New **"☕ Support / Apoie"** button in the panel header, link in the footer, item in the Windows tray menu and a themed support modal ("the app is free... keeping it working costs time and AI tokens").
- Optional **Patreon**, **Bitcoin Lightning** (Lightning address, LNURL or BTC address) and **Pix** configured in `config.yaml` (`support:` section; only valid `http(s)` URLs, BTC/Lightning and Pix keys are shown, otherwise hidden). Lightning and Pix are displayed with a one-click **Copy** button. Buy Me a Coffee support remains in code but is not advertised (its onboarding required a public phone number).
- READMEs and guides gained a "Support the project / Apoie o projeto" section with the real donation options: **Pix** (random/EVP key), **Lightning** (Wallet of Satoshi) and **PayPal** (Donate link, framed as "buy the project a coffee").
- English and Portuguese panel screenshots (`docs/images/panel-en.png`, `docs/images/panel-pt.png`); English README shows the English screenshot.

[0.6.1]: ../../releases/tag/v0.6.1

## [0.6.0] — 2026-12-27 (public beta)

First public beta release.

### Passive manual price check
- Reads the clipboard **once per manual `Ctrl+Alt+C`** in game, checks cursor position and takes **one** on-demand screen grab of the game window to locate the highlighted item footprint. No synthetic input, no clicks, no continuous screenshots, no memory/file reads of the game.
- Pricing via official Trade2 API and PoE2Scout, persistent rate-limit handling, local cache and anti-price-fixer cleanup.
- Item families: uniques, rares (mod similarity ladder), waystones, tablets, commodities, gems; Exalted/Chaos/Divine conversion with p25–p75 range and confidence rating.

### Panel & sessions
- Local panel (`http://127.0.0.1:8765`) + native WebView2 window + Windows tray icon.
- Stashes per session: Stash 1 created automatically, `+` adds Stash 2, 3…, **Clear stash**, **New session** resets to Stash 1 while keeping the league all-time ranking.
- 12×12 map with official item art (bundled ExileData catalog, 4,894 bases + 510 uniques + art variants such as Tournament Mail by implicit), league Top 3 ranking, session Top 3 podium and items table with tier SVG icons, suggested price, confidence radar and Trade link.
- Themes: **Scorpion** (default), Ember, Ivory, Obsidian. UI languages: PT-BR, EN, ES.
- Exchange rate bar with official currency icons, refreshed **on app start**, every **15 minutes** and on demand.
- 11 synthesized sound alerts (tier alerts, ranking alerts, "analyses finished" chime), per-event selection, 1% volume steps, Test buttons.
- Per-session Markdown report (download supported in the native window) and league selector driven by the official Trade API.

### Portability & security (public beta prep)
- **Resolution handling:** exact built-in grid for 2560×1440; other 16:9 resolutions use a proportional estimate with a warning banner; non-16:9 shows a warning and prices items without a map position. Manual calibration profiles can be saved per resolution via `POST /api/calibration`.
- **English-only parser warning:** copying an item with the game client in PT-BR/ES/DE/FR now shows a toast asking to switch the game to English instead of silently ignoring it.
- Local HTTP server now validates `Host` and `Origin` (blocks DNS rebinding and cross-site POSTs), returns `X-Content-Type-Options: nosniff`, and handles invalid JSON bodies safely.
- Removed legacy automation code (synthetic mouse/keyboard scanner, kill switch, Modo B options) and its dependencies from the public repository; the app and CLI are now strictly passive/read-only.
- MIT license, English + Portuguese README, contributing guide, issue/PR templates, changelog, CI workflow and tagged release workflow with SHA-256 checksum.
- `scripts/build_exe.py` builds the onefile executable with Windows file version metadata; prints SHA-256 and writes `dist/PoE2LootAssistant.exe.sha256`.

[0.6.0]: ../../releases/tag/v0.6.0

<p align="center">
  <img src="docs/images/readme-hero.png" alt="ScorpioN Price Filter Loot — 100% manual Path of Exile 2 stash loot pricer" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.8.10-blue" alt="Version 0.8.10">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License">
  <img src="https://img.shields.io/badge/100%25%20manual%20%26%20passive-9146ff" alt="100% manual and passive">
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/UI-PT%20%7C%20EN%20%7C%20ES-00a6d6" alt="UI languages PT EN ES">
</p>

<p align="center">
  <a href="../../releases"><b>Download</b></a> · <a href="docs/USER_GUIDE.md"><b>User guide</b></a> · <a href="docs/GUIA_DO_USUARIO.md"><b>Portuguese guide (PT-BR)</b></a> · <a href="CHANGELOG.md"><b>Changelog</b></a> · <a href="CONTRIBUTING.md"><b>Contributing</b></a>
</p>

> **100% manual and player-driven — nothing is automated.** You organize your stash, hover the item and press `Ctrl+Alt+C` yourself, read the item's mods/filters and suggested price in the app, decide what to sell, list it manually on the official Trade site and vendor for gold whatever you classify as **Junk** — all by hand in game. The app never plays the game for you.

| You do manually (in game / on the official Trade site) | The app does (only after your `Ctrl+Alt+C`) |
|---|---|
| Dump and organize loot in a **standard 12×12 stash tab** | Reads the clipboard **once** and takes **one** screenshot of the game window to find the highlighted footprint |
| Hover the item and press **`Ctrl+Alt+C`** yourself (one press per item) | Reads the copied item text and its mods/filters; queries the public Trade2 / PoE2Scout APIs |
| Read the item's mods/filters, suggested price, price range and confidence in the app | Shows the suggested price in Exalted / Chaos / Divine, p25–p75 range, confidence and tier |
| Decide what to list and **list it manually** on the official Trade site | Draws the 12×12 stash map with official item art and keeps session/league Top 3 rankings |
| Vendor for gold / sell / keep / trade whatever you classify as **Junk** — manually in game | Generates the `.md` report and optional alert sounds |

**Never automated:** no synthetic keyboard or mouse input, no clicks, no cursor movement, no auto-hover or timed scanning, no auto-listing or trading, no memory or game-file reading. This is **not a bot and not an AI assistant** — it is a passive price-reference tool controlled entirely by you.

**Portuguese (Brazil):** see [README.pt-BR.md](README.pt-BR.md) and the [Portuguese user guide](docs/GUIA_DO_USUARIO.md).

![Panel screenshot (English UI)](docs/images/panel-en.png)

> **Not affiliated with Grinding Gear Games.** Path of Exile 2 and all game assets belong to GGG. Use at your own risk; check GGG's Terms of Use in your region.

---

## The idea

After a run in Path of Exile 2 your stash is full of loot, and pricing it item by item on the Trade site is slow. **Dump & Sleep** flips that around: dump the loot into your **standard 12×12 stash tab**, hover each item and press **`Ctrl+Alt+C`** (the game's own copy shortcut). The app reads the copied text once, prices it against the official Trade in **Exalted / Chaos / Divine**, classifies it as 🔴 junk / 🟡 medium / 🟢 high value, draws it on the **12×12 map** with official art and links straight to the Trade search. At the end you get a **`.md` report** and the top-3 rankings (current session + all-time league).

**Why players use it**

- **Saves time:** no more typing mods into the Trade site item by item — get a suggested price, price range and confidence in ~1–3 s per item.
- **Fast visual triage:** the stash map with tier colours shows where the valuable drops are at a glance.
- **Safer selling decisions:** p25–p75 range, confidence radar, anti-price-fixer cleanup and a one-click link to the official Trade search before you list anything.
- **Alerts that fit the flow:** distinct sounds for high value, medium value, ranking changes and "all analyses finished".
- **History & sharing:** league all-time Top 3, session Top 3, and a Markdown report per session.
- **Local, private, open source:** no account, no login, no telemetry, MIT-licensed code.

> **📖 Full user guide:** **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)** — complete step-by-step usage, panel walkthrough, pricing methodology, settings, resolution/calibration, sounds, data sources, troubleshooting/FAQ and compliance details.

## Compliance, legality & GGG Terms of Use

This is a fan-made **passive, manual, read-only** tool. It is **not affiliated with, sponsored or endorsed by Grinding Gear Games (GGG)**, and Path of Exile 2 and all its assets belong to GGG. You use it at your own risk.

**What the app does**

- Watches the Windows clipboard sequence number; when **you manually press `Ctrl+Alt+C`** in game, it reads the copied item text **once**.
- Reads the cursor position and the game window rectangle, then takes **one single screenshot of the game window** at that moment only to find the highlighted item footprint and crop the item art.
- Queries the public **Trade2 API** (`pathofexile.com/api/trade2`) and **PoE2Scout** with rate limiting, caching and an identifying `User-Agent`.
- Stores everything locally (`data\poe2loot.db`, `logs\app.log`) and serves the panel only on `127.0.0.1:8765` with Host/Origin validation.

**What the app never does**

- **Never** sends keyboard or mouse input to the game, never clicks, never moves the cursor, never auto-hovers or scans on a timer, never takes continuous screenshots.
- **Never** lists, buys, sells or trades items — listing and trading are 100% manual.
- **Never** reads game memory, game files, client logs or network packets, never injects code, never installs macros.
- **Never** sends telemetry or data to servers of our own — there is no account or backend.

**Why it fits passive tool guidelines**

GGG's Terms of Use (the third-party software/automation clause, commonly called 7c) prohibit “automated software” and bots that automate actions in the game. Public GGG guidance on third-party tools distinguishes **passive read-only helpers invoked manually by the user** (overlays, price checkers) from **macros/automation that act on their own** (by timer, loop or synthetic input), which are forbidden. This app was built from day one to stay on the passive side: every clipboard read and screen grab is triggered by **your manual key press** — one clipboard read and one screenshot per press — and the synthetic-input code from early automation prototypes was removed from the public repository.

**Honest caveats**

- GGG does not officially endorse or approve third-party tools, and the Terms of Use may change at any time — there is no zero risk.
- **Never** combine the app with macros, auto-hotkey scripts or any automation that presses `Ctrl+Alt+C`, moves the mouse or scans for you; that breaks the manual/passive model and may violate the Terms of Use.
- This is not legal advice and not a guarantee of compliance; check the current GGG Terms of Use yourself. If GGG changes the rules or asks for such tools to stop, respect it and stop using the app.
- If you are not comfortable with this, don't use it.

## Download & install (Windows 10/11 x64)

1. Download `ScorpioNPriceFilterLoot.exe` from the [Releases](../../releases) page (and verify the SHA-256 shown in the release notes if you want).
2. Put it in any folder of your choice and double-click it. It creates the system tray icon and opens the native panel window (WebView2). Data is stored next to the executable (`data\poe2loot.db`, `logs\app.log`).
3. **SmartScreen / antivirus:** the executable is not code-signed yet, so Windows may show "Windows protected your PC" → **More info → Run anyway**. This is a PyInstaller single-file build that reads the clipboard and takes on-demand screenshots; some antivirus engines flag such builds heuristically. Source code is fully public here — build it yourself if you prefer.
4. **Requirements:** Windows 10/11 x64, Microsoft Edge WebView2 Runtime (pre-installed on Windows 11; on Windows 10 the app falls back to your default browser if WebView2 is missing — or pass `--browser`), Path of Exile 2 running in **borderless/windowed** mode, and the **game client in English** (item parsing is English-only; see Limitations).

## How to use

1. In game, use **borderless/windowed fullscreen** with the **client in English**, and open your **standard 12×12 stash tab** (not Quad / Premium 4× / special tabs).
2. Hover an item and press **`Ctrl+Alt+C`** (manual copy). After ~1–3 s the item appears in the panel with its official art, suggested price and tier.
3. Keep dumping loot and copying items; medium/high-value items play configurable sounds (and a short chime when the last pending item finishes).
4. Need another stash in the same session? Click **+** (`Stash 2`, `Stash 3`…) — the `+` button stays in the same place while the stash tabs scroll. Use **Clear stash** to reuse the current one, or **New session** (also in the stash bar) to start a new batch.
5. At the end of the run, check the panel and/or download the **`.md` report**. **New session** clears the session map/items and starts fresh; the league's all-time Top 3 ranking is kept.
6. **Stay updated:** the app checks GitHub Releases in the background, shows a new-version alert with **Update now**, or you can click **Check for updates** in the header. On the first launch of each new version a **What's new** popup summarises the changes.

## Features

- **Stashes per session:** the session starts with Stash 1 (12×12 map); `+` adds Stash 2, 3… with the tabs scrolling inside a fixed lane (the action buttons never move); **Clear stash** empties only the active stash; **New session** (in the stash bar and in Captured items) resets to Stash 1 while keeping the league ranking.
- **Map + rankings + items:** 12×12 map with official clean item art, **Top 3 of the League** (all-time) and **Top 3 of the Session** podiums, and a compact items table with tier icon, suggested price (Ex / Chaos / Div), confidence radar and direct Trade link.
- **Confidence:** low = fewer than 5 valid listings after anti-price-fixer cleanup, or a very wide spread (p25–p75 larger than the median); high = 10+ valid listings with p25–p75 spread ≤ 50% of the median; medium otherwise. PoE2Scout reference commodities are always high.
- **Exchange rates:** Divine / Chaos / Exalted chips with official currency icons; refreshed **on app start** and automatically every **15 minutes** (`↻ Refresh` also works).
- **Themes:** Scorpion (purple + neon blue, default), Ember, Ivory, Obsidian — live preview in Settings, persisted locally.
- **Languages (UI only):** Português (Brasil), English, Español. Item names/bases/rarities stay in English.
- **15 configurable sounds:** 9 real samples from NeverSink's Filter for PoE 2 "Lootfilter Pingy" pack (MIT; WAVs decoded unchanged from the upstream MP3s, license and credits in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)) — defaults: high value = **Treasure**, medium value = **Gold**, analyses finished = **Scan**, app alerts = **Alarm**, 2nd/3rd place = **Elite**, #1 = **Legendary**; **Compass**, **Fortune** and **Whisper** are optional — plus 6 classic synthesized options (Sparkle, Crystal, Three Notes, Bell, Podium, Champion). Volume in 1% steps; Test button for each sound.
- **League selector:** challenge league, Standard, Hardcore, HC league (list from the official Trade API); changing it reloads exchange rates and historical ranking for that league.
- **Markdown report:** per-session summary in the current UI language, saved as `relatorio-poe2-YYYYMMDD-HHMM.md` through the native save dialog.
- **Item art catalog:** bundled `item_catalog.json.gz` (ExileData dump: base/unique → DDS art path, exact stash size, class, variants such as Tournament Mail by implicit). Icons come from the pobredux mirror with poe2db fallback and are cached locally.
- **Automatic updates + What's new:** checks the latest public release on GitHub via the public release page (`/api/state` -> `update`; no GitHub API rate limit), downloads the official `.exe`, verifies its SHA-256, swaps the executable after closing and restarts automatically. **Check for updates** button and new-version alert grouped in the top-left header corner, progress bar in the modal and tray notification. First launch of each version shows a localized **What's new** modal (before the welcome popup when both apply).
- **Local-only:** HTTP panel bound to `127.0.0.1` with Host/Origin validation; no accounts, no telemetry.

## Settings

Open **Settings** in the top-right corner. Everything is stored locally in `data\poe2loot.db` (`settings_json`):

| Setting | What it does |
|---|---|
| Interface language | PT-BR / EN / ES (panel, tray, `.md` report) |
| Theme | Scorpion / Ember / Ivory / Obsidian |
| League | Prices, exchange rates, session and historical podium league |
| Item sounds | High value, Medium value, Analyses finished (toggle, sound, Test) |
| League ranking sounds | New 2nd/3rd place, New #1 (toggle, sound, Test) |
| Volume | 0–100% (1% steps) applied to every sound |

Other tuning lives in `config.yaml` (bundled; a `config.yaml` next to the `.exe` takes precedence): tier thresholds (`junk_below_exalted: 10`, `high_from_divine: 1`), pricing strategy, search budget, timezone and API `user_agent`. If you publish/fork, set your repo URL or contact in `user_agent`.

## Screen resolution & calibration

The map position depends on the in-game stash grid layout:

| Client resolution | Behaviour |
|---|---|
| **2560×1440** | Built-in grid measured live (grid origin `(22, 214)`, 70×70 px cells). Exact. |
| **3440×1440** (21:9 ultrawide) | Built-in grid measured live from a fullscreen test (origin `(21, 167)`, 70.12×70.12 px cells — the stash grid sits ~47 px higher than at 2560×1440). Exact. |
| **1920×1080** | Built-in grid **measured live on a Full HD monitor** (origin `(16.5, 160.5)`, 52.5×52.5 px cells — exactly 0.75× the 1440p reference). Exact. |
| **Other resolutions** (16:9 such as 3840×2160/1600×900, 16:10 such as 2560×1600/1920×1200, 21:9 such as 2560×1080) | Grid is **estimated proportionally by client height** (`scale = height / 1440`, anchored top-left like the reference): e.g. 3840×2160 → ×1.5; 2560×1080 → ×0.75; 2560×1600 → ×1.111. A banner on the map tells you it is estimated; pricing and the items table work normally. |
| **Narrow/portrait windows** where the grid does not fit | No grid: items are still priced, but shown **without a map position** (warning banner on the map). |

You can save an exact grid for any resolution — the app uses it for that client size from then on (stored in `data\poe2loot.db`, key `calibration_json`):

```bash
curl -X POST http://127.0.0.1:8765/api/calibration ^
  -H "Content-Type: application/json" ^
  -d "{\"client_width\":1920,\"client_height\":1080,\"grid_x\":16.5,\"grid_y\":160.5,\"cell_w\":52.5,\"cell_h\":52.5}"
```

(Use `grid_x`/`grid_y` = top-left pixel of the 12×12 grid inside the game client area and `cell_w`/`cell_h` = cell size in pixels; the grid must be 12×12 and fit inside the client area. Inspect the current calibration with `GET http://127.0.0.1:8765/api/state` → `calibration` block: `status` = `exact | scaled | missing | unknown`, `detected`, `profiles`.)

Only the **standard 12×12 stash tab** is mapped. Quad / Premium 4× (24×24) and special tabs (Currency, Gems…) still get prices, but no map position.

## Data sources

| Purpose | Source |
|---|---|
| Prices and listings | Official **Trade2** API (`pathofexile.com/api/trade2`) with persistent rate limit, cache and anti-price-fixer |
| Exchange rates | **PoE2Scout** (`api.poe2scout.com`) |
| Local item catalog (art path + exact stash size + class) | **ExileData** (`data.exiledata.dev`) dump of GGPK data, built by `scripts/build_item_catalog.py` → `src/poe2loot/data/item_catalog.json.gz` (~94 KB: 4,894 bases + 510 uniques + art variants) |
| Item art | `art.pobredux.com/poe2/<dds>.webp` mirror (fallback `cdn.poe2db.tw/image/<dds>.webp|.png`), cached locally in `item_icons` |

No data leaves your machine except those API requests. There is no telemetry.

## Known limitations (v0.8.10 beta)

- **English game client required**: the clipboard parser reads English item text (`Rarity:`, `Item Class:`, modifiers). If you copy an item with the game client in PT-BR / ES / DE / FR, the app blocks with a **warning popup that must be acknowledged** (plus a system alert sound) asking you to switch the game to English — the item is not captured and prices are not parsed for other locales yet.
- **Grid calibration** is exact for 2560×1440, 1920×1080 and 3440×1440; other resolutions (other 16:9, 16:10, 21:9 such as 2560×1080) use a height-based proportional estimate with a banner, and a manual calibration profile can be saved per resolution (see above).
- **Barter currency listings** (`waystone-N`) are not converted → item shows ⚪ with no price.
- **New items after a game patch** may be missing from the bundled catalog until `scripts/build_item_catalog.py` is run; the app falls back to poe2db and then to the in-game crop.
- Prices are statistical suggestions (sell-through price derived from valid listings, not sold-price data) — always check the Trade link before selling.
- The executable is unsigned, and WebView2 is required for the native window (browser fallback available with `--browser`).
- Duplicate copies of the same item appear as separate rows (same fingerprint uses cached prices).

## Development

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -o addopts="" -q
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\python.exe -m poe2loot.app --headless --no-browser --port 8799   # isolated silent test server (no clipboard/sounds/pending)
.\.venv\Scripts\python.exe scripts\smoke_test.py --exe dist\ScorpioNPriceFilterLoot.exe  # safe exe smoke test
```

### Build the executable (PyInstaller onefile, with version metadata)

```powershell
.\.venv\Scripts\python.exe scripts\build_exe.py
```

This writes `dist\ScorpioNPriceFilterLoot.exe` and prints its SHA-256. It embeds `web\static`, `storage\schema.sql`, `data\item_catalog.json.gz` and `config.yaml`, collects `webview`/`pythonnet`/`clr_loader`/`pystray`, and adds Windows file version metadata from `pyproject.toml`.

### Update the item catalog after a game patch

```powershell
.\.venv\Scripts\python.exe scripts\build_item_catalog.py
```

### Project layout

```text
config.yaml                      # league, thresholds, pricing, market, vision thresholds
pyproject.toml                   # deps (core + dev), ruff/mypy/pytest config
src/poe2loot/
  app.py                         # main app: passive clipboard watcher, pricer worker, HTTP API, tray, WebView2
  item_catalog.py                # local art/size catalog lookup (ExileData)
  item_sizes.py                  # size prior (exact catalog size + class/base fallback)
  sounds.py                      # sound catalogs: 9 NeverSink WAVs (MIT) + 6 classic synth options
  updater.py                     # GitHub Releases auto-updater + What's new loader
  i18n.py                        # tray/report strings (PT/EN/ES)
  parser/ market/ pricing/       # EN parser, Trade2/PoE2Scout clients, pricing engine
  ingest/                        # clipboard reader, window probe, vision helpers (all passive)
  storage/                       # SQLite schema + repositories
  web/static/                    # panel (index.html, app.js, i18n.js, styles.css, assets)
  data/item_catalog.json.gz      # bundled catalog
  data/sounds/                   # NeverSink PoE 2 sound pack (ns_*.wav, upstream MP3s, MIT license)
  data/whats_new.json            # localized What's new highlights (pt-BR/en/es)
scripts/build_item_catalog.py    # regenerate the catalog from ExileData
scripts/build_exe.py             # PyInstaller build with version metadata
tests/                           # pytest suite
.github/workflows/               # CI (tests on push/PR) + release build on tags
```

## Support the project — buy the project a coffee

ScorpioN Price Filter Loot is free, open source (MIT), ad-free and telemetry-free. Keeping it working across game patches, testing hardware/UI changes and improving it costs **time and AI tokens** (and coffee).

If it saves you time in game, consider buying me a coffee:

- **Pix (Brazil):** `434d8a88-9bf0-4222-8ccd-a48f7c627d3d` (random/EVP key — does not expose CPF or phone)
- **PayPal (buy the project a coffee — international cards / PayPal balance):** <https://www.paypal.com/donate/?hosted_button_id=N4QCXY2HMHM64>
- **Bitcoin Lightning (off-chain, low fees):** `centralsense19@walletofsatoshi.com` (Lightning address — also shown in the app with a one-click copy button; LNURL is accepted too)

Inside the app, the **☕ Support** button (top right) and the tray menu open the support modal with these options (Pix, Lightning and PayPal). Thank you! ❤

## Contributing

Issues and PRs are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports are much more useful with: version, Windows version, monitor resolution, game client language, `logs\app.log` excerpt (redact anything personal), and the raw copied item text if parsing failed. Never include account names or private data.

## License

Code is released under the [MIT License](LICENSE). Bundled notification sounds come from NeverSink's Filter for PoE 2 ("Lootfilter Pingy", MIT, Copyright (c) 2026 NeverSink) — see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Path of Exile 2, its item art, names and other game assets are trademarks/copyright of Grinding Gear Games and are not covered by this license. See [CHANGELOG.md](CHANGELOG.md) for release history.

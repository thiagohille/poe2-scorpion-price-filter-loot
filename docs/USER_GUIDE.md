# User Guide — ScorpioN Price Filter Loot (PoE 2)

> **Versão em português:** [GUIA_DO_USUARIO.md](GUIA_DO_USUARIO.md) · **README:** [README.md](../README.md) · [README.pt-BR.md](../README.pt-BR.md)

Complete guide to install, use, understand and troubleshoot **ScorpioN Price Filter Loot**: a local, **100% manual/passive** tool that prices your **Path of Exile 2** stash loot in **Exalted, Chaos and Divine**, with a 12×12 map, rankings, item table and a `.md` report.

> **100% manual and player-driven — nothing is automated.** You organize your stash, hover the item and press `Ctrl+Alt+C` yourself, read the item's mods/filters and suggested price in the app, decide what to list, list it manually on the official Trade site and vendor for gold whatever you classify as **Junk**. The app never sends input to the game and never plays for you.

> **Important:** this project is **not affiliated with, sponsored or endorsed by Grinding Gear Games (GGG)**. Path of Exile 2 and all game assets belong to GGG. Read [Safety, legality and Terms of Use](#3-safety-legality-and-terms-of-use) carefully before using.

---

## Table of contents

1. [The idea](#1-the-idea)
2. [Who it is for and the benefits](#2-who-it-is-for-and-the-benefits)
3. [Safety, legality and Terms of Use](#3-safety-legality-and-terms-of-use)
4. [Requirements](#4-requirements)
5. [Download and installation](#5-download-and-installation)
6. [Quick start (5 steps)](#6-quick-start-5-steps)
7. [Detailed workflow](#7-detailed-workflow)
8. [Understanding the panel](#8-understanding-the-panel)
9. [How prices are calculated](#9-how-prices-are-calculated)
10. [Settings](#10-settings)
11. [Screen resolution and grid calibration](#11-screen-resolution-and-grid-calibration)
12. [The `.md` report](#12-the-md-report)
13. [Sounds and alerts](#13-sounds-and-alerts)
14. [Item art and catalog](#14-item-art-and-catalog)
15. [Languages](#15-languages)
16. [Where your data lives (privacy)](#16-where-your-data-lives-privacy)
17. [Troubleshooting and FAQ](#17-troubleshooting-and-faq)
18. [Known limitations](#18-known-limitations)
19. [Command line and advanced usage](#19-command-line-and-advanced-usage)
20. [How to report a problem](#20-how-to-report-a-problem)
21. [Credits, license and trademarks](#21-credits-license-and-trademarks)
22. [Support the project](#22-support-the-project)

---

## 1. The idea

After a Path of Exile 2 run, players usually dump loot into several stash tabs and lose a lot of time deciding what is worth selling, keeping or discarding — checking the official Trade price for each item.

**ScorpioN Price Filter Loot** reduces that work to a single gesture:

1. Dump the loot into your **standard 12×12 stash tab**.
2. For each item you want to evaluate, hover it in game and press **`Ctrl+Alt+C`** (the game's own copy-item shortcut).
3. The app reads the clipboard **once**, identifies the item and the stash cell, queries the public market and shows within ~1–3 s:
   - the **suggested price** in Exalted, Chaos and Divine;
   - the **price range** (p25–p75) and **confidence** of the estimate;
   - the **tier**: 🔴 junk (< 10 Ex), 🟡 medium value (10 Ex to < 1 Div) or 🟢 high value (≥ 1 Div);
   - the item drawn on the **12×12 stash map** with official art;
   - a **direct link** to the official Trade search.
4. At the end, check the panel, hear the alerts for valuable items, see the session and all-time league rankings and download a **`.md` report**.

“Dump & Sleep” is the philosophy: you dump the loot and the app does the boring triage and price-reference work — **without automating anything in the game**. Every action in game (copying the item, listing on Trade, selling, buying) remains 100% yours.

---

## 2. Who it is for and the benefits

**Who it is for:**

- Path of Exile 2 players who fill their stash after runs and want to know quickly what is junk, what has medium value and what is a jackpot;
- players in challenge leagues, Standard or Hardcore who want price references for the right league;
- players who like tracking the accumulated value of a session and ranking their best finds.

**Benefits:**

- **Saves time:** no need to open the Trade site, type mods and compare listings item by item; the app suggests price, range and confidence and opens the official search with one click.
- **Instant visual triage:** the 12×12 map with official item art and tier colors shows at a glance where the valuable items are.
- **Safer decisions:** p25–p75 range, confidence, anti-price-fixer cleanup and a link to double-check on Trade before selling.
- **Alerts:** different sounds for high value, medium value, ranking and analyses finished — you can leave the app running while organising your stash.
- **History and report:** Top 3 of the session and all-time Top 3 of the league (persisted across sessions) plus a `.md` report with financial summary and full table.
- **Looks and languages:** four themes (Scorpion, Ember, Ivory, Obsidian), UI in Portuguese, English and Spanish, 15 configurable sounds (9 NeverSink + 6 classic).
- **Privacy and control:** runs 100% locally, no account, no login, no telemetry, no personal data upload; uses only public APIs with cache and rate limiting.
- **Passive and transparent:** open source (MIT) and never sends any input to the game.

---

## 3. Safety, legality and Terms of Use

This section explains, directly and honestly, **what the app does**, **what it never does** and **the boundaries of use** under Grinding Gear Games' (GGG) Terms of Use.

### 3.1 What the app does

- Watches the Windows **clipboard sequence number** every ~0.12 s. When **you manually press `Ctrl+Alt+C`** in game, the clipboard changes and the app reads the copied text **once**.
- Reads the **cursor position** and the **game window rectangle** (client area position/size) to know which stash cell you are hovering.
- Takes **one single screenshot of the game window**, immediately after your key press, only to locate the green footprint highlight on the 12×12 grid and crop the item art.
- Queries the public **Trade** API (`pathofexile.com/api/trade2`) and **PoE2Scout** (`api.poe2scout.com`), and downloads item art from the public catalog mirror, always with local cache and rate-limit handling.
- Stores data locally in SQLite (`data\poe2loot.db`) and logs in `logs\app.log`, next to the executable.
- Starts a local HTTP server on `127.0.0.1:8765` serving only the panel to you (validates `Host` and `Origin`; does not accept external connections).

### 3.2 What the app **never** does

- **Never sends keyboard or mouse input to the game** — no clicks, no cursor movement, no synthetic keys.
- **Never lists, buys, sells or trades items** — no Trade or stash automation.
- **Never auto-hovers, scans periodically or takes continuous screenshots** — screen reading happens only once per manual key press.
- **Never reads game memory, game files, client logs, network packets or game processes** (it only queries the window title/process name to find the game window rectangle).
- **Never installs macros, injects code or modifies the game client**.
- **Never sends data to our servers** — no telemetry, accounts or own backend.

### 3.3 Why this matters for GGG's Terms of Use

GGG's Terms of Use (especially the third-party software/automation clause, commonly referred to as 7c) prohibit “automated software” or bots that interact with the client to automate game actions. Public GGG guidance on third-party tools usually distinguishes:

- **passive reading tools** (overlays, price checkers) that only read clipboard/screen **when the user manually triggers a key** — the category this app belongs to;
- **macros and automation** that act on their own, by timer, in a loop or without manual invocation — forbidden, and **not present in this project**.

The app was designed from day one to stay on the **passive/manual** side:

| Compliance rule | How the app complies |
|---|---|
| Clipboard read only by manual action | Clipboard is read only when its sequence number changes — i.e. when **you** press `Ctrl+Alt+C` in game |
| One-off screen read | **One** game-window screenshot per manual key press, only to find the green footprint and crop the art |
| No input to the game | There is no mouse/keyboard sending code in the app (the early-phase automation code was removed from the public repository) |
| No listing automation | Listing, selling, buying and trading are 100% manual; the app only suggests a price and opens the Trade link |
| No memory/file reading | Uses only clipboard, cursor position, window rectangle and public APIs |

### 3.4 Risks and responsibilities (read!)

- **GGG does not officially endorse or “approve” third-party tools.** There is no zero risk: the Terms of Use may change at any time and their interpretation regarding third-party tools is GGG's.
- **You use it at your own risk.** If GGG changes the rules or asks for such tools to be discontinued, stop using it and respect their decision.
- **Do not combine it with macros/automation.** Any script that presses `Ctrl+Alt+C` automatically, moves the mouse or scans periodically breaks the passive nature and may violate the Terms of Use. The key must be pressed **manually by you**, once per item.
- **This is not legal advice.** This section summarises the project's understanding; check the current Terms of Use on GGG's official website and, if needed, seek legal advice.
- **Not affiliated with GGG.** This is a fan project, not affiliated with, sponsored or endorsed by Grinding Gear Games. “Path of Exile 2” and all game assets are trademarks/copyright of GGG.

### 3.5 Good practices

- Use only the **standard 12×12 stash tab** for the map (Quad/Premium 4× and special tabs are not mapped).
- Keep the **game client in English** (the parser reads English item text).
- Check the **Trade link** before selling; the suggested price is a statistical reference, not a guarantee.
- Do not share your local database (`data\poe2loot.db`) or logs containing personal data in public issues.
- When promoting the project, always describe it as a **passive/manual price check tool**, never as a “bot” or “automation”.

---

## 4. Requirements

| Item | Requirement |
|---|---|
| OS | Windows 10 or 11, 64-bit |
| Game | Path of Exile 2 in **borderless** or windowed mode (the app reads the game window client area) |
| Native window | Microsoft Edge **WebView2 Runtime** (pre-installed on Windows 11; on Windows 10 install the runtime or use `--browser` to open in your default browser) |
| Stash tab | **Standard 12×12 stash tab** for the map/position; Quad/Premium 4× (24×24) and special tabs are still priced but have no map position |
| Client language | **English (EN)** for the item parser |
| Resolution | **2560×1440, 1920×1080 and 3440×1440** have an exact built-in grid; other **16:9** (3840×2160…), **16:10** and **21:9** (2560×1080) resolutions use proportional scaling; other aspect ratios need manual calibration or have no map position |
| Internet | Needed for prices (Trade2), exchange rates (PoE2Scout) and item art (catalog/CDN); cached data can be viewed offline |

---

## 5. Download and installation

### 5.1 Download

1. Go to the GitHub repository **Releases** page.
2. Download `ScorpioNPriceFilterLoot.exe` and, if available, `ScorpioNPriceFilterLoot.exe.sha256`.
3. (Optional but recommended) Verify the SHA-256 hash in PowerShell:

```powershell
Get-FileHash .\ScorpioNPriceFilterLoot.exe -Algorithm SHA256
# compare with the hash in the .sha256 file / release notes
```

### 5.2 SmartScreen and antivirus

The executable is **not code-signed yet**, so Windows may show “Windows protected your PC” on first run:

1. Click **More info**.
2. Click **Run anyway**.

Some antivirus engines may flag the build heuristically because it is a single-file PyInstaller executable that reads the clipboard and takes on-demand screenshots. That does **not** mean the app automates anything: the source code is public (MIT) and you can build it yourself with `scripts/build_exe.py`. If your antivirus blocks it, add an exclusion for the app folder or build from source.

### 5.3 Installing / where to put it

There is no installer: the app is **portable**.

- Put `ScorpioNPriceFilterLoot.exe` in a folder of your choice (e.g. `C:\Games\ScorpioNPriceFilterLoot\`). Avoid `Program Files` (write permissions) and synced OneDrive/Downloads folders.
- On first run the app creates next to the `.exe`:
  - `data\poe2loot.db` — local database (sessions, items, rankings, settings, exchange rates, cache);
  - `logs\app.log` — run log;
  - `data\sounds\` — alert WAV files generated on demand;
  - `data\app.lock` — single-instance lock.
- The `config.yaml` embedded in the `.exe` is the default. If you create a `config.yaml` **next to the `.exe`**, it takes precedence (useful to tune thresholds, budget or `user_agent`).
- To **uninstall**, close the app (tray menu → Quit) and delete the folder. To keep history, back up `data\poe2loot.db`.

### 5.4 First run

- The app creates the **Windows tray icon** (near the clock) and opens the **native panel window**.
- The first launch shows the **Welcome / How to use** popup with the 5 steps; tick “Don't show again” if you like.
- On the **first launch of each new version**, a **What's new** popup appears first with the version highlights; it is shown only once per version (see section 10.1).
- The status pill at the top should read **“Ouvindo o clipboard”** (“Listening to clipboard”).
- Exchange rates are fetched from PoE2Scout **on startup** and refreshed automatically every 15 minutes.
- To reopen the panel after minimising: click the tray icon (or double-click). The tray menu has **Open panel**, **New session** and **Quit**.
- **Note:** closing the native window (X) **quits the app** (the tray icon disappears). While playing, **minimise** the window instead; to quit for good, use **Quit** in the tray menu or close the window.

---

## 6. Quick start (5 steps)

1. Keep the app open (minimised) and the game in **borderless/windowed** mode with the client in **English**.
2. In game, open the **standard 12×12 stash tab**.
3. Hover an item and press **`Ctrl+Alt+C`** (the game's copy-item shortcut).
4. Within ~1–3 s the item appears in the panel with art, suggested price, range and tier; medium/high value items play the configured sound.
5. When done, check the **map**, **rankings**, **result cards** and download the **`.md` report**. In the stash bar, use **+** to add another stash to the same session (the button stays in the same place), **Clear stash** to reuse the current one, and **New session** to start a new batch.

---

## 7. Detailed workflow

### 7.1 Copying items (the main gesture)

- Place the mouse **over the item** in the stash (the game highlights the footprint in green).
- Press **`Ctrl+Alt+C`** — in Path of Exile 2 this copies the item text to the clipboard.
- The app detects the clipboard change, reads the text **once** and records the item in the **active stash** of the current session.
- The item enters as **⏳ Analyzing** and is queued for pricing; within ~1–3 s it becomes 🔴/🟡/🟢/⚪.
- Copying the **same item again in the same cell** updates the record (no duplicate). If the item was moved to another cell and copied again, the new position replaces old rows that overlap in the same stash.
- Copying the same item into **another stash** (e.g. Stash 2) records it separately there.

> **Tip:** the app does not need its own global hotkey or special focus; it watches the clipboard passively. The game can stay focused — that is expected.

### 7.2 If the client is in another language

If you copy an item with the game client in PT-BR/ES/DE/FR, the app cannot parse the text. Instead of silently ignoring it, it **blocks with a warning popup that only closes when you click Got it** and plays a **system alert sound**:

> "Item copiado em pt-BR. Este app só lê e mapeia itens com o cliente do jogo em inglês (English). O item NÃO foi capturado. Mude o idioma do jogo para English e copie o item novamente."

Switch the game language to **English** and copy the item again. You can change/disable the alert sound in Settings → App alerts.

### 7.3 Queue, analysis and rate limits

- The analysis queue runs in the background. Waiting items show **⏳ Analyzing**; failures show the reason (⚠️).
- The official Trade API has request limits. The app **respects and persists** rate limits: if Trade returns 429, processing **pauses and resumes automatically**, and the “No price” card shows `⏳ N pending · waiting for Trade limit MM:SS`.
- Items already priced in any session are reused via fingerprint cache (no extra API calls).
- Default budget is **500 searches per session** (`config.yaml` → `market.budget.search_per_session`).
- When the **last pending item** of the session finishes, the **“Analyses finished”** sound plays (configurable).

### 7.4 Session stashes

- A session starts with **Stash 1**. Page numbers are only your own labels (the app does not know which game tab is open; you keep using the same standard stash in game).
- To analyze another stash in the same batch, click **+** to add **Stash 2, 3…** (the new one becomes active) and keep copying. The **+** button stays fixed while the tabs scroll horizontally.
- **Clear stash** (with confirmation modal) deletes the items of the **active stash only**; the page remains and the historical ranking is untouched.
- **New session** (with confirmation modal; available in the stash bar and in Captured items) ends the current session and starts another: items and stashes reset to an empty **Stash 1**; the **league all-time ranking** is preserved.

### 7.5 At the end of the run

- Check the panel: map, rankings, item table and result cards.
- Download the **`.md` report** (“Baixar relatório .md”): opens the Windows **Save As** dialog and suggests `relatorio-poe2-YYYYMMDD-HHMM.md`.
- Click **New session** when starting another batch (after saving the report if you want to keep it).
- To inspect an item further, use the **“abrir Trade ↗”** link in the table (opens the official Trade search already filtered) to review current listings manually.

---

## 8. Understanding the panel

Page order: **Header → Exchange rates → Session stashes → 12×12 map + Rankings/Items → Result cards → Footer**.

### 8.1 Header

- **Status pill** (top left): “Ouvindo o clipboard” (Listening to clipboard) when connected; switches to “Reconectando…” if the local server stops responding.
- **Logo and title:** **Price Filter Loot** (by ScorpioN · 100% manual) + **☕ Support**, **How to use** and **⚙ Settings** buttons.
- **Buttons:** **Como usar** (reopens the welcome popup) and **⚙ Configurações** (opens settings).
- **Check for updates:** **⬆ Check for updates** button in the top-left header corner (grouped with the update alert, away from Settings); queries GitHub, opens the updates modal and, when a newer version exists, highlights the button and shows a compact alert next to it with **Update now**, **Details** and dismiss (section 10.1).

### 8.2 Exchange rate bar

- Three chips with official currency icons:
  - **1 Divine ≈ X Ex (≈ Y Chaos)**
  - **1 Chaos ≈ Z Ex (≈ W Divine)**
  - **1 Exalted = 1 Ex** (base currency, 1:1)
- Title with the current league and source (**PoE2Scout**).
- **↻ Atualizar** button (fetches fresh rates now, bypassing cache) and below it `Auto: every 15 min · next in MM:SS`.
- Rates refresh **on app start**, every **15 minutes**, and when you change league.

### 8.3 Session stashes

- Title, hint `(use + to add another stash in the same session)`, **Stash 1/2…** buttons, **Clear stash** and **+**.
- The active stash is highlighted; the map on the left reads “Map · Stash N”.

### 8.4 The 12×12 map

- Each cell represents one cell of the standard stash tab (12×12). Captured items show the **official art** and an outline colored by tier:
  - 🔴 red = junk; 🟡 yellow = medium; 🟢 green = high value; ⚪ gray = no price; 🟣 purple = analyzing.
- Multi-cell items (e.g. body armour 2×3, boots 2×2, weapon 2×4) occupy the right rectangle; art/crop matches the exact catalog size.
- The map shows only the items of the **active stash**. Items without a position (uncalibrated resolution or capture without a cell) appear in the table but not on the map.
- Hovering an item on the map shows a themed **tooltip**: thumbnail, name/base/rarity/ilvl, tier, suggested price + equivalents, size (e.g. 2×4), stash/cell, p25–p75 range and confidence.
- Legend under the map: Junk, Medium, High, No price, Analyzing.

### 8.5 Top 3 of the League (historical)

- The **3 most valuable items** ever seen in the current league (suggested price), persisted in the database **across sessions**.
- Only updated when an item is priced successfully; **New session** does not clear it.
- New #1 / new 2nd or 3rd place can play dedicated sounds (configurable).

### 8.6 Top 3 of the Session

- The **3 most valuable items of the current session**; resets on **New session**.
- 2nd–1st–3rd podium layout with medals, official art, name/base and price.

### 8.7 Captured items table

Compact table with columns: **Tier · Item · Suggested price · Confidence · Trade**.

- **Tier:** SVG icon (trash = Junk, coin = Medium, money bag = High, `?` = No price, hourglass = Analyzing) + translated label. Error states show the reason.
- **Item:** 64×64 thumbnail + name (rarity colour), base/rarity/ilvl and `Stash N · (col,row) · WxH`.
- **Suggested price:** value in the display currency (Ex below 1 Div, Div from 1 Div up) + equivalents in Ex/Chaos/Div + p25–p75 range (when there is a sample).
- **Confidence:** 3-dot radar + label:
  - 🟢🟢🟢 **High**: 10+ valid listings and spread `(p75−p25)/median ≤ 0.5` (or a commodity priced from the PoE2Scout reference rate);
  - 🟡🟡⚪ **Medium**: 5+ valid listings with spread between 0.5 and 1.0;
  - 🔴⚪⚪ **Low**: fewer than 5 valid listings after cleanup or spread > 1.0 (very wide price spread);
  - `—` for pending items. Hover for the explanation.
- **Trade:** “abrir Trade ↗” link opening the official filtered Trade search for that item.
- Items with no price appear as **No price** (⚪) with the reason (e.g. unconvertible barter currency, no listings).

### 8.8 Result cards

Below the grid: **Total estimate** (Ex + Chaos/Div equivalents), **Junk** (< 10 Ex), **Medium value**, **High value** (≥ 1 Div) and **No price** (with pending/error count, Trade rate-limit countdown or “✓ all analyzed”).

### 8.9 Calibration banner on the map

When the client resolution is not one of the exact grids (2560×1440, 1920×1080, 3440×1440), a banner may appear above the map:

- **“Detected WxH resolution · map grid estimated by scaling 2560x1440…”** — proportional grid (status `scaled`);
- **“Resolution WxH has no map calibration (reference 2560x1440)…”** — no map position (status `missing`).

See [Screen resolution and grid calibration](#11-screen-resolution-and-grid-calibration).

### 8.10 Footer

`ScorpioN PoE 2 Price Filter Loot - 2026 · v0.9.1` (the year is fixed; the version comes from `/api/state` and follows the app version).

---

## 9. How prices are calculated

The suggested price is a **statistical estimate** based on real official Trade listings, not a guaranteed sale value. The Trade shows **asking prices** (active listings), not completed sales; so the app cleans the sample and suggests a **sell-through price** nearer the lower third of the range instead of the typical asking median.

1. **Item identification:** the English parser extracts class, rarity, name, base, ilvl, properties (including weapon physical/elemental damage and critical hit chance, which are not treated as mods), requirements and modifiers (including tiers and roll ranges). For magic/normal items without a base line, the catalog infers the base from the name.
2. **Query building:** the engine picks a strategy per family:
   - **unique** (name + base, then base); **rare** (same base type first — `type` + rarity + mods with per-slot weights and ~80% similarity; life leech outweighs mana leech on weapons — with a total-defence band of ~75%-133% for armour pieces and a total-DPS band of ~75%-133% for damaging weapons; only falls back to the broad category if the same base has no usable listings); **waystone** (by tier); **tablet** (treated as rare); **commodity** (currencies via PoE2Scout reference rate or market); **gem** (type + level). Se a busca estrita retorna pouco, o motor relaxa filtros em escada (ex.: 4 mods → 3 → 2 @ 60% → base). Local armour/weapon mods (e.g. `+# to Armour`, `#% increased Armour`, `#% increased Attack Speed`) use the matching Trade2 `(Local)` stat so filters match listings.
3. **Fetching:** Trade2 search with `status: any` (includes offline sellers' listings, like the in-game Market), price ascending and collapse by account; fetches up to 2 batches of 10 listings sampled across the first ~50 results (from cheapest to priciest in that range, not just the 10 cheapest). Search/listing caches last 10 minutes.
4. **Anti-price-fixer / suspicious-listing cleanup:**
   - collapses listings by seller (keeps the cheapest listing per account);
   - ignores listings older than **5 days** when there is enough recent sample (otherwise keeps them with a note and forces low confidence);
   - removes outliers by IQR × 1.5 (trimming both very low bait listings and unrealistic high asks);
   - for rares with strength ranking the median/p25 anti-price-fixer floor is not applied (it was discarding legitimate cheap asks, e.g. 1 Ex on weak items); for the other families (e.g. uniques) a **2% of p25** floor drops absurd lowball bait listings (e.g. 1 Ex on a 100 Ex item). IQR × 1.5 still removes extreme outliers.
5. **Suggested price (`balanced` strategy, default):** for rare items, the app scores each comparable listing's mods with the same per-slot weights and computes a smoothed **strength rank** for the item in the sample. The price starts at **p25** and climbs up to 25% of the way to the median proportionally to that rank (`price = p25 + 25% × rank × (median − p25)`): a weaker item stays at p25; a strong item reaches the classic `p25 + 25% × (median − p25)`. The price therefore always sits inside p25–p75 and never inherits the top of better listings. When strength is unavailable (e.g. listings without explicit mods), it falls back to `p25 + 25% × (median − p25)`. `quick_sale` uses p25 and `patient` uses p75 (configurable in `config.yaml`).
6. **p25–p75 range:** these are the 25th and 75th percentiles of the **clean listing sample** (25% of valid listings are below p25 and 25% are above p75) — the real market spread, not an invented margin. Use it to choose between selling fast (near p25), fair (suggested) or waiting (near p75).
7. **Conversion:** base currency is Exalted; the session exchange rate (PoE2Scout) converts to Chaos and Divine; values = 1 Divine are displayed in Divine, below that in Exalted, with equivalents in all three currencies.
8. **Confidence:** calculated only from the final clean sample (`n` and spread), never from the number of query relaxations: high (10+ listings and spread ≤ 0.5), medium (5+ and spread ≤ 1.0) or low (fewer than 5 listings or spread > 1.0). If recent listings are insufficient and older ones are kept, confidence is forced to low.
9. **Failures / no price:** barter-currency listings (e.g. `waystone-10`) are not converted → **No price**; items without enough listings also show **No price**, with the reason.

> **Important:** PoE 2 prices move fast (especially at league start). Use the **abrir Trade** button to review current listings before selling or buying.

## 10. Settings

Click **⚙ Configurações** (Settings) at the top right. Changes are saved in `data\poe2loot.db` (`settings_json`) and apply to this PC only.

| Setting | Values | What it does |
|---|---|---|
| **Interface language** | Português (Brasil), English, Español | Translates panel, tray and `.md` report; item names/bases/rarities stay in English |
| **Panel theme** | Scorpion (purple + neon blue, default), Ember (brown/gold), Ivory (light), Obsidian (dark) | Live preview; closing without saving reverts |
| **League for price evaluation** | List loaded from the official Trade (e.g. current league, Standard, Hardcore, HC league) | Used for prices, rates, session and historical podium; changing it reloads exchange rates |
| **High value (🟢)** | on/off, sound selector, **Test** | Sound alert for items ≥ 1 Div |
| **Medium value (🟡)** | on/off, sound selector, **Test** | Sound alert for items between 10 Ex and < 1 Div |
| **Analyses finished** | on/off, sound selector, **Test** | Single chime when the last pending item finishes |
| **New 2nd/3rd place** | on/off, sound selector, **Test** | Sound when an item enters/rises in the league Top 3 |
| **New League #1** | on/off, sound selector, **Test** | Special champion sound for a new all-time first place |
| **Master volume** | 0–100% (1% steps) | Applies to all sounds |

- The click/sound you hear when pressing `Ctrl+Alt+C` comes from the **game itself**; the app only plays its configured sounds after pricing/ranking.
- The default league comes from `config.yaml` (`Conquerors of Wraeclast` in the current version); when the game gets a new league, update the league in the panel.
- **Advanced tuning (`config.yaml`):** tier thresholds (`pricing.junk_below_exalted`, `pricing.high_from_divine`), strategy (`balanced`/`quick_sale`/`patient`), mod similarity/top_k, minimum samples, max listing age, search budget, timezone and API `user_agent`. Place a `config.yaml` next to the `.exe` to override the embedded one; use `config.local.yaml` in the project folder during development for local overrides (do not commit them).

### 10.1 Automatic updates and "What's new"

The app can update itself using only the **public GitHub Releases** (`thiagohille/poe2-scorpion-price-filter-loot`):

- **Automatic check:** on startup (in the background, a few seconds later) and every 6 hours the app queries the latest release; the result is cached for 6 hours. If a newer version exists, a **compact alert in the top-left header corner** appears, grouped with the **Check for updates** button, with **Update now**, **Details** and a dismiss button (the button gets a highlighted dot), plus a Windows tray notification.
- **Manual check:** click **⬆ Check for updates** in the top-left header corner (or open the updates modal). It shows current version, latest version and last check time; you can check again with the **Check for updates** button in the modal.
- **Download & install:** clicking **Update now** downloads the release `ScorpioNPriceFilterLoot.exe`, verifies its **SHA-256** against the published `.sha256` asset, shows progress, writes a small PowerShell helper, closes the app, swaps the `.exe` (keeping an `.old` backup for rollback), starts the new version and deletes the backup.
- **Reliable restart (v0.8.10+):** before starting the new version the script clears PyInstaller's internal variables (`_PYI_*`/`_MEIPASS*`) and sets `PYINSTALLER_RESET_ENVIRONMENT=1`, waiting for both the child process and the parent bootloader to exit. This prevents the “Failed to load Python DLL” error that could appear at the end of an update in older versions (in those cases just click OK and reopen the app; it was already updated).
- **Security:** only `https://github.com/<repo>/releases/download/...` URLs are accepted; it aborts if SHA-256 does not match, if the file does not start with `MZ` (Windows executable) or if it exceeds the size cap. Your `data\poe2loot.db`, external `config.yaml`, icons and sounds are untouched.
- **Development mode / failures:** automatic install only works in the built `.exe`; in Python/browser mode the modal explains that and links to GitHub. Offline, GitHub rate limit or network errors show a friendly message and allow retrying.
- **What's new:** on the **first launch of each version** (tracked in `app_state.last_seen_version`), a **What's new** modal shows the highlights in the UI language (bundled `data/whats_new.json`), with a release link and **Got it** button. If the **How to use** welcome popup is also pending, **What's new** appears first and the welcome opens right after it is closed.
- **Configuration (`config.yaml` -> `update:`):** `enabled`, `auto_check`, `repo` (GitHub owner/repo), `check_interval_hours` (default 6), `timeout_seconds` (default 15). Turning `auto_check` off keeps the manual button.

---

## 11. Screen resolution and grid calibration

The item position on the 12×12 map depends on where the stash grid sits inside the **game client area** (the window without borders). The reference grid was measured live at **2560×1440**:

- origin `(grid_x, grid_y) = (22, 214)` pixels in the client area;
- cell `70×70` pixels (`12×12` cells).

### 11.1 How the app picks the grid

| Client resolution | What the app does | Status |
|---|---|---|
| **2560×1440** | Uses the exact measured grid (origin `(22, 214)`, cell `70×70`) | `exact` |
| **3440×1440** (21:9 ultrawide) | Exact grid measured live from a fullscreen test screenshot (origin `(21, 167)`, cell `70.12×70.12`; the stash sits ~47 px higher than at 2560×1440) | `exact` |
| **1920×1080** | Uses the exact grid **measured live on a Full HD monitor** (origin `(16.5, 160.5)`, cell `52.5×52.5` — exactly ×0.75 of the reference) | `exact` |
| **Other resolutions** (other 16:9, **16:10** such as 1920×1200/2560×1600, **21:9** such as 2560×1080) | **Proportional scaling by client height**: `scale = height / 1440`, with the grid anchored top-left like the reference. E.g. 3840×2160 → ×1.5 → `(33, 321)`, cell `105×105`; 2560×1080 → ×0.75 → `(16.5, 160.5)`, cell `52.5×52.5`; 2560×1600 → ×1.111 → cell `77.78×77.78` | `scaled` (banner on the map) |
| **Manual profile saved** for that resolution | Uses the exact saved values | `exact` |

**About proportions:** the game UI scales with the window **height**, but the stash's vertical position can vary with aspect ratio (at 3440×1440 it sits ~47 px higher than at 2560×1440). Therefore the app uses exact live-measured grids for 2560×1440, 1920×1080 and 3440×1440, and `scale = height / 1440` as an **estimate** (`scaled`, with a banner on the map) for other resolutions where the grid fits (other 16:9, 16:10 and 21:9 such as 2560×1080). Caveats:

- **Popup size / UI scale / visual mods:** game options or overlays that change UI size can shift the grid; save a manual profile in that case.
- **If the `scaled` banner shows on 16:10 or 21:9 (e.g. 2560×1080):** check whether positions line up; if they are offset, save a manual calibration profile (section 11.2) or send a fullscreen screenshot of the open stash so we can measure and embed the exact grid for that resolution.
- **Narrow/portrait windows** where the grid does not fit: items are still priced, but have no map position.
- **Real-world validation:** 1920×1080 (×0.75 proportion) and **3440×1440 (21:9)** were measured live and embedded as exact grids (status `exact`); at 3440×1440 the grid sits at `(21, 167)` with `70.12×70.12` cells (higher than the 1440p reference). 3840×2160 (4K, 16:9) and 2560×1080 (21:9) remain estimates (`scaled`) until validated. Always check the banner: if it shows `scaled`, the position is estimated; if it warns about no calibration, use manual calibration.

### 11.2 Saving a manual calibration (advanced)

With the app running, send a `POST` to `http://127.0.0.1:8765/api/calibration`:

```powershell
$body = @{
  client_width  = 1920
  client_height = 1080
  grid_x        = 16.5
  grid_y        = 160.5
  cell_w        = 52.5
  cell_h        = 52.5
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8765/api/calibration" `
  -ContentType "application/json" -Body $body
```

- `grid_x`/`grid_y`: top-left pixel of the 12×12 grid inside the **game client area** (coordinates relative to the window, 0,0 at the top-left of the client area).
- `cell_w`/`cell_h`: width/height of one cell in pixels.
- The grid must be 12×12 and fit inside the client area; the response includes `calibration_saved` and the current state.
- Inspect current state: `GET http://127.0.0.1:8765/api/state` → `calibration` (`status`, `detected`, `reference`, `profiles`).
- The profile is stored in `data\poe2loot.db` (`app_state.calibration_json`) and applies to that client resolution from then on.

**Summary for Full HD and 4K:** 1920×1080 (×0.75) and 3840×2160 (×1.5) already work by proportion. The banner stays visible until an exact grid is measured/embedded for that resolution.

---

## 12. The `.md` report

- The **Download `.md` report** button opens the native **Save As** dialog in the WebView2 window and suggests `relatorio-poe2-YYYYMMDD-HHMM.md` (local date/time).
- Works for the current session, **before or after** clicking New session (the report is generated at click time).
- Contents (in the UI language):
  - title “Relatório da Sessão” / “Session Report” / “Informe de la Sesión”, league, date/time, financial summary in Ex/Chaos/Div and counts;
  - tier groups (🔴 Junk, 🟡 Medium, 🟢 High value) with name/base/rarity, size, stash/cell, suggested price, p25–p75 range, confidence and Trade link;
  - no-price/pending items and errors.
- Open the `.md` in any editor, VS Code, GitHub, or convert to PDF/HTML if you want to share it. Check for personal data before sharing (the report only contains your game session data).
- In `--browser` mode (no WebView2), the browser handles the download itself.

---

## 13. Sounds and alerts

The catalog has **15 sounds**: 9 real samples from the **"Lootfilter Pingy"** pack of **NeverSink's Filter for PoE 2** (MIT License, Copyright © 2026 NeverSink; audio tags "Lootfilter Pingy" / Vestige Ouroboros) — including the 6 defaults — plus 6 classic built-in synthesis options. Display names were chosen to fit the assistant's flow (original NeverSink filter role in parentheses). The original MP3s live in `src/poe2loot/data/sounds/upstream/` and are decoded unchanged to 44.1 kHz 16-bit stereo WAV (`ns_*.wav`); the classics are synthesized in Python (16-bit mono). Volume is applied by the app and played through `winsound` on Windows. Credits and full license are in `THIRD_PARTY_NOTICES.md` (plus `LICENSE-NeverSink.txt` / `SOURCES.txt` in the sounds folder).

**NeverSink PoE 2 (defaults + optional):**

| Sound | Displayed name | Role in the pack / app default |
|---|---|---|
| `ns_veryvaluable` | **Lendário / Legendary** (Very Valuable in the filter) | highest value (S tier) — **default for League Top 1** |
| `ns_maybevaluable` | **Tesouro / Treasure** (Maybe Valuable in the filter) | high value (A tier) — **default for high value** |
| `ns_uniques` | **Elite** (Uniques in the filter) | notable value (B tier) — **default for 2nd/3rd place** |
| `ns_currency` | **Ouro / Gold** (Currency in the filter) | regular currency (C tier) — **default for medium value** |
| `ns_highmaps` | **Alarme / Alarm** (High Maps in the filter) | high-tier waystones — **default for app alerts** |
| `ns_leveling` | **Varredura / Scan** (Leveling in the filter) | short leveling ping — **default for analyses finished** |
| `ns_maps` | **Bússola / Compass** (Maps in the filter) | standard waystones — optional |
| `ns_chancing` | **Sorte / Fortune** (Chancing Base in the filter) | Orb of Chance bases — optional |
| `ns_placeholder` | **Sussurro / Whisper** (Placeholder in the filter) | pack test sound — optional |

**Classic synthesis (optional for customization):**

| Sound | Displayed name | Description |
|---|---|---|
| `sparkle` | Brilho / Sparkle | short crystalline ping (C6-G6-C7-E7) |
| `medium` | Cristal / Crystal | two-note E5→B5 chime (mallet + glass) |
| `tritone` | Três Notas / Three Notes | three rising notes C6-E6-G6 |
| `bell` | Sino / Bell | modern A5 bell with body and tail |
| `podium` | Pódio / Podium | rising G-C-E-G motif with bell |
| `champion` | Campeão / Champion | C-E-G fanfare with big final chord |

- Each event has on/off, sound selector and **Test** button in Settings; any of the 15 sounds can be selected for any event. The **App alerts** group controls the warning sound played when something cannot be done (default: **Alarm**).
- Sound order when pricing an item is **tier → ranking → analyses finished**, with small delays so one sound does not cut the other.
- Master volume 0-100% in 1% steps; PCM is scaled in Python and cached in `data\sounds\` next to the `.exe` (`<kind>_v3_<pct>.wav`).
- The other synthesis sounds from previous versions (Coin, Celebration, Divine Orb, Arpeggio, Coin Shower, Alert, Droplet, Kalimba, Vibes, Cascade and Pulse) were removed from the catalog.

---

## 14. Item art and catalog

- The app embeds `item_catalog.json.gz` (~94 KB) generated from the **ExileData** dump (`data.exiledata.dev`): **4,894 bases + 510 uniques** with EN name → DDS art path, **exact stash size** (e.g. 2×3, 1×1), class and **art variants by implicit** (e.g. Tournament Mail `a/b/c` — fire/cold/lightning; the app picks the right variant from the copied item's implicit line).
- Art is downloaded from the `art.pobredux.com/poe2/<dds>.webp` mirror (fallback `cdn.poe2db.tw`) and cached locally in the `item_icons` table, served at `/api/icon/<token>` with a 1-day cache.
- If an item's art is not found, the app falls back to the crop from the game screenshot (when available) or the poe2db icon.
- After a **game patch**, new items may be missing from the catalog: run `scripts/build_item_catalog.py` (needs internet) to regenerate the file; the app also tries to fetch art from poe2db automatically.
- The catalog also defines the **exact size** used to position the item rectangle on the map.

---

## 15. Languages

- **UI:** Português (Brasil), English, Español — selector in Settings; applies to panel, tray, welcome popup, sound names and `.md` report.
- **Items:** names, bases, rarities and modifiers stay in **English** (the parser and Trade use the EN client).
- **Parser:** **English** item text only. PT-BR/ES/DE/FR text is detected and triggers the blocking warning popup + alert sound.
- The interface language is stored in local settings; it does not change the game language.

---

## 16. Where your data lives (privacy)

- **Everything is local** (next to the `.exe`):
  - `data\poe2loot.db` — sessions, items, cached prices, rankings, settings, exchange rates, market cache, cached art;
  - `logs\app.log` — run log;
  - `data\sounds\` — generated WAVs;
  - `data\app.lock` — single-instance lock.
- **Local server:** `http://127.0.0.1:8765` (accepts only local `Host` and blocks cross-site POSTs; does not listen on the network).
- **External requests:** only to the services needed for prices/art:
  - `pathofexile.com/api/trade2` (official Trade);
  - `api.poe2scout.com` (exchange rates);
  - `data.exiledata.dev` (used by the catalog build script, not by the app at runtime);
  - art CDNs (`art.pobredux.com`, `cdn.poe2db.tw`).
- **No telemetry, no login, no personal data upload.** The `User-Agent` sent is generic (`PoE2-Scorpion-PriceFilterLoot/0.8 ...`), following API identification best practices.
- **Backup:** copy `data\poe2loot.db` while the app is closed.
- **Reset data:** close the app and delete/move `data\poe2loot.db` (loses sessions, rankings and settings). To just start a new batch, use **New session** in the panel.

---

## 17. Troubleshooting and FAQ

**Windows showed “Windows protected your PC”.**
That is SmartScreen because the `.exe` is unsigned. Click **More info → Run anyway**, or build it yourself.

**Antivirus blocked/removed the `.exe`.**
Single-file PyInstaller builds that read clipboard/screen are sometimes flagged heuristically. Add an exclusion for the app folder, download again from the official Releases page and verify the SHA-256, or build with `scripts/build_exe.py`.

**It opened a browser tab instead of the native window.**
The WebView2 Runtime may be missing (common on Windows 10), or another app instance is running. Install the **Microsoft Edge WebView2 Runtime** or use `--browser` intentionally. If the app is already running, launching the `.exe` again just opens the existing panel.

**Nothing happens when I press Ctrl+Alt+C in game.**
Check:
1. does the top status say “Ouvindo o clipboard” (Listening to clipboard)? If it says reconnecting, restart the app;
2. was the text actually copied? Try pasting (Ctrl+V) into Notepad — it should start with `Item Class:` or `Rarity:`;
3. is the **game client in English**? If the popup “Item copiado em pt-BR…” appears, click **Got it**, switch the game language to English and copy the item again;
4. is the mouse over the item in an open stash? The game's `Ctrl+Alt+C` only copies with an item under the cursor;
5. check `logs\app.log` next to the `.exe` for details.

**Pressing plain Ctrl+C does nothing in the app — is that normal?**
Yes. The app only accepts text that looks like a PoE 2 item (in English) and ignores any other clipboard content.

**A yellow banner appeared on the map: grid estimated by scaling.**
Your resolution is not one of the exact grids (2560×1440, 1920×1080, 3440×1440); the grid was estimated from the client height. If positions look right, fine; if they look off, save a manual profile (section 11.2). Pricing and the table work regardless of the map.

**A banner says “Resolution WxH has no map calibration”.**
Your window is not 16:9 (e.g. ultrawide) or the detected size is not supported. Items are still priced but have no map position. To get the map, save a manual calibration with `POST /api/calibration` (section 11.2).

**The item appears in the table but not on the map.**
It was probably captured without a detected position (uncalibrated resolution, game on another screen/non-standard window, or cursor outside the grid). The price is still valid. Copy it again with the cursor over the item in the grid to update the position.

**Items in Quad/Premium 4× or special tabs (Currency, Gems) are not on the map.**
Correct: the map is drawn for the **standard 12×12 stash tab** grid. In those tabs items are still priced and listed in the table; only the map position is not mapped.

**An item shows “No price” (⚪).**
It may be an unconvertible barter currency (`waystone-N`), an item with too few listings in the league, a very niche item, or rate limiting. Check the reason on the row and use **abrir Trade** to inspect. The “No price” card shows whether items are still being analyzed or waiting for the Trade limit.

**The “No price” card shows “waiting for Trade limit MM:SS”.**
The official Trade API rate-limited requests. The app respects the limit, sleeps the indicated time and resumes automatically; the countdown is shown in the card. No restart needed; avoid copying dozens of items very quickly at league start.

**The price looks wrong (too low or too high).**
The suggested price is a sell-through price computed from valid listings after anti-price-fixer cleanup — for rares, adjusted by the item's mod strength within the sample (weak items stay at p25 and the price always sits inside the p25-p75 range; the search includes online and offline listings like the in-game Market); listings are asking prices, not completed sales. Rare items with unusual mods may have a small sample (medium/low confidence). Always check the p25-p75 range and the Trade link. If the league is wrong, change it in Settings. If exchange rates look odd, click **↻ Atualizar**.

**I downloaded the `.md` report and the file did not appear.**
In the native window, clicking opens the **Save As** dialog; confirm the destination folder (defaults to Downloads/Documents). In `--browser` mode the download goes to the browser's download folder. If the button does nothing, make sure you are on the current version (WebView2 download support was fixed in v0.6) and check `logs\app.log`.

**I want to change language/theme/league.**
Open **⚙ Configurações**; choose and click **Salvar configurações** (Save settings). The theme previews live; closing without saving reverts.

**How do I start a new batch?**
Click **New session** (in the stash bar or in Captured items) and confirm. To only clear the current stash and stay in the same session, use **Clear stash**.

**Can the app stay open in the tray all day?**
Yes. It only reacts to clipboard changes and refreshes exchange rates every 15 minutes.

**My historical ranking disappeared?**
It is stored per league (`podium_history`). Check that the selected league is the same; **New session** does not clear it, but deleting `data\poe2loot.db` does.

**Where do I report a bug or suggest an improvement?**
See [20. How to report a problem](#20-how-to-report-a-problem).

---

## 18. Known limitations

- **English game client required** for the parser; other languages only raise a warning.
- **12×12 map only for the standard stash tab**; Quad/Premium 4× and special tabs have no mapped position.
- **Calibration:** 2560×1440, 1920×1080 and 3440×1440 are exact (measured live); other resolutions (other 16:9, 16:10 and 21:9 such as 2560×1080) use a height-based proportional estimate, with manual profiles available. Non-default UI scale may require manual calibration.
- **Barter currencies** (`waystone-N`) are not converted → item has no price.
- **Brand-new items** may be missing from the catalog until `scripts/build_item_catalog.py` is run (or the poe2db/screenshot fallback is used).
- **Duplicates:** copying the same item into different cells creates separate rows (price is reused from cache).
- **Price is a statistical estimate**; always double-check the Trade link.
- **The `.exe` is not code-signed** (SmartScreen/antivirus may complain).
- **WebView2** is required for the native window; browser fallback with `--browser`.
- **Trade rate limits** may delay items at peak times/league start.
- **`.md` report** is plain Markdown; no native CSV/XLSX export in this version.

---

## 19. Command line and advanced usage

Normal use: double-click the `.exe`.

Command-line options (diagnostics/development):

```powershell
.\ScorpioNPriceFilterLoot.exe --browser                 # open the panel in your default browser instead of WebView2
.\ScorpioNPriceFilterLoot.exe --port 8799               # use another local port (default 8765)
.\ScorpioNPriceFilterLoot.exe --config C:\path\config.yaml
.\ScorpioNPriceFilterLoot.exe --headless --no-browser   # isolated silent test server: no window/tray, clipboard, sounds or auto-pending
```

Development CLI (with the Python environment installed):

```powershell
.\.venv\Scripts\python.exe -m poe2loot doctor --offline        # environment/config diagnostics
.\.venv\Scripts\python.exe -m poe2loot parse <file.txt>        # test the parser on an item text
.\.venv\Scripts\python.exe -m poe2loot price --file <item.txt> # price via CLI (offline/online)
.\.venv\Scripts\python.exe -m poe2loot rates                   # query exchange rates from PoE2Scout
```

Local panel APIs (for integrations/scripts):
`GET /api/state`, `GET /api/report.md`, `GET /api/icon/<token>`, `POST /api/settings`, `POST /api/rates/refresh`, `POST /api/stash/select`, `POST /api/stash/add`, `POST /api/stash/clear`, `POST /api/session/new`, `POST /api/sound/test`, `POST /api/calibration`. All require a local `Host`; POSTs require same-origin (or no `Origin`, for CLI tools).

---

## 20. How to report a problem

Open a GitHub **issue** using the bug report template. Include:

- app version (footer or `/api/state` → `version`) and how you ran it (native `.exe`, `--browser`, or `python -m poe2loot.app`);
- Windows version, monitor resolution, game display mode (borderless/windowed) and **client language**;
- stash tab type (standard 12×12, Quad, special);
- what you did, what happened and what you expected (screenshots/recordings help a lot);
- relevant excerpt of `logs\app.log` (redact personal data);
- if it is a parsing/pricing issue, the raw copied item text.

**Never paste** account names, e-mails, tokens or personal data. For security issues (e.g. local server), use the repository's private **Security Advisories** channel.

---

## 21. Credits, license and trademarks

- **Project:** ScorpioN Price Filter Loot (PoE 2) — idea, design, brand and direction: **ScorpioN**; AI-assisted development.
- **Code license:** **MIT** (see [LICENSE](../LICENSE)).
- **Game assets:** Path of Exile 2, names, art, icons and trademarks belong to **Grinding Gear Games** and are **not** covered by the MIT license. This project is not affiliated with, sponsored or endorsed by GGG.
- **Data and services:** thanks to the community for maintaining public services such as **PoE2Scout** (`api.poe2scout.com`), **ExileData** (`data.exiledata.dev`) and art mirrors; and to GGG for the public Trade APIs.
- **This guide version:** v0.9.1 (public beta).

> **Final reminder:** use the tool in a **passive, manual** way — press `Ctrl+Alt+C` yourself, item by item. Do not combine it with macros, scripts or any automation. Good luck with your drops! 🎁

---

## 22. Support the project

This app is **free, ad-free, account-free and telemetry-free**. Keeping it working after every game patch, testing resolutions and UI changes, answering issues and improving the code costs **time and AI tokens** (and coffee, of course).

If it saved you time (and a few Exalted), consider supporting the project:

- **Pix (Brazil):** `434d8a88-9bf0-4222-8ccd-a48f7c627d3d` (random/EVP key — does not expose CPF, CNPJ or phone) — shown in the app's support modal with a **Copy** button; the app also accepts e-mail, CPF/CNPJ or phone keys.
- **PayPal (buy the project a coffee — international donors / cards or PayPal balance):** <https://www.paypal.com/donate/?hosted_button_id=N4QCXY2HMHM64> — the PayPal button in the modal opens the link in your default browser. A Brazilian PayPal account receiving international payments has fees and currency conversion; check the rates in your PayPal dashboard.
- **Bitcoin Lightning (off-chain, low fees):** `centralsense19@walletofsatoshi.com` (Wallet of Satoshi Lightning address; the LNURL `lnurl1dp68gurn8ghj7ampd3kx2ar0veekzar0wd5xjtnrdakj7tnhv4kxctttdehhwm30d3h82unvwqhkxetww3exzmrnv4h8xef38yuevf2u` of the same wallet also works). The address is shown inside the app's support modal with a **Copy** button. The donation happens on the Lightning Network, off-chain, with low fees; open it in a Lightning wallet app or paste the address into a compatible wallet.

In the panel, the **☕ Support / Apoie** button sits at the top right (and a link is also shown in the footer); the Windows tray menu has **☕ Support this project**. The modal shows the configured options: **Pix** and **Lightning** with a Copy button, plus **PayPal** (opens in your default browser). The app does not process payments or receive any of your data — the donation happens entirely on the platform you choose.

Thank you for your support! ❤

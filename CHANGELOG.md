# Changelog

All notable changes to **ScorpioN Price Filter Loot** are documented here.
Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [SemVer](https://semver.org/).

## [0.9.1] - 2026-01-02 (public beta)

- **Pricing correctness audit (Grim Cloak / Gale Road / Agony Stride): fixed four systemic holes that made rare prices diverge from the in-game Market:**
  - **All listings (status `any`) instead of online-only:** the Trade2 query filtered `status: online`, which hid offline sellers' listings and shrank samples severely (Gale Road: 5 online listings vs **207** with status `any`; the better Rune Spark at 2 Ex was absent). The default query status is now `any`, matching the in-game Market.
  - **Local stat IDs fixed:** armour/weapon local mods (`+# to Armour`, `#% increased Armour`, `+# to maximum Energy Shield`, `+# to Evasion Rating`, `#% increased Evasion/Attack Speed`, Accuracy, Block) were canonicalized to the **global** stat IDs, so stat-filtered searches returned 0 results and the ladder fell back to `base + rarity`. They now map to the `(Local)` stat IDs for the matching item slots (armour pieces/offhands vs weapons) and to global IDs on accessories.
  - **Property sections are parsed line-wise and never become fake mods:** added `Runic Ward` → `defences["ward"]` (equipment filter `ward`) and `Grants Skill`/waystone properties; one unknown property line no longer rejects the whole block (Grim Cloak had `Quality`/`Armour: 766`/`Runic Ward: 361` parsed as explicit mods, inflating its strength score and disabling its defence band). `(augmented)` attributes in `Requires:` are parsed too.
  - **Price/range consistency and robustness:** the strength adjustment now gives `p25 + 25% x smoothed_rank x (median - p25)` (weak item → p25; strong item → the classic `p25 + 25%` toward median), so the suggested price always stays inside p25–p75; it requires at least `min_samples` scored listings and forces low confidence when old listings are kept due to insufficient recent sample. Fetch sampling is spread across the first ~50 price-sorted results instead of only the cheapest 20; search/fetch caches last 10 minutes and are cleared on pricing-model changes; cached valuations are reused only within the same session.
  - **Pricing model v7 — podium reset once:** cached v6 valuations are recalculated when items are copied again; the league podium resets once on the first start of v0.9.1 and is rebuilt only from v7 prices.
- **Validation (live, Conquerors of Wraeclast; 1 Div = 373.88 Ex, 1 chaos = 20.84 Ex):** Grim Cloak **30 Ex** (range 20.84–104.21 Ex, 4 mods @ 80%, local armour stats + `ar 574..1022`/`ward 270..482`; was 167 Ex); Gale Road **2 Ex** (range 2–20.84 Ex, junk; matches the 2 Ex Rune Spark; was 42 Ex); Agony Stride **16 Ex** (range 12.92–72.95 Ex; was 1 Ex outside the displayed 67.7–364.7 Ex range); Ghoul Edge **1 Ex** (range 1–4.5 Ex; was 342 Ex in v0.8.10).
- **Tests:** 189 passing (local stat mapping, Runic Ward/Grants Skill/augmented requirements, status `any`, spread fetch sampling, curved price inside range, stale-sample confidence, cache invalidation on model change and current-session valuation reuse); ruff/mypy/JS clean.

[0.9.1]: ../../releases/tag/v0.9.1

## [0.9.0] - 2026-01-02 (public beta)

- **Pricing model v6 - rare items are now compared by real item strength, not only matching minimum mods:**
  - **Weapon DPS band:** rare weapons with parsed damage now add `equipment_filters.dps` at 75%-133% of the item's total DPS (same band ratio as defences). A 105.75 DPS Bladed Spear no longer gets compared with 200+ DPS weapons just because they share two mods.
  - **Strength-ranked `balanced` price:** the Trade2 fetch now keeps each listing's explicit mod descriptions (`Listing.explicit_mods`); the engine scores them with the same per-slot weights/factors used for the user's item and picks the price at the price percentile equal to 75% of the item's strength percentile in the clean sample (weakest -> cheapest valid listing; median -> ~p37.5; strongest -> p75). Listings without explicit mods fall back to the previous `p25 + 25% x (median - p25)` formula.
  - **Cheap legitimate listings are no longer discarded for rares:** the median/p25 anti-price-fixer floor is skipped for rare items with strength ranking (it was dropping genuine 1 Ex asks when comparables were stronger, more expensive items); IQR x 1.5, seller collapse and the 5-day age filter still apply. For other families the floor is anchored to p25 (2% of p25) instead of the raw median.
  - **Pricing model bump v5 -> v6:** cached v5 valuations are not reused (recopy items to reprice). The league podium resets once on the first start of v0.9.0 and is rebuilt only from v6 valuations.
- **Validation (live, Conquerors of Wraeclast; 1 Div = 370.81 Ex, 1 chaos = 20.82 Ex):** Ghoul Edge 342 Ex -> **1 Ex (junk)**; Agony Stride 95 Ex -> **1 Ex (junk)**; Gale Road 139.5 Ex -> **9 Ex (junk)**; Wrath Knell 128.9 Ex -> **6 Ex (junk)**; Dusk Ram 15.7 Ex -> **1 Ex (junk)**.
- **Tests:** 184 passing (new weapon DPS-band, strength-rank pricing, no-floor, scoring/description and listing parity tests; fixtures `rare_bladed_spear_ghoul_edge.txt`, `rare_boots_agony_stride.txt`); ruff/mypy/JS clean.

[0.9.0]: ../../releases/tag/v0.9.0

## [0.8.10] - 2026-12-29 (public beta)

- **Fixed "Failed to load Python DLL ...\\_MEI...\\python313.dll" after automatic update (reported by tester Bruno):** during an in-app update the old onefile child process launched PowerShell which started the new executable. On Windows the new process inherited PyInstaller's internal environment variables (`_PYI_ARCHIVE_FILE`, `_PYI_APPLICATION_HOME_DIR`, `_PYI_PARENT_PROCESS_LEVEL`, `_PYI_SPLASH_IPC`), and because the target executable path/archive name is the same, the new bootloader treated itself as a child of the **old** extraction and tried to load `python313.dll` from the old `%TEMP%\\_MEI...` folder, which the old bootloader had already deleted. The app closed with that error; reopening manually worked (new extraction + What's new).
- **Updater fix (`src/poe2loot/updater.py`):** `launch_updater` now starts PowerShell with a sanitized environment (`update_launch_env()` removes every `_PYI_*`/`_MEIPASS*` variable and sets `PYINSTALLER_RESET_ENVIRONMENT=1`, PyInstaller's official switch to force a fresh extraction). The generated PowerShell script also clears those variables defensively and sets `PYINSTALLER_RESET_ENVIRONMENT=1` before `Start-Process`. The script now waits for **both** the child PID and the PyInstaller parent/bootloader PID (`parent_pid`) to exit before swapping/starting the new exe, avoiding races with old temp cleanup.
- **Transition fix (`scripts/build_exe.py`):** after PyInstaller build, the single bootloader occurrence of `_PYI_ARCHIVE_FILE` is renamed to `_PYI_ARCHIVE_FILX`. That makes a v0.8.10 executable ignore stale environment inherited from **old** updaters (v0.8.9 and earlier), so updating from those versions to v0.8.10 should restart normally as well. The new updater/parent/child flows use the renamed key consistently.
- **No pricing or podium changes:** `PRICING_MODEL_VERSION` remains `5`; league podium is not reset by this patch.
- **Tests:** 176 passing — `tests/test_updater.py` covers env sanitization/reset var, script env cleanup lines, dual-PID wait (child+parent) and PowerShell script generation; ruff/mypy/JS clean.

[0.8.10]: ../../releases/tag/v0.8.10

## [0.8.9] - 2026-12-29 (public beta)

- **Exact 3440×1440 ultrawide calibration:** measured live from a full-resolution 3440×1440 game test screenshot (stash open, tester on 21:9 WQHD). The 12×12 stash grid is at **x=21, y=167 with 70.12×70.12 px cells** (grid spans ~841 px). The previous height-based estimate assumed the 2560×1440 reference position `(22, 214, 70, 70)`; at 3440×1440 the stash actually sits **~47 px higher**, which shifted map rows up by one cell in the tester's captures (columns matched). Added `(3440, 1440)` to `BUILTIN_CALIBRATIONS` (status `exact`, no estimated-grid banner). Resolution table/docs updated; other 21:9 (2560×1080), 16:10 and other 16:9 resolutions keep the proportional estimate.
- **Not validated/promoted:** 2560×1080 and 4K/16:10 remain estimates with the banner until live-tested.
- **No pricing or podium changes:** `PRICING_MODEL_VERSION` remains `5`; league podium is unchanged by this patch.
- **Tests:** 175 passing (ultrawide calibration/cursor tests updated to exact `(21, 167, 70.12, 70.12)`); ruff/mypy/JS clean.

[0.8.9]: ../../releases/tag/v0.8.9

## [0.8.8] - 2026-12-29 (public beta)

- **Root-cause investigation of the "ghost background app" (sounds after closing):** the two background processes seen in the task list (no window/tray, still pricing items and playing sounds) were **test/smoke instances launched during validation from temporary folders**. The smoke command copied `poe2loot.db` without its WAL file, so the copy rolled back to an older snapshot with 24 pending session items; the exe was launched with `--headless --no-browser`, which still started `ClipboardWatcher`, the pricing worker, automatic pending processing and sounds (`data/sounds`), and was started twice (07:27 UTC and 07:31 UTC) while the user's real app was closed. A separate test confirmed that killing the PyInstaller bootloader parent in Task Manager leaves the Python child running (API still alive), and that a WebView2 failure fell into an invisible `while True` loop.
- **Headless/test mode is now silent and isolated:** `--headless` does not start the clipboard watcher, does not start the pricing worker/pending watchdog/rates/update loops, does not auto-process pending items and mutes every sound path (including delayed timers and the test-sound route). New `scripts/smoke_test.py` runs the exe from a temp folder with a fresh DB (or a consistent SQLite backup via the backup API, including WAL), uses `--headless`, waits for `/api/state` and kills the process tree.
- **Single instance hardened:** in addition to `data/app.lock`, a per-session Windows named mutex (`Local\ScorpioNPriceFilterLoot`) blocks a second copy even from another folder/exe (a headless second copy exits silently without opening a browser). The lock file is opened in append mode instead of truncating it.
- **Shutdown/lifecycle hardened:** added a PyInstaller parent-process watchdog (if the bootloader parent is killed, the child shuts down and exits); `run_native` fallback no longer uses an invisible infinite loop (it opens the browser and stays only while the tray thread exists, or exits); tray failures are logged and exit; `AppState.shutdown()` is idempotent and stops audio; all exit paths use a hard `_force_exit`; startup/shutdown/window-close/headless events are logged with PID/PPID/version.
- **Not a pricing change:** `PRICING_MODEL_VERSION` stays `5`; the league podium is not reset again by this patch (podium model v4 → v5 reset remains as in v0.8.7).
- **Tests:** 175 passing — new `tests/test_lifecycle.py` (muted app, shutdown silences timers, idempotent shutdown, headless start without workers/pending pricing, global single-instance lock, second-instance headless behavior); ruff/mypy/JS clean.

[0.8.8]: ../../releases/tag/v0.8.8

## [0.8.7] - 2026-12-29 (public beta)

- **Pricing audit fixes (Dusk Ram / Torment Club and Gale Road / Veteran Sabatons):**
  - **Weapon properties are no longer parsed as mods:** the parser now recognizes `Cold Damage:`, `Fire Damage:`, `Lightning Damage:` and `Critical Hit Chance:` lines as item properties (weapon elemental damage and crit chance), instead of turning them into fake explicit modifiers without a `stat_id` (e.g. `Cold Damage: 17-32 (cold)` was duplicating `Adds 17 to 32 Cold Damage` in `top_mods` and warnings).
  - **Leech mods ranked properly:** weapons now score `life_leech` above `mana_leech` (and leech lines no longer count as generic damage), so `Leeches 9.4% of Physical Damage as Life` is included in the query ladder instead of losing an alphabetical tie to mana leech. This moved Dusk Ram from a weak 2-mod query (`cold + mana leech`) to `cold + life leech` and from **353 Ex to ~10 Ex**.
  - **Anti-price-fixer floor lowered from 25% to 2% of the raw median:** the high floor was discarding legitimate cheap asks on low-value items (e.g. 1–5 Ex listings on Gale Road, 1–3 chaos on Dusk Ram) and inflating the median. IQR × 1.5 still removes extreme low/high outliers and duplicate sellers are still collapsed. Gale Road went from **44 Ex to ~8 Ex** (junk).
  - **Wider total-defence band:** `defence_band_ratio` (default **0.75**, i.e. 75%–133% of the item's total defence) replaces the fixed 0.80 ratio (80%–125%), so comparable items slightly stronger than the item are included (e.g. Rune Spark with 248 Armour / 225 Evasion now fits the band for Gale Road's 192/174); low bases still stay isolated from endgame bases (Bone Raiment 106 ES band is 79–142).
  - **Wide samples get low confidence:** `confidence_from_summary` now returns **low** when `(p75−p25)/median > 1.0`, instead of calling very wide samples medium. UI tooltips (PT/EN/ES) and docs updated.
  - **Pricing model v5 / podium reset:** `PRICING_MODEL_VERSION` bumped from `4` to `5`, so cached v4 valuations are recalculated on the next copy and `podium_history` is cleared once on the first start of v0.8.7 (then only v5 valuations seed the ranking — league ranking resets together with the pricing change).
- **Validation:** live Trade tests on 2026-12-29: Dusk Ram **10.42 Ex** (16 valid of 20, low confidence, `rare:2 mods @ 60%`, Torment Club, cold + life leech) and Gale Road **8.45 Ex / junk** (11 valid of 18, low confidence, `rare:3 mods @ 70%`, Veteran Sabatons, defence band `ar 144..256` / `ev 130..232`). New fixtures `rare_mace_dusk_ram.txt` and `rare_boots_gale_road.txt` plus parser/scoring/statistics/engine/query tests; **168 tests passing**, ruff/mypy/JS clean.

[0.8.7]: ../../releases/tag/v0.8.7

## [0.8.6] - 2026-12-29 (public beta)

- **League podium reset with pricing model v4:** when the pricing model changes (upgrading to `PRICING_MODEL_VERSION = "4"`), `AppState` now clears `podium_history` once and stores `podium_model_version` in `app_state`, because old entries were computed with the unfair pre-v0.8.5 comparisons (mixed bases / inflated values).
- **Seeding ignores old valuations:** `_seed_podium_history` only imports session items whose `valuation_json.details.pricing_version` equals the current `PRICING_MODEL_VERSION` (4), guarding malformed JSON with `json_valid`; old v2/v3 session items no longer repopulate the league ranking. New valuations on v0.8.5+ populate the podium normally.
- **Tests:** 163 passing — new `test_seed_podium_history_ignores_old_pricing_models` and `test_pricing_model_change_clears_podium_history_and_reseeds_current_only`; existing podium tests use current-version valuations.

[0.8.6]: ../../releases/tag/v0.8.6

## [0.8.5] - 2026-12-28 (public beta)

- **Fixed rare pricing mixing different base types (second audit case: Wrath Knell, Wrath Sceptre):** rare gear queries now search the **same base type first** (`query.type` = item base type, no `category`) through the full mod ladder (4 mods @ 80% → 3 → 2 → base + rarity), and only fall back to the broad category (`armour.chest`, `weapon.sceptre`, …) when the same base has **no usable listings at all**. A base with even a few real listings is priced from those instead of being overridden by a larger sample of other/endgame bases. The broad fallback keeps the total-defence band (v0.8.4) for armour pieces.
- **Audit details:** valuations now store `details.query_scope` (`base_type` or `category`) and `details.base_type` alongside `defence_filters`, mods and attempt label.
- **Example corrected:** Wrath Knell (Wrath Sceptre, ilvl 68, 141 Spirit) had been priced at **2.3 Divine Orbs** (green) from five mixed high-end sceptres (Rattling/Shrine/Omen, ilvl 80–82, 2–5 div); cheap same-base listings (1 chaos / 20 chaos Wrath Sceptre, 1–4 Ex) had been dropped as old (>5 days) or below the price-fixer floor. Now the Wrath Sceptre base is queried directly; the same-base comparables drive the price (expected junk/cheap range, to be confirmed live).
- **Pricing model v4 / cache:** `PRICING_MODEL_VERSION` bumped from `3` to `4`, so v3 cached valuations are ignored and recalculated on the next copy.
- **Tests:** 161 passing — new fixture `rare_sceptre_wrath_knell.txt`, new engine tests `test_rare_wrath_sceptre_queries_same_base_not_category`, `test_rare_category_fallback_only_when_base_has_no_listings`, `test_rare_base_result_blocks_category_fallback_even_with_few_samples`; existing rare/tablet/cache tests updated for same-base queries and pricing version 4.

[0.8.5]: ../../releases/tag/v0.8.5

## [0.8.4] - 2026-12-28 (public beta)

- **Fixed rare armour overpricing from comparing different bases:** the rare-gear query only filtered category + rarity + mods, so a low-base item (e.g. **Empyrean Ward**, Bone Raiment, 106 Energy Shield) was matched against endgame bases (Vile Robe, Flowing Raiment, Sacramental Robe, 400+ ES, ilvl 79–83) just for sharing four mods — inflating its suggested price. Now `rare_like_query` accepts `equipment_filters` and the engine adds a **total-defence band** built from the parsed item defences (`defence_equipment_filters`: `armour`→`ar`, `evasion`→`ev`, `energy_shield`→`es`, `ward`→`ward`), with min = floor(value × similarity_ratio) and max = ceil(value / similarity_ratio) (80%–125% for the default 0.80 ratio). Jewellery, tablets and items without parsed defences are unchanged.
- **Explainability:** valuations now store `details.defence_filters` (e.g. `{"es": {"min": 84, "max": 133}}`) alongside the matched mods and attempt label, so audits can see the defence band used.
- **Cache invalidation:** `PRICING_MODEL_VERSION` bumped from `2` to `3`; cached valuations with `pricing_version: 2` are ignored and recomputed on the next copy (previous sound/pricing fixes remain).
- **Tests:** 158 passing — new `tests/test_pricing_engine.py::test_rare_low_base_body_armour_uses_es_band` (fixture `rare_body_armour_low_base.txt`, the Empyrean Ward copy), `tests/test_queries.py::test_rare_like_query_equipment_filters_and_defence_bands`; existing boot/tablet/cache tests assert the new defence bands and pricing version 3.

[0.8.4]: ../../releases/tag/v0.8.4

## [0.8.3] - 2026-12-28 (public beta)

- **Fixed "limit of GitHub queries reached" (`limite de consultas do GitHub atingido`) when checking for updates:** the updater no longer relies on the unauthenticated GitHub REST API (`api.github.com`, limited to 60 requests/hour per IP). `fetch_latest_release` now resolves the latest release through the public `https://github.com/<repo>/releases/latest` redirect (reading the tag from the final `/releases/tag/<tag>` URL), verifies both release assets and reads the exact `.exe` size with `HEAD` requests on the download URLs (`Content-Length`), and only calls the API as a fallback if the public page fails unexpectedly. `published_at` is read from the release page (best effort).
- **Error handling preserved:** 404 -> no public release; 403/429 -> friendly rate-limit message (only if both public page and API fallback are limited); missing asset, invalid tag, invalid repository and out-of-GitHub download URLs keep their clear errors. The "the release is a draft/prerelease" message remains on the API fallback.
- **Users on v0.8.1/v0.8.2:** their built-in updater still uses the API; if it is rate-limited, wait for the window to reset (about 1 hour) or download v0.8.3 manually from the Releases page. From v0.8.3 on, update checks no longer consume the API quota.
- `whats_new.json` gained a **0.8.3** entry (PT/EN/ES); READMEs, user guides and version bumped to 0.8.3; **156 tests passing** (`tests/test_updater.py` covers the public-page flow without API calls, API fallback, asset validation, rate-limit errors and invalid tags).

[0.8.3]: ../../releases/tag/v0.8.3

## [0.8.2] - 2026-12-28 (public beta)

- **New sound pack — NeverSink's Filter for PoE 2 custom sounds (MIT):** notification sounds now come from NeverSink's PoE 2 filter sound pack (`(STYLE) CUSTOMSOUNDS` folder, pinned upstream commit `1fc5b3ab99644388263fc991f832d9fac24a1f5d`; audio tags album "Lootfilter Pingy", artist "Vestige Ouroboros"; MIT License, Copyright (c) 2026 NeverSink). The 9 original MP3s are bundled untouched in `src/poe2loot/data/sounds/upstream/` and decoded unchanged to 44.1 kHz 16-bit stereo WAV (`src/poe2loot/data/sounds/ns_*.wav`); license/source files live beside them and in `THIRD_PARTY_NOTICES.md`.
- **Catalog of 15 sounds (with app-friendly names):** 9 NeverSink samples renamed to fit the assistant's flow — `ns_veryvaluable` **Lendário / Legendary** (Very Valuable), `ns_maybevaluable` **Tesouro / Treasure** (Maybe Valuable), `ns_uniques` **Elite** (Uniques), `ns_currency` **Ouro / Gold** (Currency), `ns_highmaps` **Alarme / Alarm** (High Maps), `ns_leveling` **Varredura / Scan** (Leveling), `ns_maps` **Bússola / Compass** (Maps), `ns_chancing` **Sorte / Fortune** (Chancing Base), `ns_placeholder` **Sussurro / Whisper** (Placeholder); ES: Legendario, Tesoro, Élite, Oro, Alarma, Brújula, Suerte, Escaneo, Susurro — plus the 6 classic synthesized options kept for customization: `sparkle` (Brilho / Sparkle), `medium` (Cristal / Crystal), `tritone` (Três Notas / Three Notes), `bell` (Sino / Bell), `podium` (Pódio / Podium) and `champion` (Campeão / Champion), byte-for-byte identical to the previous approved versions. All other synthesized sounds (Coin, Celebration, Divine Orb, Arpeggio, Coin Shower, Alert, Droplet, Kalimba, Vibes, Cascade and Pulse) were removed.
- **New defaults (all distinct):** high value = `ns_maybevaluable` (Tesouro / Treasure), medium value = `ns_currency` (Ouro / Gold), analyses finished = `ns_leveling` (Varredura / Scan), app alerts = `ns_highmaps` (Alarme / Alarm), 2nd/3rd place = `ns_uniques` (Elite), League Top 1 = `ns_veryvaluable` (Lendário / Legendary). Bússola, Sorte and Sussurro remain optional, as do the 6 classics.
- **Volume and cache:** volume is applied by scaling the PCM in Python and cached per volume in `data/sounds/<kind>_v3_<pct>.wav`; `sound_defaults_version` bumped to 4.
- **Automatic settings migration:** settings saved before v4 with the old synthesis keys (sparkle/medium/tritone/bell/podium/champion or removed keys) migrate once to the new NeverSink defaults; explicit valid choices saved on v4 (NeverSink or classic options) are preserved.
- Local audition page `dist/sons_preview/index.html` with all 15 sounds (not shipped). 155 tests passing; version stays **0.8.2** (unreleased at this point).

## [0.8.1] - 2026-12-28 (public beta)

- **Update controls grouped in the header-left:** the **⬆ Buscar atualização** button moved out of the Settings side and now lives in the top-left hero slot together with the compact new-version alert, laid out in two rows: **"Nova versão vX disponível · Detalhes"** and **"Atualizar agora · Buscar atualização"** (plus dismiss), replacing the old full-width banner above the rates bar.
- **"Ouvindo o clipboard" moved next to the stash capture:** the status pill now lives in the active stash map title (`Mapa · Stash N`), right above the map where clipboard capture happens.
- `src/poe2loot/data/whats_new.json` gained a **0.8.1** entry (PT/EN/ES), so the first launch of this version shows the What's new modal.
- 154 tests passing; docs/screenshots updated.

[0.8.1]: ../../releases/tag/v0.8.1

## [0.8.0] - 2026-12-28 (public beta)

### Automatic updater (GitHub Releases)
- **Check for updates:** new **⬆ Buscar atualização / Check for updates** button in the header opens the updates modal and queries the latest public GitHub release (`/repos/thiagohille/poe2-scorpion-price-filter-loot/releases/latest`).
- **Background auto-check:** runs a few seconds after startup and every 6 hours (result cached for 6 hours); when a newer version exists, a themed **update banner** appears with **Atualizar agora**, **Detalhes** and dismiss, the header button gets a highlight dot and a Windows tray notification is shown.
- **One-click install:** downloads `ScorpioNPriceFilterLoot.exe` + `.sha256`, verifies **SHA-256**, validates HTTPS GitHub release URLs and the `MZ` executable header, shows progress, then a small PowerShell helper waits for the app to exit, swaps the executable (with `.old` backup for rollback), restarts the new version and cleans up. Data/config/sounds are preserved.
- **Safe fallback:** automatic install is only available in the `.exe` build; dev/browser mode and network/GitHub errors show a clear message plus the release link. New config section `update:` (`enabled`, `auto_check`, `repo`, `check_interval_hours`, `timeout_seconds`).
- **New API endpoints:** `POST /api/update/check`, `POST /api/update/install`, `POST /api/update/dismiss`, `POST /api/whats-new/ack`; `/api/state` exposes `update` and `whats_new`.

### "What's new" on first launch of each version
- New localized **What's new** modal (PT/EN/ES) built from bundled `src/poe2loot/data/whats_new.json`, shown once per version (`app_state.last_seen_version`). When the welcome **How to use** popup is also pending, **What's new** appears first and the welcome follows after closing it.
- Includes release link on GitHub and **Entendi / Got it** button; bars/dots and progress theming follow the active theme.

- 154 tests passing (new `tests/test_updater.py` covering release parsing, SHA-256 verification, script generation, state/caching, routes, UI wiring and What's new data).

[0.8.0]: ../../releases/tag/v0.8.0

## [0.7.1] - 2026-12-28 (public beta)

- **Wider Settings modal:** `.settings-modal` now uses `min(800px, 96vw)` and the sound selector column has a fixed width, so labels/hints fit on one line and the selects and **Test** buttons are aligned across all sound rows.
- **Themed horizontal scrollbar for stash tabs:** when many stashes overflow the bar, the scrollbar now follows the active theme (gradient track/thumb using the theme accent colors: purple→cyan on Scorpion, gold on Ember, brown/gold on Ivory, silver on Obsidian) instead of the default white Windows scrollbar.
- **Footer fixed:** now reads `ScorpioN PoE 2 Price Filter Loot - 2026 · v0.7.1` — year updated to **2026** and the version is rendered dynamically from `/api/state` (`state.version`), so it always matches the running app instead of the old fixed `v0.6`.
- 143 tests passing.

[0.7.1]: ../../releases/tag/v0.7.1

## [0.7.0] - 2026-12-28 (public beta)

### Pricing: realistic sell-through price (p25 + 25% toward median)
- **New default `balanced` formula:** `p25 + 25% × (median − p25)` of the clean sample instead of the asking median. Trade listings are **asking prices, not completed sales**; in wide/stale markets the suggestion now sits in the lower third of the range (about 20-30% lower on the historic 30+ test items), ahead of the competition and much closer to what actually sells. Tight markets remain close to the median.
- **Stale listings:** listings older than **5 days** (was 7) are dropped when enough recent sample exists.
- **Cache invalidation by pricing version:** valuations store `pricing_version = 2`; cached valuations from older versions are ignored and recalculated automatically.
- **p25-p75 range** documented as the real spread of the cleaned listing sample (not an invented margin).
- Anti-price-fixer cleanup retained: seller collapse, 25% of raw median floor for bait listings, IQR × 1.5 outlier fence, 2 batches of 10 cheapest online listings.

### Stash toolbar
- **Fixed `+` button:** stash tabs now live in a dedicated horizontally scrollable lane; the **Nova sessão / Limpar stash / +** actions stay pinned on the right and the `+` never shifts when stashes are added. The active tab auto-scrolls into view (also on window resize).
- **New session in the stash bar:** added next to **Limpar stash** (kept in Captured items too), opening the same themed confirmation modal.
- Help / "How to use" step 5 and PT/EN/ES texts updated for the new toolbar.

### Modern sounds overhaul
- **All 12 sounds re-synthesized** with a modern engine: FM/additive mallet, glass and pluck voices, detuned pads, filtered noise, multi-tap low-pass reverb and soft saturation — no square/8-bit waves.
- **New intuitive names** (PT / EN / ES): Brilho / Sparkle, Cristal / Crystal, Moeda / Coin, Sino / Bell, Celebração / Celebration, Orbe Divino / Divine Orb, Arpejo / Arpeggio, Chuva de Moedas / Coin Shower, Pódio / Podium, Campeão / Champion, Três Notas / Three Notes and **Alerta / Alert** (replacing "Toque Clássico", "Alerta do Sistema", "Chime Clássico", "Fanfarra Clássica" etc.).
- **New Alert sound** designed to actually alert: three rising double pulses (E5→B5) with sub body and crisp attack; remains the default for blocked-action notices.
- **WAV cache versioned** (`_v2_` in filenames) so old cached sounds are not reused after the synthesis update.
- 143 tests passing (new test for pricing-version cache invalidation; updated pricing expectations).

[0.7.0]: ../../releases/tag/v0.7.0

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

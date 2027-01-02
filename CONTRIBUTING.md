# Contributing

Thanks for helping improve **ScorpioN Price Filter Loot**! Issues and pull requests are welcome.

## Ground rules (compliance)

This project is deliberately **passive and read-only**. Contributions must keep it that way:

- **Never** send synthetic keyboard/mouse input to the game, click, move the cursor or automate listing/trading.
- **Never** read game memory, game process files or game logs; never run continuous screenshots or timed screen scans.
- Screen access is limited to **one on-screen read per manual `Ctrl+Alt+C`** (plus on-demand captures explicitly triggered by the user).
- Only use the public Trade2 API and PoE2Scout, respecting their rate limits and with an identifying `User-Agent`.
- PRs that add bots, auto-listing, auto-hover scanning, memory reading or macro automation will be closed.

## Development setup (Windows, Python 3.13)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Before opening a PR, make sure all checks pass:

```powershell
.\.venv\Scripts\python.exe -m pytest -o addopts="" -q
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\mypy.exe
node --check src\poe2loot\web\static\app.js
node --check src\poe2loot\web\static\i18n.js
```

If you change static files (`src/poe2loot/web/static`), `storage/schema.sql`, `data/item_catalog.json.gz` or `config.yaml`, rebuild the executable to verify:

```powershell
.\.venv\Scripts\python.exe scripts\build_exe.py
```

Smoke test the frozen executable headless (in a temporary folder with a copy of the exe and a DB copy, so you don't touch your real data):

```powershell
.\ScorpioNPriceFilterLoot.exe --headless --no-browser --port 8799
# in another terminal:
curl http://127.0.0.1:8799/api/state
```

## Where to start

- `src/poe2loot/parser/` — English clipboard parser and Trade stats canonicalization.
- `src/poe2loot/pricing/` — pricing engine, strategies, statistics/confidence.
- `src/poe2loot/market/` — Trade2 / PoE2Scout clients, rate limiting, cache.
- `src/poe2loot/app.py` — application state, passive clipboard watcher, capture/calibration, HTTP API, tray/WebView2.
- `src/poe2loot/web/static/` — panel UI (HTML/CSS/vanilla JS, i18n).
- `src/poe2loot/item_catalog.py` + `scripts/build_item_catalog.py` — item art/size catalog (ExileData).
- `tests/` — pytest suite (141 tests).

## Pull request checklist

- [ ] Tests added/updated for behaviour changes; `pytest`, `ruff` and `mypy` are green.
- [ ] UI/i18n changes include PT-BR, EN and ES strings (`src/poe2loot/web/static/i18n.js` / `src/poe2loot/i18n.py`).
- [ ] No personal paths, e-mail addresses, tokens or user databases in the diff.
- [ ] `CHANGELOG.md` updated under an "Unreleased" section for user-facing changes.
- [ ] No automation/input-sending logic added (see ground rules).

## Reporting bugs

Open an issue using the bug template and include:

- app version (footer or `/api/state` `version`) and how you ran it (`.exe` or `python -m poe2loot.app`);
- Windows version, monitor resolution, game display mode and **game client language**;
- what you did, what happened and what you expected;
- the relevant excerpt of `logs\app.log` (redact personal data);
- the copied item text if parsing failed (strip account names/private info).

For security problems (e.g. local HTTP server), please report privately via GitHub Security Advisories instead of opening a public issue.

## GitHub-facing content is English-only

All public GitHub-facing text must be **100% English**: release titles, release notes, commit messages, issues/PR replies and templates. Localized PT-BR/ES strings belong only **inside the app** (i18n, tray/report, `whats_new.json` translations) and in dedicated localized docs files (e.g. `README.pt-BR.md`, `docs/GUIA_DO_USUARIO.md`). Never paste Portuguese UI labels into release notes or other GitHub-facing messages.

## Versioning policy (0.x beta)

The project uses SemVer with a **beta 0.x** cadence, so the minor number is not spent on small fixes:

- **Patch (third number) - `0.8.0` -> `0.8.1`:** small/low-impact changes, UI tweaks, copy/docs, bugfixes. Do **not** bump the second number for these.
- **Patch cap at 10:** the third number stops at **10** (e.g. `0.8.10`); there is no `0.8.11`. When another release is needed after `0.8.10`, bump the minor to **`0.9.0`** (resetting the patch to 0). Example: next release after `0.8.10` must be `0.9.0`.
- **Minor (second number) - `0.7.1` -> `0.8.0`:** relevant new features/behavior (e.g. the automatic updater, the pricing model change), or the next release after the patch reaches 10.
- **`1.0.0`:** only when the app leaves beta.

## Release process (maintainers)

**Batch changes before releasing (from v0.8.10 onward):** do **not** publish a release for every small fix/change. Accumulate small changes on `main` (commits, tests, docs) and publish when a meaningful batch is ready - the next release after `v0.8.10` must be **`v0.9.0`** and should bundle those accumulated changes. While accumulating, keep the last published version/exe untouched (`dist/ScorpioNPriceFilterLoot.exe` stays on the current release) and only bump version/tag/build/publish when cutting the release.

**Exception - pricing correctness is urgent:** any pricing-model fix/audit (wrong or unfair prices, comparables filter, cleaning/statistics, parser fields that affect price) is **crucial and must not wait for a future batch**. Ship it immediately as its own release (observing the versioning policy), bump `PRICING_MODEL_VERSION` when the model changes, update `dist/ScorpioNPriceFilterLoot.exe` + `.sha256`, and apply the corresponding cache/podium reset in the same pass. Do not leave a pricing-model change only on `main` while the released exe/base still runs the old model.

1. Update version in `pyproject.toml` and `src/poe2loot/__init__.py`; update `src/poe2loot/web/static/i18n.js` footer and `CHANGELOG.md`.
2. Commit, tag `vX.Y.Z` and push the tag. The **Release** GitHub Action runs tests, builds `ScorpioNPriceFilterLoot.exe` with `scripts/build_exe.py` and publishes the release with the executable and its `.sha256` file.
3. Optionally update the item catalog first with `scripts/build_item_catalog.py` after a game patch.

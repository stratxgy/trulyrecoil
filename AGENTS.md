# AGENTS.md — Truly Recoil

Persistent instructions for anyone (human or AI) working in this repository.

## Project overview

Truly Recoil is a Python **FastAPI** server + single-page vanilla JS frontend that drives a
**MAKCU** hardware mouse emulator for recoil compensation and rapid fire. It ships with
Rainbow Six Siege and Rust gun presets and includes per-config R6 sensitivity/DPI/FOV
conversion into the baseline recoil values.

- Python 3.10+ (tested on 3.11.9, Windows)
- Runtime deps: `fastapi>=0.129.0`, `uvicorn[standard]>=0.40.0`, `pydantic>=2.12.5`, `makcu>=2.3.1` (`requirements.txt`)
- Dev deps: `pytest>=8.0`, `httpx>=0.27`, `playwright>=1.50` (`requirements-dev.txt`)
- No database, no build step, no JS framework/bundler.

## Architecture

```
truly.py           Entry point: CLI (--host/--port/--token), wiring, uvicorn.run
app.py             FastAPI app factory: REST + WebSocket routes, token auth, static files,
                   debounced SettingsPersister
state.py           Settings (Pydantic) + AppState (thread-safe runtime state), ranges/constants
sensitivity.py     Pure R6 sensitivity/DPI/FOV conversion math + Pydantic profile models
control_loop.py    ControlEngine (recoil loop + rapid-fire loop threads), RecoilCompensator
config_store.py    ConfigStore: validated filenames, locking, atomic JSON writes
mouse/makcu.py     Static wrapper around the `makcu` Python library (connect, buttons, move/click)
static/            index.html, app.js, style.css (frontend; no bundler)
configs/           r6.json, rust.json (game gun presets). settings.json is runtime state (gitignored)
tests/             pytest suite including real-browser Playwright E2E
install.bat        One-click Windows installer: detect Python, create .venv, bootstrap pip, install deps
start.bat          Windows launcher: runs truly.py through .venv\Scripts\python.exe
run.bat            Thin `python truly.py %*` launcher for users with a global install
```

### Runtime data flow

- Browser UI talks to REST endpoints and `/ws`. `/ws` updates recoil/rapid-fire parameters and
  `current_gun`; settings writes are coalesced by `SettingsPersister` (250 ms) and flushed on
  shutdown. Sensitivity profiles are saved via `PUT /sensitivity` for the **current config file**.
- `ControlEngine` runs two daemon threads after FastAPI lifespan startup:
  - recoil/button loop (10 ms target, monotonic clock, dt-scaled `RecoilCompensator` accumulator)
  - rapid-fire loop (own thread so blocking `click_lmb()` never stalls recoil)
  - An `_io_lock` serializes hardware moves and clicks.
- `AppState.get_recoil_scale()` returns `(scale_x, scale_y)`; `process_recoil_tick` multiplies
  raw `pull_down`/`horizontal` values by them. Disabled/absent profile => `(1.0, 1.0)`.
- Current gun (`AppState.current_gun`) is set by the UI when a gun preset is selected and is
  used only for `Auto` optics/baseline zoom selection; it is not persisted to settings.

### Config formats

- Game config files (`configs/r6.json`, `configs/rust.json`): `{gun_name: {pull_down, horizontal,
  horizontal_delay_ms, horizontal_duration_ms}}`. Legacy single-number gun values (e.g. `"gun": 42`)
  must still be read/displayed and preserved by read-modify-write operations.
- `configs/settings.json` (gitignored, generated at runtime): global settings fields +
  `"sensitivity": { "<config file>": {enabled, baseline{...}, user{...}, gun_zooms{...}, trim} }`.
  Missing `sensitivity` or legacy files without it must load fine with conversion disabled.
- File names validated by `^[A-Za-z0-9_\- ]+\.json$`; `settings.json` is reserved and excluded
  from game config listings.

## R6 sensitivity model & baseline assumptions

Formulas (Ubisoft Y5S3+ ADS system, see `sensitivity.py`):

```
hip_deg_per_count = 0.286479 * MouseSensitivityMultiplierUnit * hip_sens
ads_deg_per_count = hip_deg_per_count * (ads_slider * XFactorAiming)
                    * tan(FOVMultiplier[zoom]*vFOV/2) / tan(vFOV/2)
scale = baseline_deg_per_count / user_deg_per_count
```

DPI is **not** part of deg/count; it is only used by the “Match baseline feel for my DPI”
helper (`hip_sens * baseline_dpi / user_dpi`, keeping cm/360 equal). X uses horizontal hip
sens, Y uses vertical hip sens.

Baseline (author's values, do not silently treat assumptions as confirmed):

- 4-4 hipfire, 800 DPI, Advanced ADS 1.0x = 60 / 2.5x = 67
- Windows pointer speed 6/11, Enhance Pointer Precision off
- **Assumed/editable**: vertical FOV 90, aspect ratio 4:3, default INI multipliers (0.02/0.02)
- **Assumed/editable**: baseline scope per gun = ACOG (2.5x) on Attacker guns where available,
  Holo (1.0x) otherwise. Built-in `DEFAULT_ACOG_GUNS` assumes attacker guns and defender
  automatics per current R6 (post Operation High Stakes); per-gun overrides exist in UI.
- **Only calibrated baseline ADS values are 1.0x=60 and 2.5x=67.** Do not invent baseline
  values for other zooms. User-side other zooms default to neutral 50 and are editable.
- Conversion profiles are per config file and disabled by default; Rust/other games are unaffected.

## MAKCU notes

- Official firmware current as of last check via the `makcu-docs` MCP server: **V4.122**
  (published 2026-10-27; newer 4.x builds in lists are test/lab builds).
- V4 uses the binary `MAK_API` framing; text commands used through the Python `makcu` 2.3.1
  library (`create_controller`, `MouseButton`, `.move`, `.press`, `.release`, `.click`,
  button callback/monitoring) are supported. `km.turbo` is V3-only; our dead `set_turbo`
  helper was removed. `km.move` range is -32768..32767 (our deltas are small).
- No physical hardware verification has been done by AI sessions; tests use `tests/fakes.py`.

## Coding conventions

- Python: standard library + existing declared deps only; don't add runtime dependencies
  casually. Use type hints where helpful, module `logging` (not `print`) for diagnostics,
  thread-safe state access via `AppState.lock`, Pydantic validation at boundaries, atomic
  writes via `ConfigStore`. Keep pure logic (sensitivity math, compensator) free of FastAPI
  imports so it is unit-testable. Avoid non-finite floats (NaN/inf) in state/settings.
- Frontend: vanilla JS inside `DOMContentLoaded` in `static/app.js`; DOM updates via
  `textContent`/`value` (avoid innerHTML with user data). Sensitivity form saves on `change`
  via `PUT /sensitivity` with a save queue; sliders send via `/ws`. Preserve the dark theme and
  `#tab-*` / `data-tab` tab pattern. Mobile breakpoints at 420px/340px must stay overflow-free.
- Config edits: preserve legacy formats and unknown gun entries. Never rewrite unrelated
  user values. Any new assumption about game behavior must be documented in README/UI and
  editable.
- Comments/docstrings should explain non-obvious decisions, not narrate code.

## Testing requirements

Always run before committing (from repo root):

```powershell
python -m pytest -q
node --check static/app.js    # if JS changed
```

- Unit/API tests use a fake hardware controller (`tests/fakes.py`) and `tmp_path`; **never**
  mutate real `configs/` files during tests.
- Playwright E2E (`tests/test_e2e_playwright.py`) starts an in-process uvicorn server with a
  temp config copy + fake controller and drives a real headless browser. It prefers installed
  Edge/Chrome channels and falls back to bundled Chromium; if neither is available it skips.
  For a fresh machine run `python -m playwright install chromium` (or rely on Edge/Chrome).
- Installer/launcher checks: test a **clean copy/clone** (no `.venv`, no `settings.json`) in a
  path containing spaces, run from a different working directory with `TRULY_NO_PAUSE=1`
  (hidden test/CI switch that suppresses `pause`). Verify `install.bat` exit 0, `start.bat --help`
  exit 0, live `start.bat` HTTP endpoints, `pip check`, and tests in the clean venv.
- Do not claim physical MAKCU hardware behavior was verified unless it actually was.

## Git workflow

- Repo: `stratxgy/trulyrecoil`; working branch is `recovery` tracking `origin/recovery`
  (`main` is upstream at `d43a957` / origin/main). Do **not** merge into `main`, force-push,
  create tags/releases, or push unrelated pre-existing changes without instruction.
- Keep commits logical and descriptive. Do not commit `.venv/`, `__pycache__/`, `.pytest_cache/`,
  or `configs/settings.json` (all gitignored) or temporary test folders. Run `git status` and
  `git diff --cached` before committing; explicit `git add <paths>` is preferred.
- Commit identity is configured locally in this repo (same author profile as upstream).
- After any change, update `PROGRESS.md` (status/remaining verification) and `CHANGELOG.md`
  when user-visible behavior changes.

## Useful commands

```powershell
python truly.py --help                 # CLI help
start.bat --help                       # launcher through .venv
python -m pytest tests/test_sensitivity.py -q
python -m pytest tests/test_e2e_playwright.py -q
git log --oneline -5
```

# AGENTS.md — Truly Recoil

Persistent instructions for anyone (human or AI) working in this repository.

## Project overview

Truly Recoil is a Python **FastAPI** server + single-page vanilla JS frontend that drives a
**MAKCU** hardware mouse emulator for recoil compensation and rapid fire. It ships with
Rainbow Six Siege and Rust gun presets, per-config R6 sensitivity/DPI/FOV conversion into the
baseline recoil values, and optional deterministic Humanization for movement/timing variation.

- Python 3.10+ (tested on Windows x64: 3.10.22, 3.11.9, 3.12.16, 3.13.18, 3.14.11)
- Runtime deps: `fastapi>=0.129.0,<1.0`, `uvicorn[standard]>=0.40.0,<1.0`, `pydantic>=2.12.5,<3.0`, `makcu>=2.3.1,<3.0` (`requirements.txt`)
- Dev deps: `pytest>=8.0,<10.0`, `httpx>=0.27,<1.0`, `playwright>=1.50,<2.0` (`requirements-dev.txt`)
- Major-version upper bounds are declared to keep installs reproducible while allowing compatible minor/patch updates.
- No database, no build step, no JS framework/bundler.

## Architecture

```
truly.py           Entry point: CLI (--lan/--host/--port/--token/--ssl-*/--verbose), startup banner, uvicorn
version.py         Application version (single source: 2.0.0; /status reports it, UI footer displays it)
app.py             FastAPI app factory: REST + WebSocket routes, token auth, static files,
                   debounced SettingsPersister, sanitized request logging
state.py           Settings (Pydantic) + AppState (thread-safe runtime state), ranges/constants
sensitivity.py     Pure R6 sensitivity/DPI/FOV conversion math + Pydantic profile models
humanization.py    Pure HumanizationSettings model/bounds + deterministic seeded Humanizer
control_loop.py    ControlEngine (recoil loop + rapid-fire loop threads), RecoilCompensator
config_store.py    ConfigStore: validated filenames, locking, atomic JSON writes
mouse/makcu.py     Static wrapper around the `makcu` Python library (connect, buttons, move/click)
static/            index.html, app.js, style.css (frontend; no bundler)
configs/           r6.json, rust.json (game gun presets). settings.json is runtime state (gitignored)
tests/             pytest suite including real-browser Playwright E2E
install.bat        One-click Windows installer: detect Python, create .venv, bootstrap pip, install deps
start.bat          Single supported Windows launcher: no-arg launch shows the native LAN dialog,
                   any CLI arguments skip the dialog and pass through to truly.py
network_prompt.ps1 Built-in Windows PowerShell/WinForms Yes/No dialog (default No, close = No)
requirements.txt   Runtime dependencies
requirements-dev.txt  Test dependencies (pytest, httpx, playwright)
LICENSE.txt        Factual license status (no OSS license declared; do not invent one)
contributors.txt   Contributor attribution
```

### Runtime data flow

- `start.bat` is the single supported launcher. With **no arguments** it first verifies the
  `.venv`/dependencies, then runs `network_prompt.ps1` (native WinForms Yes/No dialog, default
  No via `Button2`, closing counts as No; only `DialogResult.Yes` adds `--lan`) and finally
  launches `truly.py` with `--lan` if Yes. With **any argument** it skips the dialog entirely
  and passes the arguments through (`--lan`, `--host`, `--port`, `--token`, `--verbose`, etc.).
  `PYTHONUTF8=1` is set for Unicode paths. Batch tests that must not block should pass an
  argument (e.g. `start.bat --help`) or automate the native dialog.
- CLI defaults to `--host 127.0.0.1` (local-only); `--lan` (or `--host 0.0.0.0`) opts into LAN
  access. `get_local_ips()` enumerates usable IPv4 addresses (default-route first, then
  hostname-resolved private/public addresses) so the LAN banner shows real reachable URLs and
  never `0.0.0.0`. `--token` enables auth; optional `--ssl-certfile/--ssl-keyfile` serve HTTPS.
  Wildcard binds (`0.0.0.0`/`::`) set `restrict_local_clients=True`; `auth_middleware` and `/ws`
  reject global/public client IPs (403 / close 1008) via `_client_is_local`, allowing loopback,
  private, link-local and shared addresses. Specific `--host` binds that adapter only.
- `version.py` holds `__version__` (`2.0.0`); keep it in sync with `pyproject.toml`,
  `CHANGELOG.md`, `RELEASE_NOTES.md`, README and the static footer in `static/index.html`
  (tested by `tests/test_release.py`). `/status` includes `version`; the UI updates the footer
  from it. `pyproject.toml` `py-modules` and `install.bat` import verification must include
  `humanization`.
- Browser UI talks to REST endpoints and `/ws`. Auth flow: URL fragment `#token=...`
  (or legacy `?token=`/`X-Auth-Token`/`Authorization: Bearer`) is exchanged once by
  `POST /auth` for an `HttpOnly`, `SameSite=Strict` cookie (`Secure` on HTTPS);
  the fragment is stripped with `history.replaceState`. Later REST/WS calls use the cookie.
  `/` (HTML shell), `/static/` and `/auth` are public; all API routes and `/ws` require auth.
- Access logging: uvicorn access log is disabled; `auth_middleware` logs only client, method,
  path and status via `truly.access`, and **only errors by default** (successful requests and
  `/status` 401 polling are suppressed). `--verbose/-v/--debug` enables debug logging and logs
  every request. `TokenRedactingFilter` in `app.py` is attached to root/uvicorn loggers as a
  safety net; tokens must never be logged or echoed in error bodies. `Set-Cookie`/banner URL
  are the only intentional token displays.
- Startup banner (`print_startup_banner` in `truly.py`) is concise: version, active config and
  preset count, localhost URL, and either the `start.bat --lan` hint (default) or all detected
  Network URLs + plain-HTTP/firewall notes when LAN mode is active.
- WS updates recoil/rapid-fire parameters and `current_gun`; settings writes are coalesced by
  `SettingsPersister` (250 ms) and flushed on shutdown. Sensitivity profiles are saved via
  `PUT /sensitivity` for the **current config file**. Global Humanization settings are saved via
  `PUT /humanization` and reset via `POST /humanization/reset`; `GET /humanization` returns the
  profile + bounds metadata. The UI form uses a debounced save queue; validation errors return
  422 with a JSON-safe error body.
- Frontend sync: `init()` awaits `bootstrapAuth()` then `await getStatus()` **before**
  opening `/ws` (so persisted settings are not overwritten by HTML defaults). After any local
  change (`noteLocalChange()` in `sendAll`, toggle button, master toggle), `getStatus`
  ignores in-flight stale responses for synced controls (version + 400 ms suppression).
- `ControlEngine` runs two daemon threads after FastAPI lifespan startup:
  - recoil/button loop (10 ms target, monotonic clock, dt-scaled `RecoilCompensator` accumulator)
  - rapid-fire loop (own thread so blocking `click_lmb()` never stalls recoil)
  - An `_io_lock` serializes hardware moves and clicks.
- `AppState.get_recoil_scale()` returns `(scale_x, scale_y)`; `process_recoil_tick` multiplies
  raw `pull_down`/`horizontal` values by them. Disabled/absent profile => `(1.0, 1.0)`.
- Humanization is global and **disabled by default**. When enabled, `ControlEngine` applies
  movement jitter after sensitivity scaling (multiplying pull-down/horizontal by factors in
  `[1 - pct/100, 1 + pct/100]`, cached and resampled at most once per `variation_interval_ms`,
  default 100 ms) and applies timing jitter to the rapid-fire delay *after* the existing
  fixed/random delay logic (`compute_rapid_fire_delay_ms`) chooses the base delay. It uses
  independent seeded RNG streams for movement/timing, clamps to the normal rapid-fire range,
  and must not change behavior when disabled. Existing `rapid_fire_random_*` settings remain
  backward-compatible and independent. `get_humanization_runtime()` returns `None` when disabled
  (allocation-free fast path) or a lightweight runtime snapshot when enabled.
- Current gun (`AppState.current_gun`) is set by the UI when a gun preset is selected and is
  used only for `Auto` optics/baseline zoom selection; it is not persisted to settings.

### Config formats

- Game config files (`configs/r6.json`, `configs/rust.json`): `{gun_name: {pull_down, horizontal,
  horizontal_delay_ms, horizontal_duration_ms}}`. Legacy single-number gun values (e.g. `"gun": 42`)
  must still be read/displayed and preserved by read-modify-write operations.
- `configs/settings.json` (gitignored, generated at runtime): global settings fields +
  `"sensitivity": { "<config file>": {enabled, baseline{...}, user{...}, gun_zooms{...}, trim} }`
  + `"humanization": {enabled, mode, vertical_jitter_pct, horizontal_jitter_pct,
  timing_jitter_pct, variation_interval_ms, seed}`. Missing `sensitivity`/`humanization` or
  legacy files without them must load fine with conversion and Humanization disabled.
  Humanization bounds: jitter 0–50%, interval 20–1000 ms, seed 0–2147483647; corrupt nested
  fields fall back per field via `HumanizationSettings.from_partial`.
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
  via `PUT /sensitivity` with a save queue; Humanization uses a debounced save queue with
  edit-version guards (`PUT /humanization`, `POST /humanization/reset`); sliders send via `/ws`.
  Preserve the dark theme CSS variables, single system-safe font stack, and `#tab-*` /
  `data-tab` tab pattern (five tabs). Mobile breakpoints at 420px/340px must stay overflow-free,
  including the 320px five-tab row. All controls must remain usable with mouse/touch only
  (sliders, buttons, New Seed; no keyboard-only path). No external font/CDN dependency.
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
  path containing spaces and special characters (e.g. `truly & (test) ! dir`), run from a
  different working directory with `TRULY_NO_PAUSE=1` (hidden test/CI switch that suppresses
  `pause`). Verify `install.bat` exit 0, `start.bat --help` exit 0, live `start.bat` HTTP
  endpoints, `pip check`, and tests in the clean venv. To force a specific Python without
  touching system `py.exe`, set `PATH=<python_dir>;C:\Windows\System32` for the child process.
- Supported Python is 3.10+ (tested 3.10, 3.11, 3.12, 3.13, 3.14 on the same Windows machine
  using standalone builds; no separate physical Windows machines were used). Older Python
  (3.9) must be rejected with a message showing the detected version.
- Security tests (`tests/test_security.py`) cover token redaction in logs, sanitized access
  logs, generic 401 bodies, CLI localhost default and fragment-token banner, and the
  local/private-client restriction for wildcard LAN binds (HTTP + WebSocket). E2E token test
  asserts no token appears in browser request URLs and that the cookie is HttpOnly/Strict.
- Licensing: the original repository has no license file/grant (GitHub API license null);
  `LICENSE.txt` records that fact without inventing a license; preserve contributor attribution
  in `contributors.txt` and README. Official release ZIPs are published by the owner.
- Permitted use: do not add game-memory reading, injection, anti-cheat bypass or
  detection-evasion features; automation is for permitted use and offline fake-controller tests.
- Also test `network_prompt.ps1` syntax with PowerShell and `start.bat` no-arg behavior when
  the dialog is automated (Yes adds `--lan`; No/close keeps localhost; default button is No).
- Humanization tests (`tests/test_humanization.py` + E2E `test_humanization_ui_flow`): defaults
  disabled, bounds/validation incl. non-finite JSON, reproducible seeded movement/timing with
  the fake controller (same seed identical, different seed differs), persistence/restart, legacy
  settings compatibility, Reset to Defaults, and no behavior change when disabled.
- Do not claim physical MAKCU hardware behavior was verified unless it actually was, and
  clearly distinguish simulated tests (e.g. missing Python via restricted PATH) from real
  testing on separate machines.

## Git workflow

- Repo: `stratxgy/trulyrecoil`; working branch is `recovery` tracking `origin/recovery`
  (`main` was upstream at `d43a957` before the v2.0.0 release merge; see `git log`/tags for the
  released state). Do **not** merge into `main`, force-push, create tags/releases, or push
  unrelated pre-existing changes without instruction.
- Keep commits logical and descriptive. Do not commit `.venv/`, `__pycache__/`, `.pytest_cache/`,
  or `configs/settings.json` (all gitignored) or temporary test folders. Run `git status` and
  `git diff --cached` before committing; explicit `git add <paths>` is preferred.
- Commit identity is configured locally in this repo (same author profile as upstream).
- After any change, update `PROGRESS.md` (status/remaining verification) and `CHANGELOG.md`
  when user-visible behavior changes.
- Release ZIPs (e.g. `TrulyRecoil-vX.Y.Z.zip`) must be built from the final tagged commit,
  exclude `.git`, `.venv`, `configs/settings.json`, caches/logs/tests/AI/dev docs, include
  `LICENSE.txt`/`contributors.txt`, and be tested from a fresh extraction in a path with spaces
  and Unicode. Publish the ZIP and SHA-256 checksum together.

## Useful commands

```powershell
python truly.py --help                 # CLI help
start.bat --help                       # launcher through .venv
python -m pytest tests/test_sensitivity.py -q
python -m pytest tests/test_humanization.py -q
python -m pytest tests/test_e2e_playwright.py -q
git log --oneline -5
```

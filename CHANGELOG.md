# Changelog

All notable changes to Truly Recoil since **v1.2.2**.

## v2.0.0 — 2026-12-31

Release highlights: simplified one-click Windows installation (`install.bat` + single `start.bat`
launcher), Rainbow Six Siege sensitivity/DPI/FOV conversion, optional deterministic Humanization,
localhost-only networking by default with an optional graphical LAN prompt and `--lan` flag,
local/private-client LAN restriction, cleaner console output, hardened token/cookie auth, a
consistent dark UI pass with visible version display, and support for Python 3.10-3.14 on
Windows 10/11. See `RELEASE_NOTES.md` for the GitHub release summary.

### Added

- **Rainbow Six Siege sensitivity conversion** (Sensitivity tab + `GET/PUT /sensitivity`):
  - Converts the baseline gun values to the user's hipfire X/Y sensitivity, DPI, ADS mode
    (Standard or Advanced per-scope sliders), vertical FOV, aspect ratio and active optic.
  - Editable baseline settings (FOV 90°, aspect 4:3, ADS 1.0x = 60 / 2.5x = 67, DPI 800, 4-4,
    default INI multipliers) in a collapsible Advanced section; only calibrated baseline ADS
    values are used (no invented values for other zooms).
  - "Match baseline feel for my DPI" helper (keeps cm/360 equal when changing DPI).
  - Per-gun baseline scope defaults (ACOG 2.5x on attacker guns where available, Holo 1.0x
    otherwise) with per-gun overrides; Auto or explicit current-optic selection.
  - Live multiplier readout, converted slider preview, optional trim multiplier, and support
    for custom `MouseSensitivityMultiplierUnit` / `XFactorAiming`.
  - Conversion is stored per game config file and **off by default**; Rust and other games
    are unaffected.
- **Optional Humanization** (Humanize tab + `GET/PUT /humanization`, `POST /humanization/reset`):
  - Global master enable toggle, **disabled by default**; stored in `configs/settings.json` and
    restored on restart. Existing `settings.json` files without it load with Humanization off.
  - **Simple** and **Advanced** settings modes. Simple: movement jitter for both axes, rapid-fire
    timing jitter and seed. Advanced: separate vertical/horizontal jitter, resample interval and
    timing jitter. Mouse/touch usable without a keyboard.
  - Bounded validation: jitter 0–50%, variation interval 20–1000 ms, seed 0–2147483647;
    out-of-range/non-finite values rejected in the UI and API (422); corrupt saved values fall
    back per field to safe defaults.
  - Reproducible integer seed (`default 1337`, New Seed button) with independent deterministic
    movement/timing RNG streams and cached movement factors resampled at most once per interval
    (default 100 ms) — negligible CPU, no new threads or dependencies, reproducible offline
    engine tests with the fake controller.
  - Layers movement variation after sensitivity scaling and timing variation on top of the
    existing fixed/random rapid-fire delay; existing Rapid Fire "Randomize delay" behavior is
    preserved unchanged.
  - **Reset to Defaults** button restores Humanization defaults and disables it without changing
    recoil, rapid fire, sensitivity or gun configs.
- **One-click Windows installer and single launcher**:
  - `install.bat` detects `py -3` / `py` / `python` / `python3` (3.10+), creates/manages a local
    `.venv`, bootstraps pip if needed, installs `requirements.txt` with the venv Python,
    verifies imports, reports old Python versions with the detected version, pauses on failure,
    is safe to re-run, and works in paths with spaces/Unicode/special characters and from any
    working directory.
  - `start.bat` is the only supported launcher (redundant `run.bat` removed). It runs through
    the `.venv` Python, passes all CLI arguments through, gives clear instructions when Python
    dependencies are missing, and treats normal/Ctrl+C exits as clean shutdowns.
- **Graphical network access prompt** (`network_prompt.ps1`): normal no-argument `start.bat`
  launches show a native Windows Yes/No dialog (built-in PowerShell/WinForms, mouse-friendly).
  It explains LAN access, defaults to **No**, treats closing the dialog as No, and only clicking
  **Yes** adds `--lan`. Passing any command-line argument skips the dialog for unattended use.
- **`--lan` switch and LAN address detection**: `--lan` allows phone/tablet access (same as
  `--host 0.0.0.0`) and prints localhost plus all detected usable local IPv4 URLs (default-route
  adapter first, handles multiple Ethernet/Wi-Fi/VPN/virtual adapters). `0.0.0.0` is never
  shown as a browser address. Startup banner includes `Truly Recoil v2.0.0`, config/preset
  count, URLs, plain-HTTP and Windows Firewall hints.
- **Local-only LAN clients**: when listening on all interfaces (`--lan` or `--host 0.0.0.0`/`::`),
  HTTP and WebSocket clients from global/public IP addresses are rejected (403 / close 1008);
  only loopback, private, link-local and shared-address clients are accepted. A specific
  `--host <LAN-IP>` binds only that adapter. Banner notes the restriction.
- **Visible app version**: `/status` reports the application version and the UI footer displays
  it (static value kept in sync with `version.py` by release tests).
- **License/attribution notice**: added `LICENSE.txt` recording that no open-source license was
  declared in the original repository (no license invented); expanded `contributors.txt` with
  Swipez200 (risentrappe) from pull request #4.
- **Clean console logging**: default output is concise; routine successful requests and
  `/status` polling are suppressed; errors/warnings are shown as warnings; `--verbose` / `-v` /
  `--debug` enables debug logging including every request. Uvicorn startup chatter is quiet by
  default. MAKCU connection/disconnection messages appear only on state changes.
- **Optional token auth & CLI options**: `--host` (default `127.0.0.1`, localhost-only),
  `--port`, `--token`, `--ssl-certfile` / `--ssl-keyfile` for HTTPS, `--verbose`. The CLI prints
  a `#token=...` fragment URL; the browser exchanges it once via `POST /auth` for an
  `HttpOnly`, `SameSite=Strict` cookie (Secure on HTTPS). API clients can use standard
  `Authorization: Bearer <token>` (also `X-Auth-Token`; legacy `?token=` remains supported).
  Tokens are never written to access/application logs or auth error bodies; access logs contain
  only client/method/path/status and a redacting filter masks `token=...` as a safety net.
- **MAKCU connection indicator** in the Status card (`makcu_connected` in `/status`).
- **Test suite**: pytest unit/API/engine/storage/security/release tests with a fake controller,
  plus real-browser Playwright E2E tests (desktop full flow, Humanization UI/persistence/reset,
  mobile responsiveness across five tabs, token auth). `tests/test_humanization.py` additionally
  verifies deterministic seeded movement/timing sequences offline. Security tests cover the
  local/private-client LAN restriction.
- Project docs: `AGENTS.md`, `PROGRESS.md`, this changelog, `RELEASE_NOTES.md`, rewritten README.
- `.gitignore` entries for caches, `.venv`, and generated `configs/settings.json` /
  `configs/.tmp-*.json`.
- New R6 gun presets: `scorpion-evo-3-a1` (pull-down 48, horizontal 2) and `spsmg9` (pull-down 39,
  horizontal 5).

### Changed

- **Modular architecture**: backend split into `app.py`, `state.py`, `control_loop.py`,
  `config_store.py`, `sensitivity.py`, `humanization.py`, `version.py`; frontend moved to
  `static/index.html`, `static/app.js`, `static/style.css`.
- **UI consistency pass**: shared CSS variables for theme colors/radii/spacing, one system-safe
  font stack applied to every control (removed the external Google Fonts request), consistent
  button/input/select/toggle styles, focus-visible outlines, consistent spacing utility classes
  (removed scattered inline styles), five-tab responsive grid that fits down to 320 px without
  horizontal overflow, and the new Humanize tab matching the existing dark theme.
- **Recoil accuracy**: movement is dt-scaled with a fractional accumulator (small values such
  as pull-down 1 now move correctly; loop timing jitter no longer changes recoil rate).
- **Rapid fire**: runs on its own thread so clicks never stall recoil compensation; scheduling
  now starts from click start so the click's own duration does not stretch the delay.
- **Settings persistence**: validated per-field (including nested Humanization settings),
  debounced atomic writes, flushed on shutdown; empty toggle-button values (no key) persist
  across restarts; active game config file persists; invalid/missing fields fall back to defaults.
- **Config storage**: filename regex validation, path-traversal protection, case-insensitive
  default-config protection, `settings.json` excluded/reserved, gun save/delete atomic under a
  lock, case-insensitive `.json` extension handling.
- **UI**: "No key" option for rapid fire toggle key; empty master toggle displayed correctly;
  readable validation errors; responsive layout fixes for small screens (≤420px / ≤340px);
  initial load awaits `/status` before opening the WebSocket so persisted settings are not
  overwritten by HTML defaults; stale poll responses are ignored briefly after local edits.
- **Network defaults**: binds to `127.0.0.1` by default (not exposed to LAN/public); LAN access
  is opt-in via the graphical prompt or `--lan` / `--host 0.0.0.0`. Plain-HTTP limitations and
  HTTPS options (built-in TLS flags or Caddy/nginx reverse proxy) are documented in the README.
- **Python support**: Python 3.10+ documented in README and package metadata with classifiers
  for 3.10-3.14; tested on Windows 11 Pro x64 with Python 3.10.22, 3.11.9, 3.12.16, 3.13.18 and
  3.14.11. `install.bat` reports old Python versions (e.g. 3.9) with clear upgrade instructions.
- **Dependencies**: declared major-version upper bounds for runtime/dev dependencies for more
  reproducible installs while keeping Python 3.10-3.14 compatibility.
- **MAKCU wrapper**: uses logging, clears stale button states on connect, disconnects a newly
  created controller if monitoring setup fails, logs repeated reconnect failures once.
- **Rust presets tuned**: assault rifle pull-down 40 -> 50, mp5a4 35 -> 38, HMLMG pull-down
  42 -> 50 and horizontal 13 -> 20.
- README rewritten for v2.0.0 with fair-play/permitted-use notice, installation, LAN/firewall,
  auth/HTTPS, updating, troubleshooting, developer/testing docs, contributor attribution and
  official links.
- Packaging: include `humanization` in `pyproject.toml` modules and `install.bat` import
  verification; release checks cover `LICENSE.txt` and version references.

### Fixed

- Rounding drift in recoil movement (small `pull_down` values previously rounded to zero).
- Wall-clock timing replaced with monotonic clock; tick-rate-dependent recoil.
- Rapid fire blocking recoil and stale rapid-fire toggle-button edge case.
- Non-finite numbers (NaN/inf) accepted through WebSocket/API corrupting movement/validation;
  validation errors for non-finite JSON payloads now return a proper 422 instead of a 500.
- Mobile horizontal overflow in Rapid Fire random range, Settings config-file rows, and the
  tab bar at 320px widths (now five tabs).
- Token exposure via `?token=` in request URLs, access logs, browser history and Referer:
  new fragment-to-cookie flow, sanitized access logs, `TokenRedactingFilter` safety net, and
  generic `{"detail": "Unauthorized"}` error responses.
- Stale `/status` poll responses resetting toggle-key/RF/RMB controls and a page-load race
  where the initial WebSocket message could overwrite persisted settings.
- Unicode/special-character install paths failing during pip/ensurepip bootstrapping on
  non-UTF-8 console code pages — `install.bat` and `start.bat` now set `PYTHONUTF8=1`.
- Default config deletion edge cases and `settings.json` appearing as a game config.
- `install.bat` verification quoting bug for paths with spaces; `!` path safety; pip prompt hang.

### Removed

- `run.bat` (replaced by the single `start.bat` launcher).
- Dead MAKCU helper code (`set_turbo`, `move_mouse_smoothly`, `click_button`, `press_lmb`,
  `release_lmb`, `disconnect`, `StartButtonListener`, `TURBO_BUTTON_NUM`) and duplicated button
  lists in the backend.

### Attribution

- Preserved existing contributors in `contributors.txt`: `secretlay3r` (code cleanup) and
  `blainsage` (firewall port instructions); added `Swipez200 (risentrappe)` (code cleanup,
  pull request #4). Original author: `stratxgy`.

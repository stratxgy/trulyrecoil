# Changelog

All notable changes to Truly Recoil since **v1.2.2**.

## v1.3.0 — 2026-12-30

Release highlights: simplified one-click Windows installation (`install.bat` + single `start.bat`
launcher), Rainbow Six Siege sensitivity/DPI/FOV conversion, localhost-only networking by
default with an optional graphical LAN prompt and `--lan` flag, cleaner console output, hardened
token/cookie auth, and support for Python 3.10-3.14 on Windows 10/11. See `RELEASE_NOTES.md`
for the GitHub release summary.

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
  shown as a browser address. Startup banner includes `Truly Recoil v1.3.0`, config/preset
  count, URLs, plain-HTTP and Windows Firewall hints.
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
  plus real-browser Playwright E2E tests (desktop full flow, mobile responsiveness, token auth).
- Project docs: `AGENTS.md`, `PROGRESS.md`, this changelog, `RELEASE_NOTES.md`, rewritten README.
- `.gitignore` entries for caches, `.venv`, and generated `configs/settings.json` /
  `configs/.tmp-*.json`.
- New R6 gun presets: `scorpion-evo-3-a1` (pull-down 48, horizontal 2) and `spsmg9` (pull-down 39,
  horizontal 5).

### Changed

- **Modular architecture**: backend split into `app.py`, `state.py`, `control_loop.py`,
  `config_store.py`, `sensitivity.py`, `version.py`; frontend moved to `static/index.html`,
  `static/app.js`, `static/style.css`.
- **Recoil accuracy**: movement is dt-scaled with a fractional accumulator (small values such
  as pull-down 1 now move correctly; loop timing jitter no longer changes recoil rate).
- **Rapid fire**: runs on its own thread so clicks never stall recoil compensation; scheduling
  now starts from click start so the click's own duration does not stretch the delay.
- **Settings persistence**: validated per-field, debounced atomic writes, flushed on shutdown;
  empty toggle-button values (no key) persist across restarts; active game config file persists;
  invalid/missing fields fall back to defaults.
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
- README rewritten for v1.3.0 with fair-play notice, installation, LAN/firewall, auth/HTTPS,
  updating, troubleshooting, developer/testing docs, contributor attribution and official links.

### Fixed

- Rounding drift in recoil movement (small `pull_down` values previously rounded to zero).
- Wall-clock timing replaced with monotonic clock; tick-rate-dependent recoil.
- Rapid fire blocking recoil and stale rapid-fire toggle-button edge case.
- Non-finite numbers (NaN/inf) accepted through WebSocket/API corrupting movement/validation.
- Mobile horizontal overflow in Rapid Fire random range, Settings config-file rows, and the
  4-tab bar at 320px widths.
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

- Preserved both existing contributors in `contributors.txt`:
  `secretlay3r` (code cleanup) and `blainsage` (firewall port instructions).

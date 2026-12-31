# PROGRESS.md — Truly Recoil (recovery branch)

_Last updated: 2026-12-30 (pre-release QA pass)_

## Branch / commit state

- Repo: `https://github.com/stratxgy/trulyrecoil` (local remote `origin`)
- Working branch: `recovery` → `origin/recovery` (tracking set)
- Upstream `main`: `d43a957` — untouched; do not merge, force-push, or publish a release without instruction
- Feature/refactor commit (pushed earlier): **`b5cc84705b66f19ff281459d9d1b82c4be6e117f`**
  — “Refactor app architecture and add R6 sensitivity conversion”
- The QA pass documented below adds commits on top of `b5cc847`; the exact tip hash is in
  `git log --oneline -5` / the final session report.
- Working config/attribution files resolved in this QA pass:
  - `configs/r6.json` — added `scorpion-evo-3-a1` (pull 48, horizontal 2) and `spsmg9`
    (pull 39, horizontal 5), plus trailing newline. **Included** in commit (intentional,
    schema-compatible preset additions; validated with JSON parse and app store).
  - `configs/rust.json` — tuning changes: assault rifle pull 40→50, mp5a4 pull 35→38,
    HMLMG pull 42→50 + horizontal 13→20. **Included** in commit (same schema, intentional
    dev tuning; verified loadable; Rust conversion stays off by default).
  - `contributors.txt` — local copy had lost the `blainsage` line. Restored from HEAD so both
    `secretlay3r` and `blainsage` attributions remain (no diff vs HEAD).

## Completed work

### Architecture refactor (commit b5cc847)

- Split original 1345-line `truly.py` monolith into `app.py` (FastAPI factory/routes/WS/auth/
  static/persister), `state.py` (`Settings`, `AppState`, ranges), `control_loop.py`
  (`ControlEngine`, `RecoilCompensator`), `config_store.py` (atomic/locked JSON storage,
  filename validation), `sensitivity.py` (pure R6 conversion math/models), `truly.py` (CLI entry).
- Extracted frontend to `static/index.html`, `static/app.js`, `static/style.css`.
- Correctness: fractional recoil accumulator + monotonic dt scaling; rapid fire on its own
  thread with IO lock; persisted empty toggle-button values; validated per-field settings with
  Pydantic; consistent ranges; structured logging; removed dead MAKCU helpers.
- Robustness/security: filename regex + path-traversal rejection; reserved `settings.json`;
  default config case-insensitive protection; atomic fsync+replace writes with locking; gun
  read-modify-write atomic; debounced settings writer flushed on shutdown; active config file
  persisted/validated; optional `--host/--port/--token` (query `token` or `X-Auth-Token`);
  MAKCU connection badge in status card; repeated reconnect warnings logged once.
- Testing/docs: pytest unit/API tests with fake controller; `install.bat`, `start.bat`,
  `run.bat`, `pyproject.toml`, `requirements-dev.txt`, `.gitignore`, rewritten README.

### R6 sensitivity conversion

- New **Sensitivity** tab (plus per-config `GET/PUT /sensitivity`) converting baseline gun
  counts to the user's R6 settings in real time. Conversion is off by default and per config
  file, so Rust and other games are unaffected.
- Inputs: DPI, hipfire X/Y, ADS mode Standard (one value) or Advanced (per-scope 1.0x / 2.5x
  plus other zooms in Advanced), vertical FOV, current optic (Auto or explicit), baseline-
  matching DPI helper.
- Advanced (collapsible `<details>`): editable baseline (DPI, hip X/Y, FOV 90, aspect 4:3,
  ADS 1.0x=60 / 2.5x=67, INI multipliers 0.02/0.02), user aspect/INI multipliers/trim,
  other-scope ADS sliders, per-gun baseline scope overrides (1.0x / 2.5x only; no invented
  baseline values for other zooms).
- Live readout of scale X/Y, active scope pair, converted slider preview, warning when Auto
  has no gun selected.
- “Match baseline feel for my DPI” sets hip sens = baseline_hip × baseline_dpi / user_dpi,
  leaves ADS values untouched (DPI is not part of deg/count).

### QA pass (this session)

- Created `AGENTS.md` (persistent instructions), `PROGRESS.md` (this file), `CHANGELOG.md`
  (all changes since v1.2.2), updated README testing/project notes.
- Real browser E2E with Playwright (`tests/test_e2e_playwright.py`, 3 tests):
  - Full desktop flow: all tabs/navigation, recoil sliders/delay/duration/RMB/toggle key/master
    toggle + engine moves with fake controller, rapid fire controls + 2s arming + fake clicks,
    full sensitivity form (enable, DPI helper, Standard/Advanced, invalid-input handling,
    details advanced fields, per-gun scope override, Auto/explicit optic, gun selection mp5/f2),
    Settings config-file CRUD + error alerts (duplicate/invalid filename), legacy numeric gun
    preset loading, Rust switch/gun CRUD/conversion off, profile restored on switch back,
    settings.json persistence + reload UI restore.
  - Mobile responsiveness at 390×844, 375×812, 320×640: no horizontal overflow on any tab or
    open Advanced section, tabs fit inside viewport, core controls usable.
  - Token-protected browser session: 401 without token, UI loads with `?token=...`, REST/WS/
    sensitivity calls forward token.
- Fixes discovered by review/E2E:
  1. Rapid-fire period was stretched by `click_lmb()` duration (next click scheduled after
     the click finished instead of from click start) — now schedules from `now` at click start.
  2. `makcu_controller.connect()` leaked a newly created controller if callback/monitoring setup
     raised, and didn't clear stale button states when reconnecting — now disconnects on failure
     and resets button states before monitoring.
  3. Non-finite floats (NaN/inf) accepted via raw WS/API could corrupt recoil math — state
     float setters reject non-finite strings/numbers; sensitivity models use `allow_inf_nan=False`.
  4. Mobile horizontal overflow in Rapid Fire random rows (390px), Settings config-file rows
     (390px), and four tabs at 320px — fixed with flex `min-width: 0`, smaller padding/font
     breakpoints (≤420px / ≤340px), single-column grids at ≤340px, `white-space: nowrap` tabs.
  5. Token could leak in `Referer` to external Google Fonts request — added
     `<meta name="referrer" content="no-referrer">`.
  6. `install.bat`: removed unused delayed expansion (safer with `!` in paths), added
     `--no-input` to pip. `start.bat`: clearer non-zero exit wording.
- Added tests: `tests/test_makcu.py` (connect failure cleanup/stale states), non-finite tests
  in state/sensitivity, legacy numeric gun preservation test. Playwright added to dev deps.
- Official MAKCU docs checked via `makcu-docs` MCP: current official firmware **V4.122**
  (2026-10-27); V4 `MAK_API` protocol; commands used by the Python `makcu` 2.3.1 library exist
  on V4; `km.turbo` is V3-only and unused. No compatibility change required.
- Resolved the three pre-existing uncommitted files (see above).

## Important technical decisions

- **Sensitivity model**: Ubisoft Y5S3+ Advanced ADS formula; `scale = baseline_deg_per_count /
  user_deg_per_count`. X uses horizontal hip sens, Y vertical. FOV adjustment uses vertical FOV
  with hFOV>150° clamp. Legacy old-ADS conversion constant table kept only as regression helper.
- **Baseline assumptions remain editable** (never silently confirmed): FOV 90°, aspect 4:3,
  INI defaults 0.02/0.02, per-gun ACOG-on-attackers/else-Holo defaults derived from current
  R6 (Magnified available on all attacker guns; defender automatics lost magnified scopes in
  Y10S3 High Stakes; MP7 is shared with Zero and defaults to Holo — override if needed).
  Only 1.0x=60 and 2.5x=67 have calibrated baseline ADS values.
- **`current_gun` is transient** (WS only) and drives `Auto` baseline-scope lookup; selecting a
  preset sets it and reload informs UI via `/status`.
- **Settings persistence**: `SettingsPersister` coalesces writes; profiles stored per file under
  `sensitivity` in `configs/settings.json` (gitignored). Deleting a config removes its profile.
  `Settings.from_partial` falls back per-field; missing legacy settings load defaults.
- **Installer**: candidates `py -3`, `py`, `python`; checks `sys.version_info >= (3, 10)`; local
  `.venv` reuse checked for Python ≥3.10 and recreated with `--clear` if broken; `ensurepip`
  fallback; `"<venv>\Scripts\python.exe" -m pip install --no-input -r requirements.txt`;
  import verification; `TRULY_NO_PAUSE=1` suppresses pause for automated tests; no admin.
- **Playwright for E2E** in `requirements-dev.txt` only (runtime deps unchanged). Tests prefer
  installed Edge/Chrome channels; fallback bundled Chromium; skip with message if no browser.

## Test / verification status (this QA pass)

- `python -m pytest -q` (local env) → **130 passed** (includes 3 Playwright E2E tests;
  third-party deprecation warnings from uvicorn/websockets only, no failures).
- `node --check static/app.js` → OK.
- Clean-environment verification on a fresh copy of the QA working tree (no `.git`, no `.venv`,
  no `configs/settings.json`, path with spaces, launched from `C:\Windows\Temp`):
  - `install.bat` with `TRULY_NO_PAUSE=1` → exit 0, fresh `.venv`, runtime deps installed,
    imports verified.
  - `requirements-dev.txt` (including `playwright>=1.50`) installed into that fresh `.venv` →
    exit 0; `pip check` → “No broken requirements found.”
  - Fresh-venv `pytest -q` → **130 passed** (1 Starlette/httpx deprecation warning; Playwright
    E2E ran using local Edge/Chromium).
  - `start.bat --help` from another working directory → exit 0.
  - Live `start.bat --host 127.0.0.1 --port 8768 --token t0ken` → `/status`, `/sensitivity`,
    `/`, `/static/app.js` all 200; R6 config loads 37 guns including `scorpion-evo-3-a1` and
    `spsmg9`; `makcu_connected: true` on this machine.
- MAKCU live connection was reported connected in clean launches, but **no physical
  movement/click or in-game recoil behavior was verified**.

## Remaining verification / manual tasks

1. **Physical MAKCU hardware**: verify in-game recoil movement, rapid-fire clicks, button
   monitoring/callbacks, disconnect/reconnect on real device(s) and current official V4.122
   firmware. No AI session has verified hardware actuation.
2. **In-game R6 calibration**: confirm baseline FOV (assumed 90°), aspect (assumed 4:3),
   INI multiplier defaults (0.02/0.02), and per-gun ACOG availability assumption for every
   R6 preset (especially shared MP7/Zero and any defender magnified exceptions). Formula is
   unit-tested but not empirically validated in game; use Advanced → Trim if needed.
3. **Browser coverage**: E2E ran on headless bundled Chromium/Edge on Windows; not manually
   tested on real mobile Safari/Firefox, touch devices, or narrow landscape. CSS overflow
   verified at 320/375/390 widths.
4. **Installer edge cases**: tested on Windows with Python 3.11.9; not tested on other Python
   versions (3.10/3.12/3.13), systems without `py` launcher, locked-down `PATH`, or non-Windows
   (`.bat` only). Missing-Python path was simulated by restricting `PATH`.
5. **Auth/LAN**: optional token over plain HTTP (LAN tool, no TLS). Query token is forwarded
   to the UI; access logs may still show `?token=...` (localhost log). Firewall behavior
   untested automatically.
6. **Long-running stability**: engine/persister threads tested via start/stop in tests and E2E;
   no multi-hour soak test, no real hardware polling/jitter test.
7. **Release tasks intentionally not done**: no merge to `main`, no tag/release publication.

## How to resume quickly

```powershell
git status --short --branch
git log --oneline -5
python -m pytest -q
python -m pytest tests/test_e2e_playwright.py -q
node --check static/app.js
```

- Read `AGENTS.md` for conventions/architecture and `CHANGELOG.md` for user-visible changes.
- Use the `makcu-docs` MCP tools (`firmware_versions`, `get_command`, `search_docs`) for MAKCU
  firmware/command changes; current official at last check is V4.122.
- Do not commit `.venv/`, `configs/settings.json`, caches, or temp folders.

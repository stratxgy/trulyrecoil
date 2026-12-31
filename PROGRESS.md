# PROGRESS.md — Truly Recoil (recovery branch)

_Last updated: 2026-12-31 (v2.0.0 final release audit)_

## Branch / commit state

- Repo: `https://github.com/stratxgy/trulyrecoil` (local remote `origin`)
- Working branch: `recovery` → `origin/recovery` (tracking set)
- Upstream `main`: `d43a957` before the v2.0.0 release; final release commit is tagged `v2.0.0` (see `git log` / GitHub Release). Never force-push.
- Feature/refactor commit: **`b5cc84705b66f19ff281459d9d1b82c4be6e117f`**
- Presets commit: **`8912390`** — “Include updated R6 and Rust gun presets”
- QA/docs/E2E commit: **`c85afe4`** — “Pre-release QA: browser E2E tests, runtime hardening and docs”
- Security/portability pass changes were committed as **`a8fd14d`** —
  “Harden auth, network defaults and Python install portability”
- v2.0.0 release-preparation changes are committed on top of `a8fd14d`; exact tip hash is in
  `git log --oneline -5` / the final session report.
- Humanization + UI consistency pass is committed on top of `64f5dbc` on `recovery` (see
  `git log --oneline -1`); `main` remains untouched at `d43a957` (no merge/release/tag).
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

### v2.0.0 final release audit (latest)

- **Version 2.0.0** across `version.py`, `pyproject.toml`, README, CHANGELOG, RELEASE_NOTES,
  AGENTS, tests and static UI footer (`#app-version`); `/status` now reports `version` and the
  footer updates from it; `static/index.html` contains the matching static v2.0.0 value.
- **Network exposure review**: default remains `--host 127.0.0.1` (localhost-only). Wildcard
  LAN binds (`--lan` or `--host 0.0.0.0`/`::`) now set `restrict_local_clients=True`: HTTP
  returns 403 and WebSocket closes (1008) for global/public client IPs; loopback, private
  (RFC1918), link-local, shared (CGNAT), IPv4-mapped private, and non-IP test/local hosts are
  accepted. Specific `--host <LAN-IP>` binds one adapter without the middleware filter. Banner
  notes "Only local/private network clients are accepted." Windows Firewall remains required
  for Private-profile access and is never modified. Tests cover helper + HTTP/WS behavior and
  CLI flag propagation.
- **Security/auth/logging review**: token fragment->cookie flow, constant-time compare,
  sanitized access logs, redacting filter, generic 401/403 bodies, non-finite JSON 422 handler,
  config filename traversal protection and JSON-safe validation all verified by tests. No
  credentials/API keys in repo; `configs/settings.json` is runtime personal data (gitignored and
  excluded from the release ZIP). `mouse/makcu.py` uses only the declared `makcu` dependency.
- **Licensing verification**: GitHub API `license: null`, no LICENSE file in repository history
  (original commits authored by `stratxgy`; PR #4 cleanup by `Swipez200`/risentrappe; other
  contributors `secretlay3r`, `blainsage`). Owner has previously published official release
  ZIPs (v1.2 through v1.2.2) and explicitly authorized this v2.0.0 release. Added factual
  `LICENSE.txt` (no OSS license invented) and added Swipez200 (risentrappe) to
  `contributors.txt`/README attribution. No third-party code is bundled beyond declared Python
  dependencies installed by pip.
- **Permitted-use scope**: documentation now states automation is only for permitted use
  (offline testing/simulation, practice, or games/leagues allowing macros); no game-memory
  reading, injection, anti-cheat bypass or detection-evasion features were added. Automated
  tests remain offline with the fake controller.
- **Packaging corrections**: added missing `humanization` to `pyproject.toml` `py-modules` and
  to `install.bat` import verification; release test now requires `LICENSE.txt`,
  `contributors.txt` names, `humanization` metadata/installer check, and v2.0.0 references.
  Added `<link rel="icon" href="data:,">` to avoid a noisy `/favicon.ico` 404 request.
- **UI version display**: footer `Truly Recoil v2.0.0` (updated from `/status`), styled with the
  shared theme; no UI redesign beyond audit fixes.
- **Final verification (same Windows 11 Pro x64 PC, non-elevated Medium-integrity user):**
  - Local Python 3.11.9 `python -m pytest -q` → **192 passed** (including 4 Playwright E2E);
    `node --check static/app.js` OK; `.venv` `pip check` clean.
  - Fresh-venv final matrix with `requirements-dev.txt` + `pip check` clean, full pytest
    (including Playwright E2E) on **Python 3.10.22, 3.11.9, 3.12.16, 3.13.18, 3.14.11** →
    each **192 passed** (`3.14.11`/`3.13.18`/`3.12.16`/`3.11.9` 1 warning, `3.10.22` 2 warnings
    — third-party deprecations only).
  - Release ZIP `TrulyRecoil-v2.0.0.zip` extracted and tested from a fresh directory with
    spaces, Unicode and special characters; `install.bat` exit 0, `pip check` clean,
    `start.bat --help` exit 0, live HTTP smoke `/` `/status` `/static/app.js` `/humanization`
    OK, version reported v2.0.0; details/hash in final release report and `.sha256` asset.
  - No physical MAKCU actuation or in-game R6 calibration tested; all hardware behavior uses
    `tests/fakes.py`.

### Humanization feature + UI consistency pass

- **Existing randomization reviewed first**: the only prior randomization was Rapid Fire's
  `rapid_fire_random_enabled/min/max` (uniform integer delay range via `compute_rapid_fire_delay_ms`
  + engine `random.Random`). It is preserved unchanged and independent for backward
  compatibility. Humanization adds optional movement variation and bounded timing variation on
  top of the chosen base rapid-fire delay (range first, then timing jitter), so both can be used
  together without redefining existing controls. `tests/test_control.py` rapid-fire tests and
  existing behavior when Humanization is off remain unchanged.
- **New pure module `humanization.py`** (no FastAPI/MAKCU imports):
  - `HumanizationSettings` Pydantic model (global, part of `Settings.humanization`):
    `enabled=False` (master toggle), `mode="simple"|"advanced"`, `vertical_jitter_pct=8.0`,
    `horizontal_jitter_pct=8.0`, `timing_jitter_pct=10.0`, `variation_interval_ms=100`,
    `seed=1337`; bounds jitter 0–50%, interval 20–1000 ms, seed 0–2147483647;
    `allow_inf_nan=False`. `from_partial` validates nested fields independently for corrupt/legacy
    settings.
  - `Humanizer`: independent deterministic RNG streams (`f"{seed}:movement"`,
    `f"{seed}:timing"`), cached movement factors resampled only when the interval elapsed
    (2 draws per interval; no draws for 0% axes), timing jitter clamp 1–5000 ms, reseed/enable
    resets to a clean reproducible sequence, thread-safe lock. Pure/offline unit-testable.
  - `HumanizationRuntime` lightweight frozen snapshot; `AppState.get_humanization_runtime()`
    returns `None` (no allocation) when disabled.
- **Engine integration (`control_loop.py`)**: movement jitter applied after sensitivity scaling
  and before `RecoilCompensator.step`; factors reset per hold and cached across ticks; timing
  jitter applied in the rapid-fire loop after existing fixed/random base delay; no extra threads,
  no new dependencies. Disabled path only adds one lock/bool check per recoil tick; existing
  tests expecting exact moves still pass.
- **State/settings/API**: `Settings.humanization` included in `GLOBAL_SETTINGS_FIELDS` and
  persisted atomically via `SettingsPersister`; `AppState.get/set/reset_humanization_settings`
  and `get_humanization_runtime`; routes `GET/PUT /humanization` and `POST /humanization/reset`
  (validated by Pydantic, 422 on invalid). Added JSON-safe `RequestValidationError` handler so
  non-finite payloads return 422 instead of 500. Reset only resets Humanization (off + defaults).
  Old `settings.json` files without `humanization` load with defaults/off.
- **UI**: new fifth **Humanize** tab (`#tab-humanization`) with master ON/OFF toggle, Simple /
  Advanced segmented mode buttons, mouse/touch sliders + paired numeric fields (Simple: movement
  both axes + timing; Advanced: vertical/horizontal + variation interval + timing), deterministic
  seed field + **New Seed** button, **Reset to Defaults** button, live status and validation
  message. Debounced save queue with edit-version guards prevents stale responses overwriting
  newer edits; invalid/extreme values are blocked client-side and by API. All controls work
  without a keyboard.
- **UI consistency pass**: CSS variables for theme colors/radii/font; one system-safe font stack
  applied to body + all form controls/buttons (removed external Google Fonts `@import`, no
  external font/network request); consistent card/button/input/toggle styling and focus-visible
  outlines; replaced scattered inline styles with spacing/helper classes; 5-tab CSS grid fits
  1280/420/390/375/320 px without overflow or clipped tab text (verified in Playwright/DOM).
- **Tests**: `tests/test_humanization.py` (38 tests: defaults/roundtrip/legacy/corrupt partial,
  bounds + non-finite rejection, deterministic/bounded movement + timing sequences, interval
  caching, seed reset, offline fake-controller exact/disabled/reproducible engine runs, API
  persistence/restart/reset, legacy settings). Playwright E2E updated for 5 tabs/mobile overflow
  and added `test_humanization_ui_flow` (defaults, toggle, Simple/Advanced, invalid value,
  New Seed, Reset, reload persistence). `tests/test_release.py` requires `humanization.py`.
- **Docs**: README (Humanization section, API, structure, updating/backward compatibility,
  testing), CHANGELOG, AGENTS, RELEASE_NOTES, this file.
- **Performance**: disabled -> no RNG draws/allocations beyond one state lock bool check per
  recoil tick; enabled -> at most 2 RNG draws per movement interval while recoil is held
  (default 100 ms interval => 20 draws/s max) and 1 draw per rapid-fire click; no extra
  threads/dependencies. CPU effect is negligible.
- **Verification**: local Python 3.11.9 full suite including Playwright E2E -> **189 passed**
  (`tests/test_humanization.py` is 38 tests), `node --check static/app.js` OK; five-tab/responsive
  DOM audit at 1280/420/390/375/320 px shows no tab text overflow and one computed font stack
  across all visible elements.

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

### Security & installation portability pass

- **Token exposure**:
  - CLI now prints URL with `#token=<url-encoded>` fragment (not sent in HTTP requests,
    Referer or access logs). Browser reads fragment/legacy query, calls `POST /auth` once with
    `Authorization: Bearer <token>`, receives an `HttpOnly; SameSite=Strict` cookie
    (`Secure` when request is HTTPS), then strips the token from the URL via
    `history.replaceState`. Subsequent REST and WS calls use the cookie only.
  - Standard `Authorization: Bearer`, legacy `X-Auth-Token`, legacy `?token=` and cookie all
    accepted by the server (`_extract_supplied_token`); constant-time `secrets.compare_digest`.
    HTML shell `/`, `/static/` and `/auth` are public; all API/WS routes require token when set.
  - Uvicorn access log disabled; sanitized middleware logs `truly.access` client/method/path/
    status only (no query string). `TokenRedactingFilter`/`redact_token` attached to root and
    uvicorn loggers as safety net. Auth errors return generic `{"detail":"Unauthorized"}`;
    no token in bodies/other headers. Token only appears intentionally in startup banner,
    `Set-Cookie` header and browser cookie jar.
  - Regression tests `tests/test_security.py` and expanded token tests in `test_api.py` and
    Playwright E2E (`#token` bootstrap, no token in any browser request URL, HttpOnly/Strict
    cookie, reload works, `/auth` 401/204, legacy query/header/Bearer/cookie, special-char token).
- **Network security**:
  - Default `--host` changed from `0.0.0.0` to **`127.0.0.1`** (localhost-only; no public
    exposure by default). `--host 0.0.0.0` opts into LAN access and prints LAN URL + plain-HTTP
    warning when token is set.
  - Added optional `--ssl-certfile` / `--ssl-keyfile` passed to uvicorn for direct HTTPS
    (must be supplied together). README documents plain-HTTP LAN limitations, built-in TLS,
    reverse proxy (Caddy/nginx) and VPN/tunnel options. Cookie Secure flag follows request
    scheme. Added `no-referrer` meta tag (already added in QA pass).
- **Windows installer portability**:
  - `install.bat` now captures/display detected Python version when incompatible
    (`Found: Python 3.9.25 (via python) / That version is too old...`), also tries `python3`.
    Still supports `py -3`, `py`, `python`; creates/validates local `.venv`; bootstraps pip;
    installs with venv Python (`--no-input`); verifies imports; pauses on failure.
  - Tested real Python 3.9.25 rejection (actual standalone interpreter) and full fresh install
    in path `truly & (test) ! dir` (spaces + `&`, parentheses, `!`) launched from
    `C:\Windows\Temp` with non-elevated Medium-integrity user token (`net session` failed,
    Administrators deny-only => no admin rights used).
  - Missing Python tested only by simulated restricted PATH; no separate physical Windows
    machine used. All version tests were on same Windows PC using standalone uv-managed
    Pythons unless noted.
- **Python compatibility**:
  - Supported minimum is **Python 3.10** (fastapi>=0.129.0 and uvicorn>=0.40.0 require >=3.10;
    latest FastAPI/Uvicorn/Starlette require >=3.11, pip resolves compatible versions on 3.10).
  - Tested on Windows x64: 3.10.22, 3.11.9, 3.12.16, 3.13.18, 3.14.11 — fresh `install.bat`,
    `requirements-dev.txt`, `pip check` clean, full pytest suite passing (including Playwright
    E2E). All five versions pass **138 tests** on the final code (3.10.22/3.12.16/3.13.18/3.14.11
    in fresh venvs via `install.bat`; 3.11.9 locally and in a fresh clean copy). 3.13 E2E
    flakiness led to a real UI sync race fix (see below), re-verified.
  - Python 3.9.25 actual test: installer exits 1 with detected-version message.
  - `pyproject.toml` classifiers for 3.10–3.14 + README supported-versions section added.
- **Real UI sync bug found via repeated Playwright runs on 3.13**:
  - Initial page load could open WebSocket and `sendAll()` HTML defaults before the first
    `/status` response, overwriting persisted settings (e.g. `require_rmb`, rapid fire).
  - Polling `/status` responses in flight during a local edit could overwrite controls
    (`require_rmb` etc.) with stale values.
  - Fixed in `static/app.js`: `init()` awaits `bootstrapAuth()` then `await getStatus()`
    before opening WS; `noteLocalChange()` version + 400 ms suppression ignores stale status
    responses for synced controls. Repeated desktop E2E runs (8×) passed after fix.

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

## v2.0.0 release-preparation pass

- **Simplified installation/launch**: `start.bat` is now the single supported launcher;
  `run.bat` was removed and README/AGENTS/RELEASE_NOTES references updated. `start.bat`
  messages explain missing/incomplete installation and still pass all CLI arguments through.
  `install.bat` completion output mentions `start.bat --lan`.
- **Graphical network access prompt**: added `network_prompt.ps1` (built-in Windows PowerShell
  + WinForms `MessageBox.Show`, YesNo + Question icon, `Button2` default = No, only
  `DialogResult.Yes` exits 0). `start.bat` shows it on every normal no-argument launch; any
  argument (`--lan`, `--host`, `--help`, `--port`, ...) skips it for unattended launches. Closing
  the dialog/X counts as No because only Yes enables `--lan`. Fully mouse-usable; message explains
  Yes/No consequences, trusted-network advice and firewall note. Verified on this PC via native
  window automation: dialog found, No button has `BS_DEFPUSHBUTTON` default, clicking No starts
  localhost-only banner, clicking Yes starts LAN banner with Network URLs; `start.bat --help`
  skips the dialog. `tests/test_launcher.py` covers batch flow, script defaults/message and
  PowerShell syntax. README/AGENTS/CHANGELOG/RELEASE_NOTES updated.
- **LAN access & networking**: added `--lan` (same as `--host 0.0.0.0`, cannot combine with a
  conflicting `--host`). Default remains `127.0.0.1`. `truly.get_local_ips()` combines the
  default-route IPv4 with hostname-resolved IPv4s, filters loopback/link-local/unspecified/
  multicast/reserved, keeps primary first, returns all remaining adapter addresses. Banner when
  LAN is enabled prints `Local: http://localhost:...` plus `Network:` URLs (actual IPs only,
  never `0.0.0.0`), a plain-HTTP note, and a Windows Firewall hint; default banner prints only
  localhost plus `LAN/phone access: start.bat --lan`. Docs include firewall PowerShell rule and
  troubleshooting. No automatic firewall changes or public exposure.
- **Console/logging cleanup**: `version.py` (`__version__ = "2.0.0"`) + banner shows
  name/version/config/preset count/URLs. Uvicorn startup chatter suppressed with
  `log_level="warning"` default (and access log disabled); middleware `truly.access` logs only
  errors by default (suppresses successful requests and `/status` 401 polling, logging other
  4xx/5xx as warnings). `--verbose`/`-v`/`--debug` enables debug logging + per-request access
  logs. MAKCU connect/reconnect warnings already deduplicated by state. `main()` handles
  KeyboardInterrupt cleanly. Tokens never logged (path-only logs + redacting filter preserved).
- **Release metadata/docs**: version set to **2.0.0** in `version.py` and `pyproject.toml`;
  `CHANGELOG.md` finalized with `## v2.0.0 — 2026-12-30`; added `RELEASE_NOTES.md` draft;
  README rewritten (overview, fair-play restrictions, platforms/Python matrix, prerequisites,
  release download/install, Launcher/LAN/HTTPS/auth, updating, troubleshooting, developer/
  testing, contributors, official docs links). AGENTS/PROGRESS updated; stale `run.bat`
  references removed from user-facing docs. Release tests added (`tests/test_release.py`):
  version consistency, removed launcher refs, required release files, packaging ignore checks.
- **Cross-PC/portability additions**: tests for `--lan` parsing/conflicts, LAN IP filtering,
  banner localhost/LAN URLs (no `0.0.0.0`), concise default logging vs error warnings, verbose
  access logs without token leakage, legacy v1.2.2 `settings.json` load compatibility.
- **Verification (same Windows 11 Pro x64 PC, non-elevated user; no separate physical PCs):**
  - Local Python 3.11.9 full suite: **150 passed** (`node --check static/app.js` OK).
  - Dependency matrix/tests from the final release-preparation code (before the GUI prompt-only
    change, which affects only `start.bat` + `network_prompt.ps1` + docs/tests): Python
    **3.10.22, 3.12.16, 3.13.18, 3.14.11** → each **146 passed**; after adding GUI prompt tests
    local Python 3.11.9 and fresh clone/final checks → **150 passed** (see final report).
  - Final dependency matrix (`requirements-dev.txt` + `pip check` clean) with full pytest:
    Python **3.10.22, 3.12.16, 3.13.18, 3.14.11** → each **146 passed** (standalone
    uv-managed Pythons in fresh venvs on the same machine).
  - Fresh clean copy Python 3.11.9: `install.bat` exit 0, `requirements-dev.txt` install exit 0,
    `pip check` clean, full suite **146 passed**, `start.bat --help` exit 0; Python 3.9.25 still
    rejected with detected-version message; missing Python simulated via restricted PATH.
  - Unicode + spaces + special characters path `truly v2.0.0 üñï 测试 & (x) !`:
    first run exposed `ensurepip`/pip failing on non-UTF-8 console with Unicode path; fixed by
    setting `PYTHONUTF8=1` in `install.bat`/`start.bat`. Re-tested fresh install exit 0,
    `requirements-dev.txt` + `pip check` clean, full suite **146 passed**, corrupted venv
    (invalid `python.exe`) automatically recreated with `--clear` and installer exit 0,
    `start.bat --help` exit 0.
  - Live `start.bat --lan --token ...` from special path: banner shows `Truly Recoil v2.0.0`,
    `Config: r6.json (37 presets)`, localhost URL + two detected Network URLs
    (`192.168.254.22`, `172.29.48.1`), no `0.0.0.0`, plain-HTTP note + Windows Firewall hint;
    auth flow (public root 200, no-token 401, `/auth` 204 cookie, cookie 200, legacy query 200);
    routine request logs suppressed; token absent from logs.
  - `Ctrl+Break` signal simulation: process exited without traceback; `start.bat` treats 0,
    Ctrl+C codes and 3 as normal shutdown (no error/pause message).
  - README external links checked via HTTP: GitHub repo/releases/issues, both Ubisoft guides,
    app.makcu.com, python.org → all 200.
  - Real `start.bat` graphical prompt automated with Win32 calls: native dialog title
    `Truly Recoil - Network Access` appears; `&No` is the default push button; clicking No
    starts localhost-only (`Network:` absent, `LAN/phone access` hint present); clicking Yes
    starts with Network URLs, localhost URL and no `0.0.0.0`; `start.bat --help` exits 0
    without showing the dialog. (Closing X is treated as No by script logic: only
    `DialogResult.Yes` returns exit code 0; not separately mouse-clicked in automation.)
  - Not yet on final release-prep commit: 3.10/3.12/3.13/3.14 were tested with `uv venv` +
    pip directly for matrix after release-prep changes; `install.bat` itself was additionally
    verified on 3.10–3.14 in the previous security pass and on 3.11/3.9/fake-missing in this pass.

## Test / verification status (security/portability pass)

- Local Python 3.11.9: `python -m pytest -q` → **138 passed**; `node --check static/app.js` OK
  (third-party uvicorn/websockets deprecation warnings only).
- Clean-environment checks: fresh copy/clone with no `.venv`/`settings.json` in path
  `truly & (test) ! dir` (spaces + `&`, `(`, `)`, `!`), launched from `C:\Windows\Temp` with
  `TRULY_NO_PAUSE=1` and non-elevated Medium-integrity user token (no admin):
  - `install.bat` → exit 0 on Python 3.10.22, 3.11.9, 3.12.16, 3.13.18, 3.14.11 (fresh `.venv`,
    deps, import verification); all `requirements-dev.txt` installs exit 0 and `pip check`
    reports no broken requirements.
  - Full pytest suite passes on Python 3.10.22, 3.11.9, 3.12.16, 3.13.18, 3.14.11 (**138 tests**
    including real-browser Playwright E2E on the same Windows machine; 1 warning on newer
    Starlette/httpx deprecation).
  - Python 3.9.25 actual standalone: `install.bat` exits 1 with
    “Found: Python 3.9.25 (via python) / That version is too old. Truly needs Python 3.10 or newer.”
  - `start.bat --help` → exit 0; live `start.bat` smoke → `/status`, `/sensitivity`, `/`,
    `/static/app.js` 200; R6 config loads 37 guns including `scorpion-evo-3-a1` and `spsmg9`;
    `makcu_connected: true` on this machine.
- Previously verified: missing-Python path with restricted PATH (simulated, no real Python-less
  machine), idempotent installer rerun, no-install `start.bat` instructions.
- MAKCU live connection reported connected in clean launches, but **no physical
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
5. **Auth/LAN**: optional token over plain HTTP (LAN tool, no TLS by default); token/cookie and
   all traffic are sniffable on untrusted LANs. HTTPS flags/reverse proxy are implemented/documented
   but TLS was not integration-tested with certificates. `Set-Cookie` is Secure only when the
   request scheme is https. Firewall behavior untested automatically. Public exposure should be
   avoided (localhost default) or protected with HTTPS + token.
6. **Python version / Windows coverage**: 3.10–3.14 verified on this single Windows 11 Pro x64
   machine using standalone Python builds; no separate physical machines, Windows 10 not tested,
   no real missing-Python machine (simulated via restricted PATH), no Python 3.15+, no other OS.
   Installer was run in a non-elevated Medium-integrity user session (no admin), not under a
   separate standard-user account.
7. **Humanization**: deterministic/offline behavior, bounds, persistence, reset and UI flow are
   automated-tested; subjective in-game human-like feel and physical MAKCU timing/jitter have not
   been manually evaluated. It provides bounded movement/timing variation only (no aim prediction
   or complex behavioral model). Movement jitter resamples per interval; timing jitter is applied
   per rapid-fire click.
8. **Long-running stability**: engine/persister threads tested via start/stop in tests and E2E;
   no multi-hour soak test, no real hardware polling/jitter test.
9. **Release tasks intentionally not done**: no merge to `main`, no tag/release publication.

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

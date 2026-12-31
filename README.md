# Truly Recoil

Recoil compensation and rapid-fire controller with a simple web UI, driving a MAKCU hardware mouse emulator. Includes Rainbow Six Siege sensitivity/DPI conversion.

## Windows Quick Start (no technical knowledge needed)

1. **Install Python** (skip if you already have Python 3.10 or newer).
   - Go to <https://www.python.org/downloads/windows/> and download Python 3.11 or newer.
   - Run the installer and **tick "Add python.exe to PATH"** on the first screen, then click Install Now.
   - Python 3.10 is also supported (the installer detects older versions such as 3.9 and tells you).
2. **Double-click `install.bat`**.
   - This creates a private `.venv` folder inside the Truly folder and downloads everything Truly needs.
   - You only need to do this once. It is safe to run again at any time.
   - No administrator rights are required. You need an internet connection for the first install.
3. **Double-click `start.bat`**.
   - Truly starts and prints an address such as `http://localhost:8000`.
   - Open that address in your browser. By default Truly only listens on this PC (`127.0.0.1`).
   - To control it from your phone or another PC on the same Wi-Fi, run `start.bat --host 0.0.0.0` (add `--token mysecret` if you want protection; see Security below).
4. Connect your MAKCU device. Done.

**Troubleshooting**

- *"Python was not found"* or *"Found: Python 3.9… That version is too old"*: install Python 3.10+ from python.org and tick "Add python.exe to PATH" during setup, then run `install.bat` again.
- *`start.bat` says Truly is not installed*: run `install.bat` first. If it failed, read the error in the window (it stays open).
- *Install fails while creating `.venv`*: move the Truly folder to a writable place such as your Desktop or Documents (not `Program Files`) and try again.
- *Package download fails*: check your internet connection and run `install.bat` again. You can delete the `.venv` folder to start clean.
- *Can't open the page from another device / firewall*: when using `--host 0.0.0.0`, allow Python on private networks when Windows asks, or run PowerShell as admin:
  `New-NetFirewallRule -DisplayName "Open Port 8000" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000`
- *Keep the window open*: `install.bat` and `start.bat` pause on errors so you can read the message. Both work from any folder and in paths containing spaces and characters such as `&`, `(`, `)` and `!`.

### Manual way (for developers)

```powershell
pip install -r requirements.txt
python truly.py
```

### Command-line options

| Option | Default | Description |
|---|---|---|
| `--host` | `127.0.0.1` | Interface to bind. Default is local-only. Use `0.0.0.0` to allow LAN/phone access. |
| `--port` | `8000` | Port to listen on. |
| `--token` | none | Optional shared token. CLI prints a `#token=...` URL and the browser exchanges it for an HttpOnly cookie. API clients can send `Authorization: Bearer <token>` or `X-Auth-Token`. |
| `--ssl-certfile` | none | Optional PEM certificate to serve HTTPS directly (requires `--ssl-keyfile`). |
| `--ssl-keyfile` | none | Optional PEM private key for HTTPS (requires `--ssl-certfile`). |

Example (LAN with token): `start.bat --host 0.0.0.0 --port 9000 --token mysecret`

## Security & network access

- **Localhost only by default.** Truly binds `127.0.0.1:8000`, so it is not reachable from other machines unless you pass `--host 0.0.0.0` (or a specific LAN IP). Do not expose it to the public internet without HTTPS and a token.
- **No token by default** (fine for local use on your own PC). For LAN access add `--token <value>`.
- **How the token is sent (browser):** `start.bat` prints a URL like `http://localhost:8000/#token=...`.
  - The URL **fragment** is never sent to the server, never appears in an HTTP Referer, and is removed from the address bar/history immediately after page load.
  - The page sends it once as `Authorization: Bearer <token>` to `POST /auth`, which sets an `HttpOnly`, `SameSite=Strict` cookie (also `Secure` when served over HTTPS). All later REST and WebSocket calls use that cookie — the token is not placed in request URLs.
  - Legacy `?token=...` URLs and `X-Auth-Token` headers are still accepted for compatibility; prefer the fragment or Bearer header.
- **Logs and errors:** access logs contain only client/method/path/status (no query string); uvicorn's own access log is replaced by this sanitized log, and a redacting filter also masks any `token=...` in other log records. Failed auth responses are just `{"detail": "Unauthorized"}`. The token is intentionally shown only in the startup banner URL, the `Set-Cookie` response header, and the browser's cookie jar.
- **Plain HTTP limitations:** by default traffic between browser and Truly is unencrypted. On a LAN, anyone on the same network can sniff the token cookie/headers and traffic. Use a trusted network, or enable HTTPS:
  - Built-in TLS (standard uvicorn): `start.bat --token mysecret --ssl-certfile cert.pem --ssl-keyfile key.pem` (a self-signed certificate works but browsers show a warning).
  - Recommended for LAN: put Truly behind a reverse proxy such as Caddy or nginx terminating HTTPS and forwarding to `127.0.0.1:8000`.
  - A VPN or SSH tunnel is another simple way to encrypt remote access.
- The HTML shell and `/static/` assets are public; API data and WebSocket updates require the token when one is configured. WebSocket connections are rejected with close code 1008 without a valid token.

## Supported Python versions

- **Python 3.10 or newer** is required (`pyproject.toml` / installer). The minimum matches the declared dependencies (`fastapi>=0.129.0` and `uvicorn>=0.40.0` require Python ≥3.10). Latest releases of FastAPI/Uvicorn/Starlette require Python ≥3.11, so on Python 3.10 pip automatically resolves the newest compatible dependency versions.
- **Tested on Windows x64:** Python 3.10.22, 3.11.9, 3.12.16, 3.13.18 and 3.14.11 (installer, dependency install, `pip check`, full test suite).
- Python 3.9 and older are rejected by `install.bat` with a message showing the detected version. Newer Python versions (3.15+) have not been tested yet.

## Rainbow Six Siege Sensitivity Conversion

The shipped `configs/r6.json` values were tuned for:

- Hipfire sensitivity **4-4**, **800 DPI**
- **Advanced ADS**: **1.0x (Holo) = 60**, **2.5x (ACOG) = 67**
- Flash hider + vertical grip on all guns
- **Windows pointer speed 6/11** and **"Enhance Pointer Precision" off** (required)

You no longer have to use those settings. Open the **Sensitivity** tab, enter your own R6 settings, and tick **"Convert recoil values to my R6 sensitivity"**:

- **Mouse DPI**, **hipfire sensitivity X / Y** (the numbers from R6 Controls → Sensitivity)
- **ADS sensitivity**: choose **Standard** (one value) or **Advanced** (per-scope values: 1.0x Holo, 2.5x ACOG)
- **In-game FOV (vertical)** from R6 Display settings
- **Current Optic**: leave on **Auto (match baseline for selected gun)** if you use ACOG where available and Holo otherwise. If you're using a different scope on that gun, pick it explicitly.
- Select your gun preset in **Settings → Gun Config** so Auto knows which baseline scope to use.

The conversion scales the recoil pull-down and horizontal values for your settings on the fly, and shows the multiplier live. Your gun config files are **not modified**. Rust and other games are **unaffected**: conversion is stored per game config file and is **off by default** everywhere.

**Changed DPI?** Click **"Match baseline feel for my DPI"**. For example at 1600 DPI it sets hipfire to 2-2 (same turn speed as 4-4 at 800 DPI) while your ADS values stay the same. DPI itself does not change the recoil math — the game turns a fixed angle per mouse count based on your in-game sensitivity, ADS slider and FOV; DPI only changes how far you physically move your hand.

### How the conversion works (for the curious)

R6 ADS speed (current Y5S3+ system):

```
hip_deg_per_count = 0.286479 * MouseSensitivityMultiplierUnit * hip_sensitivity
ads_deg_per_count = hip_deg_per_count * (ads_slider * XFactorAiming)
                    * tan(FOVMultiplier[zoom] * vFOV / 2) / tan(vFOV / 2)
scale = baseline_deg_per_count / your_deg_per_count
recoil_counts_sent = baseline_value * scale
```

Horizontal uses your X sensitivity; vertical uses your Y sensitivity. Multipliers are per zoom level (1.0x = 0.90, 2.5x = 0.42, 3.5x = 0.30, 5.0x = 0.22, 12.0x = 0.092, etc.).

### Baseline assumptions (editable in Sensitivity → Advanced settings)

These values are **not confirmed** by the original author of the recoil values — they are shown in the UI and can be edited there at any time:

- **Baseline vertical FOV = 90°, aspect ratio = 4:3** (assumed; editable).
- **Baseline INI multipliers = default 0.02 (`MouseSensitivityMultiplierUnit`) and 0.02 (`XFactorAiming`)** (assumed; editable).
- **Baseline scope per gun**: ACOG (2.5x) on Attacker guns where available, Holo (1.0x) otherwise. The built-in default assumes all attacker guns have ACOG and defender automatic weapons use Holo (post Operation High Stakes). **Override any gun** in Advanced → "Baseline scope per gun" if needed.
- **Only 1.0x = 60 and 2.5x = 67 have calibrated baseline ADS values.** Other baseline zoom levels are not invented; user-side other zooms default to the game's neutral value 50 and are editable in Advanced.
- Windows pointer speed must be **6/11** with **Enhance Pointer Precision off**.
- Optional **Trim multiplier** in Advanced (default 1.0) lets you fine-tune the last few percent if needed.
- If you changed `MouseSensitivityMultiplierUnit` or `XFactorAiming` in `GameSettings.ini`, enter them in Advanced → "Your advanced settings".

## Features

- **Recoil tab** – vertical pull-down, horizontal drift, delay/duration window, "only when RMB is also held". Rate scales with elapsed time and fractional movement is accumulated, so small values and conversions stay accurate.
- **Rapid Fire tab** – independent toggle key, fixed delay or random range, runs on its own thread so clicks never stall recoil.
- **Sensitivity tab** – per-game R6 sensitivity/DPI/FOV conversion with live multiplier and result preview.
- **Settings tab** – create/switch/delete game config files (`r6.json`, `rust.json`, ...) and gun presets.
- **Status card** – shows MAKCU hardware connection.
- Settings persist in `configs/settings.json` (debounced, atomic, flushed on shutdown).

## Project Structure

```
truly.py           Entry point: CLI args, wiring, uvicorn
app.py             FastAPI app factory: REST/WebSocket routes, auth, static files, debounced settings persistence
state.py           Settings/AppState models, validation, ranges and constants
sensitivity.py     R6 sensitivity conversion math and validation models (pure, testable)
control_loop.py    Recoil engine + rapid-fire loop (hardware-agnostic)
config_store.py    JSON config/settings storage: filename validation, locking, atomic writes
mouse/makcu.py     MAKCU hardware wrapper (button-state monitoring, move/click)
static/            Frontend: index.html, app.js, style.css
configs/           Game config files (r6.json, rust.json); settings.json is generated at runtime
tests/             pytest suite (sensitivity, engine, store, state, API, Playwright E2E)
install.bat        One-click Windows installer (creates .venv, installs requirements)
start.bat          Windows launcher (uses .venv Python)
run.bat            Thin launcher for a global Python install
requirements.txt   Runtime dependencies
requirements-dev.txt  Test dependencies (pytest, httpx, playwright)
AGENTS.md          Persistent project instructions for contributors/AI sessions
PROGRESS.md        Session progress, decisions, assumptions and remaining verification
CHANGELOG.md       Changes since v1.2.2
```

## API

| Method | Path | Description |
|---|---|---|
| GET | `/` | Web UI |
| WS | `/ws` | Live parameter updates (recoil, rapid fire, current gun) |
| GET | `/status` | State snapshot including `makcu_connected` and sensitivity scale |
| POST | `/auth` | Validate token (Bearer/X-Auth-Token) and set the `truly_token` HttpOnly cookie (204) |
| POST | `/toggle` | Toggle master recoil enable |
| POST | `/toggle-button` | Set master toggle button (`""`, `MMB`, `M4`, `M5`) |
| GET | `/sensitivity` | Sensitivity profile for current config file + metadata |
| PUT | `/sensitivity` | Save sensitivity profile for current config file |
| GET | `/config-files` | List game config files and current file |
| POST | `/config-files` | Create a config file (`{"filename": "rust"}`) |
| POST | `/config-files/switch` | Switch active config file |
| DELETE | `/config-files/{filename}` | Delete a config file (default `r6.json` protected) |
| GET | `/configs` | List gun presets in the active config file |
| POST | `/configs` | Save/overwrite a gun preset |
| DELETE | `/configs/{gun_name}` | Delete a gun preset |

Config filenames are restricted to `[A-Za-z0-9_- ]+.json`; `settings.json` is reserved. Gun preset fields: `pull_down` (0–300), `horizontal` (-300–300), `horizontal_delay_ms` (0–5000), `horizontal_duration_ms` (0–10000, 0 = forever).

## Testing

```powershell
pip install -r requirements-dev.txt
pytest
```

Tests use a fake hardware controller and temporary config directories; no MAKCU device is needed.

- **Unit / API / engine / storage tests** cover the sensitivity math, recoil compensator,
  rapid fire, config persistence, REST/WebSocket API and token auth/cookie/log-redaction.
- **Playwright E2E tests** (`tests/test_e2e_playwright.py`) drive a real headless browser
  (Edge/Chrome if installed, otherwise Playwright's bundled Chromium) through the full UI,
  mobile widths and token auth (fragment bootstrap, HttpOnly cookie, no token in request URLs).
  If no browser is available run once: `python -m playwright install chromium`.
- The Windows installer/launcher scripts can be tested non-interactively by setting
  `TRULY_NO_PAUSE=1` (suppresses the final “press any key” pause).

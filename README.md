# Truly Recoil

**v2.0.0** — Recoil compensation and rapid-fire controller for Windows, controlled from a simple browser UI and powered by a MAKCU hardware mouse emulator.

Truly Recoil ships with Rainbow Six Siege and Rust weapon presets, per-gun profile management, automatic conversion of the R6 presets to your own sensitivity, DPI, FOV and scope settings, and an optional deterministic Humanization layer for human-like recoil/rapid-fire variation. It can be controlled locally or from a phone/tablet on the same network.

## Supported platforms

| Item | Support |
|---|---|
| Operating system | Windows 10 and Windows 11 (x64). Tested on Windows 11 Pro x64; Windows 10 was not separately tested. The `.bat` installer/launcher are Windows-only; the Python app itself is not tested on other systems. |
| Python | **Python 3.10 or newer** (tested: 3.10.22, 3.11.9, 3.12.16, 3.13.18, 3.14.11). Python 3.9 and older are rejected by `install.bat` with a clear message. Python 3.15+ is untested. |
| Hardware | A connected MAKCU device (2-PC setup or compatible 1-PC setup). Current official firmware at release time: **V4.122**; Python `makcu` library **2.3.1**. |
| Privileges | No administrator rights are required for normal installation or use. |

> Python 3.10 is supported because pip resolves the newest compatible dependency versions for it (the newest FastAPI/Uvicorn/Starlette releases require Python 3.11+). Python 3.11–3.14 use the latest releases.

## Prerequisites

1. **Windows 10/11 x64** PC with internet access for the first install.
2. A **MAKCU device** connected to the gaming PC and your mouse connected as required by your setup. MAKCU device settings (polling, controller options) live in the MAKCU toolkit/web app (`app.makcu.com`).
3. **Python 3.10+** (see the release install steps below).
4. For the R6 sensitivity conversion: **Windows pointer speed 6/11 (default)** and **Enhance Pointer Precision off**. If you use a custom `MouseSensitivityMultiplierUnit` or `XFactorAiming` in `GameSettings.ini`, enter those values in the Sensitivity tab's Advanced section.

## Download and install (GitHub release)

1. Open the **Releases** page: <https://github.com/stratxgy/trulyrecoil/releases>
2. Download the latest **v2.0.0** release ZIP (`TrulyRecoil-v2.0.0.zip`) and extract it to a writable folder such as `Desktop` or `Documents` (avoid `Program Files`).
3. If Python is not installed (or is older than 3.10):
   - Download Python 3.11 or newer from <https://www.python.org/downloads/windows/>.
   - Run the installer and **tick "Add python.exe to PATH"** on the first screen.
   - Python 3.10 is also accepted; the installer tells you if the detected version is too old.
4. Double-click **`install.bat`** (first-time setup).
   - Creates a private `.venv` folder inside the Truly Recoil folder.
   - Installs all required packages from `requirements.txt` using that `.venv`.
   - Verifies the installation and prints **Installation complete!**
   - Safe to run multiple times. No administrator rights are needed.
   - If anything fails, the window stays open with an explanation.
5. Double-click **`start.bat`** to launch Truly Recoil.
   - Truly prints the web interface address(es) and starts the server.
   - On a normal launch (no command-line arguments) a native Windows **Yes/No** dialog asks whether to allow access from other devices on your local network. **No** is the default and recommended; click No (or close the dialog with **X**) for this PC only, or click Yes for phone/tablet access on the same Wi-Fi. It is fully usable with only a mouse.
   - Open the printed local address in your browser (default: `http://localhost:8000/`).
   - Connect your MAKCU device; the Status card shows **MAKCU: connected** once it is detected.

> **Single launcher:** `start.bat` is the only supported launcher. It always uses the local `.venv` Python created by `install.bat`, so you do not need to understand Python, pip, or virtual environments. Command-line options such as `--lan`, `--host`, `--port`, `--token` are passed through by `start.bat`; passing any argument skips the graphical dialog for unattended launches.

### Manual installation (developers only)

```powershell
pip install -r requirements.txt
python truly.py
```

## Using Truly Recoil

- **Recoil tab** – vertical pull-down, horizontal drift, horizontal delay/duration, "Only pull when RMB is also held".
- **Rapid Fire tab** – independent rapid-fire toggle key (or No key), fixed delay or randomized range.
- **Sensitivity tab** – Rainbow Six Siege sensitivity/DPI/FOV conversion (see below).
- **Humanize tab** – optional, deterministic variation for recoil movement and rapid-fire timing (see below).
- **Settings tab** – create/switch/delete game config files and save/overwrite/delete gun presets.
- **Status card** – master ON/OFF toggle, master toggle key, and MAKCU connection indicator.

### Permitted use and offline testing/simulation

- Use automation only where it is permitted (offline/local testing and simulation, practice, or games/leagues whose rules allow hardware macros).
- Truly Recoil only sends mouse moves/clicks through the MAKCU hardware emulator. It does not read game memory, inject into the game, or include anti-cheat bypass or detection-evasion logic.
- Automated tests and reproducible Humanization checks run offline against a fake controller (`tests/fakes.py`); no game or physical MAKCU is required for tests.

### Rainbow Six Siege sensitivity conversion

The shipped `configs/r6.json` presets were tuned for:

- Hipfire **4-4**, **800 DPI**
- **Advanced ADS**: **1.0x (Holo) = 60**, **2.5x (ACOG) = 67**
- Flash hider + vertical grip on all guns
- Windows pointer speed **6/11**, Enhance Pointer Precision off

You can use your own settings instead: open the **Sensitivity** tab, enter your DPI, hipfire X/Y sensitivity, ADS mode and per-scope ADS values (Standard or Advanced), vertical FOV, and current optic, then tick **"Convert recoil values to my R6 sensitivity"**. Conversion scales the recoil values at runtime and never modifies your gun config files. It is stored per game config file and **off by default**, so Rust and other games are unaffected.

- **Changed DPI?** Click **"Match baseline feel for my DPI"** to set hipfire sensitivity for the same cm/360 (e.g. 1600 DPI -> 2-2). Keep your ADS values.
- **Current Optic:** leave on **Auto (match baseline for selected gun)** if you use ACOG where available and Holo otherwise. Select your gun preset in the Settings tab so Auto knows which baseline scope to use.
- **Advanced section** (expandable) contains editable baseline values, INI multipliers, trim, other scope sliders, and per-gun baseline scope overrides.

**Unverified baseline assumptions (all editable in Advanced):** baseline FOV **90°**, aspect **4:3**, default INI multipliers **0.02 / 0.02**, and per-gun baseline scope defaults (ACOG 2.5x on attacker guns where available, Holo 1.0x on defender automatics). Only **1.0x = 60** and **2.5x = 67** have calibrated baseline ADS values; baseline values for other zoom levels are not invented. If the recoil feels slightly off, check your FOV/ADS mode/Windows pointer settings and use the Trim multiplier for fine tuning.

### Humanization (optional)

The **Humanize** tab adds optional human-like variation to recoil movement and rapid-fire timing. It is **disabled by default**, stored globally in `configs/settings.json`, and does not modify your gun presets or sensitivity profile.

- **Master toggle** turns Humanization on/off. **Simple** mode shows the main controls (movement jitter for both axes, rapid-fire timing jitter, deterministic seed). **Advanced** mode exposes separate vertical/horizontal movement jitter and the resample interval.
- **Movement jitter** multiplies the scaled recoil pull-down/horizontal values by a bounded random factor around 1.0. A fresh factor is sampled at most once per variation interval (default **100 ms**, allowed **20–1000 ms**), so RNG usage stays negligible.
- **Rapid-fire timing jitter** varies each rapid-fire delay by a bounded random factor after the existing fixed/random delay is chosen. The existing Rapid Fire **Randomize delay** range remains unchanged and independent; if both are enabled they combine (range selection first, then humanization timing variation).
- **Deterministic seed** (`0–2147483647`, default `1337`): the same seed and settings produce the exact same variation sequence on every run. **New Seed** picks another value without typing; movement and timing use independent seeded streams, making offline/fake-controller tests reproducible. The sequence restarts when a new seed is enabled/changed.
- **Bounds and validation:** jitter percentages are limited to **0–50%**, the variation interval to **20–1000 ms**, and the seed to `0–2147483647`. Invalid or extreme values are rejected in the browser, validated again by the API (HTTP 422), and corrupt per-field values in an older/custom `settings.json` fall back to safe defaults.
- **Reset to Defaults** restores all Humanization defaults and turns Humanization off without touching Recoil, Rapid Fire, Sensitivity or gun configs.
- **Mouse-only use:** toggle, Simple/Advanced mode buttons, sliders, New Seed and Reset are all clickable/tappable without a keyboard.
- **Performance:** when disabled, Humanization adds no random draws and no extra threads/dependencies. When enabled, recoil resamples movement factors at most once per interval (2 draws per interval, e.g. 20 draws/second at the 100 ms default) and rapid-fire uses one draw per click.
- Existing `settings.json` files without a `humanization` object load automatically with Humanization disabled (backward compatible).

## Local and LAN access

Truly always binds only to **localhost (`127.0.0.1`)** by default — other devices cannot connect unless you enable LAN access.

When LAN access is enabled (`--lan` or `--host 0.0.0.0`), Truly listens on all IPv4 interfaces so phones/tablets on your active LAN adapter can connect, but **only loopback/private/link-local/shared-address clients are accepted**: requests from global/public IP addresses are rejected (HTTP 403 / WebSocket close) even if a firewall or router forwards them. Use `--host <LAN-IP>` to bind a single adapter instead. Windows Firewall still decides which inbound connections reach the port; Truly never changes firewall rules or opens router ports automatically.

### Normal launch: graphical network access prompt

When you launch `start.bat` normally (double-click or run it with **no arguments**), a native Windows **Yes/No** dialog appears every time:

> **Truly Recoil - Network Access**
> Allow other devices on your local network to access Truly?
> **YES** – Phone, tablet, or another PC on the same Wi-Fi/LAN can open the Truly web interface using the network address of this PC. Localhost access on this PC still works. Use only on a trusted network; add `--token` (and HTTPS) for protection.
> **NO** – Only this PC can access Truly (localhost only). Recommended if you do not need phone/tablet control.

- It is a standard Windows dialog and is fully usable with **only a mouse** (click **Yes** or **No**).
- **No is the default button** for security (pressing Enter or closing the dialog with **X** counts as No).
- **Yes** enables LAN access (same as `--lan`) and the startup banner shows all detected Network URL(s). **No** keeps the secure localhost-only default.
- Truly never displays `0.0.0.0` as a browser address and never changes Windows Firewall. LAN mode accepts local/private clients only; do not knowingly forward the port or publish it to the public internet without HTTPS and a token.

### Unattended launches (command-line arguments)

Passing **any command-line argument** skips the graphical dialog, so scripts and shortcuts never block. Choose the network mode explicitly:

- `start.bat --lan` — enable LAN access without prompting (same as `--host 0.0.0.0`).
- `start.bat --host 127.0.0.1` — localhost-only without prompting.
- `start.bat --lan --token mysecret` — LAN access with authentication, no prompt.
- `start.bat --help` — show CLI help, no prompt.

`--lan` and `--host` cannot be combined with conflicting values.

### Phone, tablet, or another PC (same Wi-Fi/LAN)

Choose **Yes** in the dialog or run `start.bat --lan`. Truly detects usable local IPv4 addresses (default-route adapter first, plus other Ethernet/Wi-Fi/VPN/virtual adapters) and prints them alongside the localhost address:

```
  Truly Recoil v2.0.0
  Config: r6.json (37 presets)
  Local:    http://localhost:8000/
  Network:  http://192.168.1.25:8000/
            http://10.8.0.2:8000/
  Note: LAN access uses plain HTTP; add --token on untrusted networks.
  Note: Only local/private network clients are accepted.
  If another device cannot connect, allow Python/port 8000 through Windows Firewall (see README).
```

- The **Local** URL opens on this PC; the **Network** URL(s) are for other devices on the same network. Open the one belonging to your active Ethernet/Wi-Fi adapter (VPN/virtual adapters may also be listed).
- `0.0.0.0` is only a bind address — it is never displayed as a browser address.
- Truly never changes Windows Firewall. In LAN mode, non-local/public clients are rejected by the app; VPN/virtual adapters are still listed and reachable by local/private clients on those adapters. Use `--host <LAN-IP>` and Windows Firewall Private-profile rules for stricter single-adapter isolation.

### Windows Firewall troubleshooting

If another device cannot open the Network URL:

1. Make sure both devices are on the same network (not guest Wi-Fi / AP-isolated Wi-Fi).
2. Allow Python through Windows Firewall for **Private** networks when Windows prompts you (the prompt appears when using `--lan`).
3. Or run PowerShell **as administrator** once to add a private-network rule for the port (default 8000):

```powershell
New-NetFirewallRule -DisplayName "Truly Recoil (port 8000)" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000 -Profile Private
```

4. If you changed the port with `--port`, use that port in the rule and URL.
5. VPN clients, third-party firewalls, and router "AP isolation" settings can also block LAN connections.

## Authentication and HTTPS

- **Localhost use:** no token is required by default.
- **LAN use:** add a shared token so only people who know it can control Truly:

```bat
start.bat --lan --token mysecret
```

The console prints URLs containing a URL fragment such as `http://192.168.1.25:8000/#token=mysecret` for every address. Open the exact URL on each device.

- The `#token=...` fragment is **not sent to the server**, is not included in HTTP Referer headers, and is removed from the browser address bar/history immediately after load.
- The page exchanges it once via `POST /auth` using `Authorization: Bearer <token>` and receives an `HttpOnly`, `SameSite=Strict` cookie (also `Secure` when HTTPS is enabled). All later REST and WebSocket calls use the cookie, so the token is not part of request URLs.
- API clients can send `Authorization: Bearer <token>` or `X-Auth-Token`. Legacy `?token=...` URLs still work for compatibility but the fragment or `Authorization` header is preferred.
- Tokens are never written to access/application logs or auth error messages (access logs contain only client/method/path/status, never query strings). The startup banner and the `/auth` `Set-Cookie` response are the only places the token is intentionally displayed.

### Plain HTTP limitations and HTTPS options

By default Truly serves plain HTTP. On a LAN, anyone on the same network could sniff the token cookie, API/WebSocket traffic, and control data. Use Truly only on a network you trust, or enable encryption:

- **Built-in HTTPS** (standard uvicorn TLS):

  ```bat
  start.bat --lan --token mysecret --ssl-certfile cert.pem --ssl-keyfile key.pem
  ```

  `--ssl-certfile` and `--ssl-keyfile` must be provided together. A self-signed certificate works for personal use but browsers show a warning until trusted.

- **Reverse proxy (recommended for LAN)**: run Caddy or nginx to terminate HTTPS and forward to `http://127.0.0.1:8000` (keep Truly bound to localhost in that case).
- **VPN or SSH tunnel**: another simple way to encrypt remote access.
- Never expose Truly directly to the public internet without HTTPS and a token. Truly does not configure TLS, firewall rules, or router port-forwarding automatically.

## Command-line options

`start.bat` passes all options through to `truly.py`:

| Option | Default | Description |
|---|---|---|
| `--lan` | off | Enable LAN/phone access without the graphical prompt (same as `--host 0.0.0.0`); only local/private clients are accepted. |
| `--host <addr>` | `127.0.0.1` | Bind address. Localhost-only by default. Wildcard binds (`0.0.0.0`/`::`) accept only local/private clients; a specific IP binds only that adapter. Cannot be combined with `--lan`. |
| `--port <n>` | `8000` | Port to listen on. |
| `--token <value>` | none | Require a shared token. Prints `#token=...` URLs; browser exchanges it for an HttpOnly cookie. |
| `--ssl-certfile <pem>` | none | TLS certificate for built-in HTTPS (requires `--ssl-keyfile`). |
| `--ssl-keyfile <pem>` | none | TLS private key for built-in HTTPS (requires `--ssl-certfile`). |
| `-v`, `--verbose`, `--debug` | off | Verbose/debug logging, including every HTTP request. |

> The graphical network access dialog is shown only when `start.bat` is launched with **no arguments**. Passing any argument skips it entirely.

Examples:

```bat
start.bat                 # local launch: shows the Yes/No network dialog (default No)
start.bat --lan           # LAN access, no dialog
start.bat --host 127.0.0.1   # localhost only, no dialog
start.bat --lan --token mysecret
start.bat --lan --port 9000 --token mysecret
start.bat --lan --token mysecret --ssl-certfile cert.pem --ssl-keyfile key.pem
```

## Console logging

Default output is intentionally concise:

- Shows application name and version, loaded config file/preset count, and browser URLs.
- Routine successful HTTP requests (including the UI's `/status` polling) and the expected `/status` 401 while no token is present are **not** logged.
- Important errors and actionable warnings are logged with a consistent `time LEVEL name: message` format.
- MAKCU connection/disconnection messages are logged when the state changes; repeated identical reconnect errors are logged once.
- Use `start.bat --verbose` for full debug logging including every HTTP request.
- Press **Ctrl+C** in the console window to stop Truly; the engine and settings writer shut down cleanly and pending settings are flushed.

## Updating from an older version (including v1.2.2)

1. Download and extract the new release to a fresh folder.
2. Copy your existing `configs` folder into the new folder (or copy the new program files over your old folder, keeping your `configs`). **Back up `configs/` first.**
   - Keep `configs/r6.json`, `configs/rust.json`, any custom config files, and `configs/settings.json`.
   - Old settings files without new fields (sensitivity conversion, current config file, humanization) load automatically with safe defaults; conversion and Humanization start disabled.
   - Old gun presets (including legacy single-number values) are still readable and preserved when saving other guns.
3. Run `install.bat` in the new folder. If you copied only program files over an old folder, you can delete the old `.venv` first and let `install.bat` recreate it; upgrading over an existing healthy `.venv` also works.
4. Run `start.bat` and verify your gun presets and settings are present.

## Troubleshooting

| Problem | Fix |
|---|---|
| `[ERROR] Python 3.10 or newer was not found` or `Found: Python 3.9...` | Install Python 3.11+ from python.org and tick "Add python.exe to PATH"; use the `py` launcher if offered. Then run `install.bat` again. |
| `start.bat` says Truly is not installed | Run `install.bat` first. If it already succeeded, delete the `.venv` folder and run `install.bat` again. |
| Package download/install fails | Check your internet connection, proxy, or antivirus. Run `install.bat` again. You can delete `.venv` to start clean. |
| `.venv` creation fails | Move the folder to a writable location such as Desktop/Documents; avoid `Program Files` or very long paths. Make sure Python was installed with the default `venv`/`pip` options. |
| Browser says `TOKEN REQUIRED` | Open the exact printed URL including `#token=...` (or clear old cookies for the site and reopen the URL). |
| Phone/tablet can't open the page | Choose **Yes** in the startup dialog (or start with `--lan`), open the Network URL (not localhost), allow Python/port 8000 on Private networks in Windows Firewall, check VPN/AP isolation, and make sure both devices are on the same network. |
| No network dialog appeared | The dialog is shown only when `start.bat` is launched with no arguments. Arguments such as `--lan` or `--host 127.0.0.1` intentionally skip it for unattended use. If you double-click `start.bat` and still see no dialog, make sure Windows PowerShell is available (built into Windows 10/11). |
| Port already in use | Use another port, e.g. `start.bat --port 8001`, and open the printed URL. |
| MAKCU shows disconnected | Check the USB connection/driver and device firmware (official firmware at release time: V4.122). Truly retries in the background and logs the first connection failure; it logs again when the device connects. |
| R6 recoil is slightly off | Confirm Windows pointer speed is 6/11 with Enhance Pointer Precision off, set your in-game ADS mode/values and FOV correctly, select the right gun preset and optic, and use Advanced -> Trim for fine tuning. Baseline FOV/aspect/scope defaults are editable assumptions. |

## Project structure

```
truly.py           Entry point: CLI (--lan/--host/--port/--token/--ssl-*/--verbose), startup banner, uvicorn
version.py         Application version (single source: 2.0.0)
app.py             FastAPI factory: REST/WebSocket routes, token/cookie auth, sanitized access logs, static files
state.py           Settings/AppState (thread-safe), validation, defaults and constants
sensitivity.py     Pure R6 sensitivity/DPI/FOV conversion math and Pydantic profile models
humanization.py    Pure deterministic Humanization model, bounds, seeded RNG and delayed timing jitter
control_loop.py    RecoilCompensator + ControlEngine (recoil and rapid-fire threads)
config_store.py    Locked, atomic JSON config/settings storage with filename validation
mouse/makcu.py     MAKCU hardware wrapper (connect, button monitoring, move/click)
static/            index.html, app.js, style.css (no build step)
configs/           r6.json, rust.json (presets); settings.json is generated at runtime (gitignored)
tests/             pytest suite incl. Playwright real-browser E2E and launcher/release checks
install.bat        One-click Windows installer (detects Python, creates .venv, installs requirements)
start.bat          Single supported launcher (CLI options pass through; no-arg launch shows network dialog)
network_prompt.ps1 Native Windows Yes/No network access dialog used by start.bat (built-in PowerShell/WinForms)
requirements.txt   Runtime dependencies
requirements-dev.txt  Test/dev dependencies (pytest, httpx, playwright)
AGENTS.md          Contributor/AI project instructions
PROGRESS.md        Work log, decisions, assumptions and remaining verification
CHANGELOG.md       Full changelog
RELEASE_NOTES.md   GitHub release notes
LICENSE.txt        License status (no OSI license declared) and attribution note
contributors.txt   Contributor attribution
```

## API summary

| Method | Path | Description |
|---|---|---|
| GET | `/` | Web UI shell (public; API protected by token when set) |
| POST | `/auth` | Validate token and set `truly_token` HttpOnly cookie (204) |
| WS | `/ws` | Live recoil/rapid-fire/current-gun updates |
| GET | `/status` | State snapshot incl. app `version`, `makcu_connected`, sensitivity scale, `current_gun` |
| POST | `/toggle`, `/toggle-button` | Master recoil enable / toggle key |
| GET/PUT | `/sensitivity` | Sensitivity profile for the active config file |
| GET/PUT | `/humanization` | Global Humanization profile (disabled by default; validated bounds) |
| POST | `/humanization/reset` | Reset Humanization settings to defaults (off) |
| GET/POST | `/config-files`, `/config-files/switch` | List/create/switch game config files |
| DELETE | `/config-files/{filename}` | Delete config file (default `r6.json` protected) |
| GET/POST | `/configs` | List/save gun presets in the active config file |
| DELETE | `/configs/{gun_name}` | Delete gun preset |

Config filenames are restricted to `[A-Za-z0-9_- ]+.json`; `settings.json` is reserved. Gun preset fields: `pull_down` (0–300), `horizontal` (-300–300), `horizontal_delay_ms` (0–5000), `horizontal_duration_ms` (0–10000, 0 = forever).

## Developer setup and testing

```powershell
pip install -r requirements-dev.txt
python truly.py
pytest
```

- Unit/API/engine/storage/security tests use a fake MAKCU controller and temporary config directories; no MAKCU hardware is needed. `tests/test_humanization.py` covers validation, deterministic seeded movement/timing sequences, offline fake-controller engine runs, persistence, legacy settings and reset.
- Playwright real-browser E2E tests (`tests/test_e2e_playwright.py`) cover the full desktop UI flow, Humanization UI/persistence/reset, token auth/cookie bootstrap, and mobile responsiveness (320–390 px). They prefer installed Edge/Chrome; on a machine without them run once: `python -m playwright install chromium`.
- The frontend uses a single system-safe font stack and shared theme variables with no external font/network dependency; all controls are usable with a mouse/touch.
- Useful checks:

```powershell
node --check static/app.js
python -m pytest -q
python -m pytest tests/test_e2e_playwright.py -q
install.bat      # or TRULY_NO_PAUSE=1 install.bat in scripts/CI
start.bat --help
```

- `TRULY_NO_PAUSE=1` suppresses the final pause in `install.bat`/`start.bat` for automated checks.
- Tests were verified on Windows 11 Pro x64 with Python 3.10.22, 3.11.9, 3.12.16, 3.13.18 and 3.14.11 using the same physical machine (standalone Python builds for 3.10/3.12/3.13/3.14). No separate physical test PCs or Windows 10 machines were used.

## Contributor attribution

See [`contributors.txt`](contributors.txt):

- **secretlay3r** — cleaning up code
- **blainsage** — suggesting to add the Windows Firewall port 8000 instructions
- **Swipez200 (risentrappe)** — code cleanup (pull request #4)

## Official documentation & references

- Repository: <https://github.com/stratxgy/trulyrecoil>
- Releases: <https://github.com/stratxgy/trulyrecoil/releases>
- Issues: <https://github.com/stratxgy/trulyrecoil/issues>
- Ubisoft — FOV and Input Sensitivity: <https://ubisoft.com/en-au/game/rainbow-six/siege/news-updates/6kY6b5JByBY3P6vQWWinla/fov-and-input-sensitivity>
- Ubisoft — Guide to ADS Sensitivity in Y5S3: <https://ubisoft.com/en-us/game/rainbow-six/siege/news-updates/3IMlDGlaRFgdvQNq3BOSFv/guide-to-ads-sensitivity-in-y5s3>
- MAKCU device settings/toolkit: <https://app.makcu.com> (per MAKCU documentation)
- Python downloads: <https://www.python.org/downloads/windows/>

**License:** No open-source license file or explicit license grant was present in the original repository when v2.0.0 was prepared. No license is invented by this release; see [`LICENSE.txt`](LICENSE.txt) for the factual license status and [`contributors.txt`](contributors.txt) for attribution. Official release archives are distributed by the repository owner through GitHub Releases. Contact the repository owner for permission to reuse or redistribute the source outside the official release.

# Truly Recoil v2.0.0

**Released:** 2026-12-31

Recoil compensation and rapid-fire controller for Windows with a browser UI, powered by a MAKCU hardware mouse emulator. This is the first major release since v1.2.2 and consolidates all improvements made on the recovery branch.

## Highlights

- **One-click Windows setup** — run `install.bat` once, then launch with `start.bat`. No administrator rights or Python/pip knowledge needed. Python 3.10–3.14 supported; older versions are detected with clear instructions.
- **Rainbow Six Siege sensitivity conversion** — use your own hipfire X/Y sensitivity, DPI, FOV, aspect ratio, ADS mode (Standard or Advanced), per-scope ADS values and optic; the shipped R6 presets are converted at runtime (off by default, per config file; Rust unaffected).
- **Optional deterministic Humanization** — add bounded, human-like recoil movement and rapid-fire timing variation from the Humanize tab. Disabled by default; Simple/Advanced modes, reproducible seed, Reset to Defaults, persisted in settings, mouse/touch friendly, negligible CPU when off. Existing Rapid Fire "Randomize delay" remains independent and can be combined.
- **Localhost-only by default; safer LAN option** — a native Windows Yes/No dialog on normal `start.bat` launches asks whether to allow local-network access (default **No**, closing = No, mouse friendly). Choose Yes or run `start.bat --lan` to bind all interfaces for phone/tablet access; wildcard binds accept only loopback/private/local clients (public/global clients are rejected). Use `--host <LAN-IP>` for a single adapter.
- **Hardened auth** — optional shared token (`--token`) is exchanged via `#token=...` URL fragment for an `HttpOnly`, `SameSite=Strict` cookie; tokens never appear in request URLs, logs or error bodies.
- **Optional HTTPS** — built-in `--ssl-certfile` / `--ssl-keyfile` options, or use a reverse proxy on localhost.
- **Cleaner console** — concise startup banner with version/config/URLs; routine HTTP polling suppressed; `--verbose` for troubleshooting.
- **More reliable controls** — time-based fractional recoil movement, independent rapid-fire thread, fixed rapid-fire scheduling, UI sync race fixes, persisted settings validation and atomic writes.
- **Consistent UI** — unified dark theme variables, one system-safe font stack for all controls (no external font request), consistent buttons/inputs/toggles, focus-visible outlines, five-tab responsive layout down to 320 px, and visible app version in the footer.
- **Expanded presets** — R6 `scorpion-evo-3-a1` and `spsmg9` added; Rust presets for assault rifle, mp5a4 and HMLMG refreshed.
- **Single launcher** — `start.bat` is the only supported launcher; the redundant legacy launcher and dead MAKCU helpers were removed. `install.bat` creates a local `.venv` and installs pinned-range dependencies.

## Permitted use / fair play

Truly Recoil is an external hardware macro tool. It only sends mouse moves/clicks through the MAKCU hardware emulator; it does **not** read game memory, inject code, or include anti-cheat bypass or detection-evasion features. Many games and leagues restrict macros or third-party assistance (for example, BLAST R6 rules treat macros as cheating). Use automation only where permitted — offline testing/simulation, practice, or games/leagues that allow it — and check the rules before use. Use at your own risk; the author is not responsible for account penalties. Not affiliated with or endorsed by Ubisoft, Facepunch or the MAKCU project.

## Installation (Windows 10/11 x64)

1. Download `TrulyRecoil-v2.0.0.zip` and extract it to a writable folder such as Desktop or Documents (avoid `Program Files`). Paths with spaces and Unicode characters are supported.
2. Install **Python 3.10 or newer** from <https://www.python.org/downloads/windows/> if needed, ticking "Add python.exe to PATH".
3. Double-click **`install.bat`** and wait for "Installation complete!" (internet access is needed on the first install to download Python packages).
4. Double-click **`start.bat`**. A native Windows Yes/No dialog asks whether other devices on your local network may access Truly (**No** is the default; closing counts as No). Click No for localhost-only (`http://localhost:8000/`), or Yes for phone/tablet access on the same Wi-Fi/LAN.
5. Connect your MAKCU device; the Status card shows `MAKCU: connected` once detected.

For unattended LAN access: `start.bat --lan` (optionally add `--token mysecret`). If another device cannot connect after choosing Yes, allow Python/port 8000 on **Private** networks in Windows Firewall — see README troubleshooting.

## Updating from v1.2.2 or earlier

Back up your `configs/` folder, copy it into the new extracted folder (keep `r6.json`, `rust.json`, custom configs and `settings.json`), run `install.bat` (delete an old `.venv` first if copying files over an existing folder), then start with `start.bat`. Old presets (including legacy single-number gun values) and old `settings.json` files load automatically; sensitivity conversion and Humanization start disabled. No existing config or unrelated user value is rewritten.

## Supported environments

- **OS:** Windows 10/11 x64. Tested on Windows 11 Pro x64 (non-elevated user); Windows 10 and non-Windows systems were not separately tested.
- **Python:** 3.10 or newer; final v2.0.0 tests passed on Python 3.10.22, 3.11.9, 3.12.16, 3.13.18 and 3.14.11 on the same Windows 11 PC using standalone Python builds. Python 3.9 is rejected by `install.bat` with detected-version instructions. Python 3.15+ is untested.
- **Hardware:** a connected MAKCU device (2-PC setup or compatible 1-PC setup); official firmware at release time **V4.122**, Python `makcu` **2.3.1**.
- **Privileges:** normal installation/use requires no administrator rights and does not modify firewall rules.
- **Runtime dependencies:** declared with upper bounds in `requirements.txt` (`fastapi`, `uvicorn[standard]`, `pydantic`, `makcu`); no new runtime dependencies were added for Humanization.

## Known limitations / manual verification still recommended

- Physical MAKCU hardware movement/clicks, disconnect/reconnect behavior, in-game R6 calibration and subjective in-game feel of Humanization were verified only by simulation/fake-controller tests, not by physical hardware actuation in this release audit.
- R6 baseline assumptions are editable in Advanced: baseline FOV 90°, aspect 4:3, default INI multipliers 0.02/0.02, per-gun scope defaults (ACOG on attacker guns where available, Holo otherwise), and calibrated ADS values 1.0x = 60 / 2.5x = 67 only. Windows pointer speed must be 6/11 with Enhance Pointer Precision off.
- LAN mode uses plain HTTP unless HTTPS is enabled; anyone on the same trusted network can sniff traffic/cookies. Use `--token` (and HTTPS/reverse proxy/VPN) on untrusted networks. Built-in HTTPS with real certificates and reverse proxies were not integration-tested.
- Real mobile browsers/touch devices, router/firewall configurations, separate physical PCs, Windows 10 and long-duration soak testing were not separately verified. Automated browser E2E ran on headless Edge/Chrome on the same Windows 11 PC.
- Humanization provides bounded movement/timing variation only (no aim prediction or complex behavioral model).

## License and attribution

No open-source license file or explicit license grant was present in the original repository when this release was prepared. No license is invented by this release; see `LICENSE.txt` for the factual license status and `contributors.txt` for contributor attribution (original author `stratxgy`; contributors `secretlay3r`, `blainsage`, `Swipez200 (risentrappe)`). Official release archives are published by the repository owner via GitHub Releases. Contact the repository owner for permission to reuse or redistribute the source outside the official release.

## Verification summary

- Full pytest suite including real-browser Playwright E2E, security, Humanization, release metadata and launcher checks.
- Python 3.10–3.14 compatibility matrix on final code (see README for details).
- Fresh extraction of `TrulyRecoil-v2.0.0.zip` tested in a path with spaces and Unicode characters: `install.bat`, `pip check`, startup/HTTP endpoints and `start.bat --help`.
- `node --check static/app.js` and `pip check` clean.
- The release archive's SHA-256 checksum is published alongside the ZIP asset.

See `README.md` for full instructions and `CHANGELOG.md` for every change since v1.2.2.

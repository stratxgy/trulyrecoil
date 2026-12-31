# Truly Recoil v1.3.0

Recoil compensation and rapid-fire controller for Windows with a browser UI, powered by a MAKCU hardware mouse emulator.

## Highlights

- **Rainbow Six Siege sensitivity conversion** — use your own sensitivity, DPI, FOV and scope ADS settings; the shipped R6 presets are converted automatically at runtime (off by default, per config file; Rust unaffected).
- **Optional Humanization** — add human-like recoil movement and rapid-fire timing variation from the new Humanize tab. Disabled by default; Simple/Advanced modes, deterministic seed for reproducible offline testing, bounded validation, Reset to Defaults, persisted across restarts, mouse/touch friendly, negligible CPU when off. Existing Rapid Fire randomization is unchanged and can be combined with humanization timing jitter.
- **Consistent UI** — unified dark theme variables, one system-safe font stack for all controls (no external font request), consistent buttons/fields, five responsive tabs down to 320 px.
- **One-click Windows setup** — double-click `install.bat` once, then launch with `start.bat`. No administrator rights, no pip/venv knowledge required. Python 3.10–3.14 supported; older versions are detected with clear instructions.
- **Phone/tablet access made easy** — localhost-only by default; a native Windows Yes/No dialog on every normal `start.bat` launch asks whether to allow LAN access (default No, closing = No, mouse-friendly). Choose Yes or run `start.bat --lan` to print reachable LAN URLs for your active adapters; command-line arguments skip the dialog for unattended use.
- **Hardened auth** — optional shared token (`--token`) is exchanged for an HttpOnly SameSite cookie; tokens never appear in request URLs or logs.
- **Optional HTTPS** — built-in `--ssl-certfile` / `--ssl-keyfile` options, or use a reverse proxy.
- **Cleaner console** — concise startup banner with version/config/URLs; routine HTTP polling is suppressed; `--verbose` available for troubleshooting.
- **More reliable controls** — accurate time-based recoil movement, independent rapid-fire thread, fixed rapid-fire timing, UI sync race fixes, responsive mobile layout.
- **Expanded presets** — added `scorpion-evo-3-a1` and `spsmg9` to the R6 config; refreshed Rust values for assault rifle, mp5a4 and HMLMG.

## Important notes

- **Fair play:** this is an external hardware macro tool. Check your game/league rules before use (e.g. BLAST R6 rules treat macros as cheating). Not affiliated with Ubisoft, Facepunch or MAKCU.
- **R6 baseline assumptions** (editable in Sensitivity → Advanced): baseline FOV 90°, aspect 4:3, default INI multipliers 0.02/0.02, per-gun scope defaults (ACOG on attacker guns where available, Holo otherwise), and calibrated ADS values 1.0x = 60 / 2.5x = 67 only. Windows pointer speed must be 6/11 with Enhance Pointer Precision off.
- **Security:** LAN mode uses plain HTTP unless you enable HTTPS. Use `--lan --token <secret>` on trusted networks, or HTTPS behind a reverse proxy/VPN. Do not expose Truly to the public internet without HTTPS and a token.
- **Hardware:** physical MAKCU movement/click behavior and in-game R6 calibration were not automatically tested in CI; verify in your environment. Official MAKCU firmware at release time: V4.122.

## Installation (Windows 10/11 x64)

1. Download and extract the v1.3.0 ZIP to a writable folder (Desktop/Documents).
2. Install Python 3.10+ from python.org (tick "Add python.exe to PATH") if you don't already have it.
3. Double-click `install.bat` and wait for "Installation complete!".
4. Double-click `start.bat`. On a normal launch a native Windows Yes/No dialog asks whether to allow access from other devices on your local network (**No** is the default and closing it counts as No). Click No for localhost-only, or Yes for phone/tablet access on the same Wi-Fi. Passing command-line arguments skips the dialog.
5. For unattended LAN access: `start.bat --lan` (optionally add `--token mysecret`).

## Updating from v1.2.2 or earlier

Keep/copy your existing `configs/` folder (back it up first), run `install.bat` in the new folder (delete the old `.venv` first if you copy files over an existing folder), then start with `start.bat`. Existing gun presets and old `settings.json` files load automatically with sensitivity conversion and Humanization disabled by default.

## Known limitations / manual verification still recommended

- Physical MAKCU hardware movement/clicks, in-game recoil calibration, and subjective in-game feel of Humanization.
- Humanization is validated and tested offline with a seeded fake controller; its effect is bounded movement/timing variation, not aim prediction or advanced behavioral modeling.
- HTTPS with real certificates (built-in TLS or reverse proxy) was not integration-tested.
- Tested on one Windows machine (Windows 11 Pro x64) with Python 3.10.22, 3.11.9, 3.12.16, 3.13.18 and 3.14.11; not tested on separate physical PCs, Windows 10, non-Windows OS, or Python 3.15+.
- Real mobile browsers/touch devices, LAN firewall/router configurations, and long-duration soak testing.

See `README.md` for full instructions and `CHANGELOG.md` for every change since v1.2.2.

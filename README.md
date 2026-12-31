# Truly Recoil


A recoil control script with a web UI, powered by a makcu.

I've not tried it, but people say it works on 1pc.

The default config has R6 and Rust guns but you can use it for any game.

## Preview

### Web UI
<img src="https://raw.githubusercontent.com/stratxgy/stratxgy.github.io/main/trulyimages/ui.png" width="250"/>

### Demo
[![Truly Demo](https://img.youtube.com/vi/ysIKCjLv5eo/maxresdefault.jpg)](https://www.youtube.com/watch?v=ysIKCjLv5eo)

> [!IMPORTANT]
> If the recoil is slightly off make sure your windows mouse sensitivity is set to the default.

## Requirements
- Python 3.10+
- A makcu

> [!NOTE]
> By default, the recoil is set to work with the flash hider + vertical grip on ALL guns.
## Setup (Windows)

1. Download and install [Python 3.10–3.14](https://www.python.org/downloads/windows/). Make sure to check **Add Python to PATH** when installing.
2. Download the ZIP from the [latest release](https://github.com/stratxgy/trulyrecoil/releases/latest).
3. Right-click the ZIP file and select **Extract All**.
4. Open the extracted folder and double-click `install.bat`.
5. Once installation is complete, double-click `start.bat`.
6. Choose **Yes** if you want to access the web UI from another device, or **No** if you're using the same PC.
7. Open the URL shown in the console using your browser.

**That's it!** You only need to run `install.bat` the first time. After that, just double-click `start.bat` whenever you want to launch Truly.

## Usage
Double-click `start.bat`, or run (terminal)
```bash
python truly.py
```
The console will print the URL to open:
```
  Truly Recoil v2.0.0
  Config: r6.json (37 presets)
  Local:    http://localhost:8000/
  LAN/phone access: start.bat --lan   (localhost-only by default)
```
Open that URL in any browser (works from your phone too when LAN access is enabled).
## Controls
- **Vertical (Pull-down)** -- how much the mouse pulls down while holding LMB
- **Horizontal (Side-to-side)** -- left/right compensation (negative = left, positive = right)
- **Horizontal Delay** -- how long LMB must be held before horizontal kicks in (ms)
- **Horizontal Duration** -- how long horizontal lasts after the delay (0 = forever)
- **Toggle key** -- choose which mouse button (M4, M5, or Middle Mouse) toggles recoil on/off
- **Rapid Fire** -- click delay and optional random range, with its own toggle key
- **Sensitivity** -- optional Rainbow Six Siege sensitivity/DPI/FOV conversion (off by default)
- **Humanize** -- optional deterministic movement/timing variation (off by default)
- **Settings** -- create/switch/delete game config files and save/overwrite/delete gun presets
## Gun Configs
Save and load per-gun settings from the web UI. Configs are stored in `configs/` as JSON files (created automatically).
## Accessing from another device
By default Truly only accepts connections on this PC (`http://localhost:8000`). Both devices must be on the same network (same Wi-Fi/LAN). On a normal launch (no arguments), a native Windows Yes/No dialog asks whether other devices on your local network may access Truly. **No** is the default button and closing the dialog with **X** counts as No; it is usable with only a mouse (dialog script: `network_prompt.ps1`). Choose **Yes** (or run `start.bat --lan`) to print the network address(es) to open on the other device on port 8000, e.g. `http://192.168.x.x:8000`.

# Truly Recoil
> [!CAUTION]
> By default this program uses the settings it was tuned for and does not automatically account for your dpi, sens, windows sens or any other sensitivities. The current sens for r6 is 4-4 800 dpi 60 holo 67 acog advanced zoom. You can use the Sensitivity tab to convert the values to your own R6 settings, or manually tweak the values.


A recoil control script with a web UI, powered by a makcu.

I've not tried it, but people say it works on 1pc.

The default config has R6 and Rust guns but you can use it for any game.

## Preview

### Web UI
<img src="https://raw.githubusercontent.com/stratxgy/stratxgy.github.io/main/trulyimages/ui.png" width="250"/>

### Demo
[![Truly Demo](https://img.youtube.com/vi/ysIKCjLv5eo/maxresdefault.jpg)](https://www.youtube.com/watch?v=ysIKCjLv5eo)

> [!IMPORTANT]
> The MAKXD (the new makcu) will have built-in advanced RCS, effectively making this tool obsolete. It is not clear whether it will work on the old Makcu, but either way this will stop being maintained eventually due to that issue. Also, if the recoil is slightly off make sure your windows mouse sensitivity is set to the default.

## Requirements
- Python 3.10+
- A makcu

> [!NOTE]
> By default, the recoil is set to work with the flash hider + vertical grip on ALL guns.
## Setup
Download the v2.0.0 release, extract it to a folder such as Desktop or Documents, then double-click `install.bat` (first time only) and `start.bat`.
Or install manually (terminal)
```bash
pip install -r requirements.txt
```
If another device can't connect on port 8000, allow it in Windows firewall (powershell)
```powershell
New-NetFirewallRule -DisplayName "Open Port 8000" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000
```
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

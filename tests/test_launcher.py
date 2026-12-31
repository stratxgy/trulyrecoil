"""Regression checks for the Windows launcher and native network dialog."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
START_BAT = ROOT / "start.bat"
PROMPT_PS1 = ROOT / "network_prompt.ps1"


def test_start_bat_prompts_only_without_arguments():
    text = START_BAT.read_text(encoding="utf-8")
    # Normal launch (no args) -> native dialog; any argument jumps to :launch first.
    prompt_pos = text.index('network_prompt.ps1')
    skip_pos = text.index('if not "%~1"=="" goto :launch')
    assert skip_pos < prompt_pos
    assert "powershell" in text[skip_pos:prompt_pos].lower()

    # Default No/close = no --lan; only errorlevel 0 (Yes) adds --lan.
    assert 'set "LAN_ARG="' in text
    assert 'if errorlevel 1 goto :launch' in text
    assert 'set "LAN_ARG=--lan"' in text
    assert text.index('if errorlevel 1 goto :launch') < text.index('set "LAN_ARG=--lan"')

    # Explicit arguments are preserved and LAN_ARG appended when selected.
    assert '"%VENV_PY%" "%SCRIPT_DIR%truly.py" %* %LAN_ARG%' in text
    # Prompt happens after installation/dependency checks.
    assert text.index('if errorlevel 1 goto :not_installed') < prompt_pos
    assert 'PYTHONUTF8=1' in text


def test_network_prompt_defaults_to_no_and_is_mouse_friendly():
    text = PROMPT_PS1.read_text(encoding="utf-8")
    assert "Add-Type -AssemblyName System.Windows.Forms" in text
    assert "MessageBox]::Show" in text
    assert "MessageBoxButtons]::YesNo" in text
    assert "MessageBoxIcon]::Question" in text
    assert "MessageBoxDefaultButton]::Button2" in text  # second button = No is default
    assert "DialogResult]::Yes) { exit 0 }" in text
    assert "exit 1" in text

    # Clear explanation shown to the user.
    for phrase in (
        "Allow other devices on your local network to access Truly?",
        "YES -",
        "NO -",
        "trusted network",
        "Windows Firewall",
        "localhost",
    ):
        assert phrase in text


def test_network_prompt_is_valid_powershell():
    powershell = shutil.which("powershell")
    if not powershell:
        pytest.skip("Windows PowerShell not available")
    path = str(PROMPT_PS1).replace("'", "''")
    result = subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-Command",
            f"$null = [scriptblock]::Create((Get-Content -Raw -LiteralPath '{path}'))",
        ],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr or result.stdout


def test_readme_documents_graphical_prompt():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for phrase in (
        "native Windows",
        "Yes/No",
        "default button",
        "closing the dialog with **X** counts as No",
        "only a mouse",
        "no arguments",
        "network_prompt.ps1",
    ):
        assert phrase in readme, phrase

"""Release metadata / packaging checks for v2.0.0."""
import re
from pathlib import Path

from version import __version__

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_consistent_v2_0_0():
    assert __version__ == "2.0.0"
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'(?m)^version\s*=\s*"([^"]+)"', pyproject)
    assert match is not None and match.group(1) == __version__
    for name in ("CHANGELOG.md", "RELEASE_NOTES.md", "README.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert f"v{__version__}" in text, f"missing v{__version__} in {name}"
    index = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert f"v{__version__}" in index
    assert 'id="app-version"' in index


def test_run_bat_removed_and_no_references_in_docs():
    assert not (ROOT / "run.bat").exists()
    for name in ("README.md", "AGENTS.md", "RELEASE_NOTES.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "run.bat" not in text, f"stale run.bat reference in {name}"


def test_release_package_contains_required_files():
    required = [
        "install.bat",
        "start.bat",
        "network_prompt.ps1",
        "humanization.py",
        "truly.py",
        "requirements.txt",
        "requirements-dev.txt",
        "pyproject.toml",
        "version.py",
        "README.md",
        "CHANGELOG.md",
        "RELEASE_NOTES.md",
        "LICENSE.txt",
        "AGENTS.md",
        "PROGRESS.md",
        "contributors.txt",
        "static/index.html",
        "static/app.js",
        "static/style.css",
        "mouse/makcu.py",
        "configs/r6.json",
        "configs/rust.json",
    ]
    for rel in required:
        assert (ROOT / rel).is_file(), f"missing release file: {rel}"
    contributors = (ROOT / "contributors.txt").read_text(encoding="utf-8")
    for name in ("secretlay3r", "blainsage", "Swipez200"):
        assert name in contributors
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"humanization"' in pyproject
    installer = (ROOT / "install.bat").read_text(encoding="utf-8")
    assert "humanization" in installer
    # Generated/runtime files must not be part of the repository tree.
    assert ".venv/" in (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "configs/settings.json" in (ROOT / ".gitignore").read_text(encoding="utf-8")

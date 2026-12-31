"""Release metadata / packaging checks for v1.3.0."""
import re
from pathlib import Path

from version import __version__

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_consistent_v1_3_0():
    assert __version__ == "1.3.0"
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'(?m)^version\s*=\s*"([^"]+)"', pyproject)
    assert match is not None and match.group(1) == __version__
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "v1.3.0" in changelog
    release_notes = (ROOT / "RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert "v1.3.0" in release_notes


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
    # Generated/runtime files must not be part of the repository tree.
    assert not (ROOT / ".venv").exists() or (ROOT / ".venv").is_dir()
    assert ".venv/" in (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "configs/settings.json" in (ROOT / ".gitignore").read_text(encoding="utf-8")

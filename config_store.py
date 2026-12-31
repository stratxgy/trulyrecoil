"""JSON config and settings persistence with filename validation and atomic writes."""
from __future__ import annotations

import json
import logging
import os
import tempfile
import threading

from state import (
    CONFIG_FILENAME_RE,
    DEFAULT_CONFIG_FILE,
    SETTINGS_FILENAME,
)

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "configs")


class ConfigError(Exception):
    """Base class for config store errors."""


class InvalidFilenameError(ConfigError, ValueError):
    """Filename is empty, malformed, or contains path separators."""


class ReservedFilenameError(InvalidFilenameError):
    """Filename is reserved (e.g. settings.json)."""


class DefaultConfigError(ConfigError):
    """Attempt to delete the protected default config file."""


class ConfigExistsError(ConfigError):
    """Config file already exists."""


class ConfigNotFoundError(ConfigError):
    """Config file does not exist."""


def normalize_filename(filename: str) -> str:
    """Validate and normalize a config filename (adds ``.json`` if missing).

    Only plain basenames matching ``[A-Za-z0-9_- ]+.json`` are accepted, so
    path traversal such as ``../evil.json`` is rejected.
    """
    if not isinstance(filename, str):
        raise InvalidFilenameError("Filename must be a string.")
    name = filename.strip()
    if not name:
        raise InvalidFilenameError("Filename cannot be empty.")
    if name.casefold().endswith(".json"):
        name = name[:-5] + ".json"
    else:
        name += ".json"
    if (
        not CONFIG_FILENAME_RE.match(name)
        or os.path.basename(name) != name
        or "/" in name
        or "\\" in name
    ):
        raise InvalidFilenameError(
            "Invalid config filename. Use only letters, numbers, spaces, '_' or '-' "
            "followed by .json."
        )
    return name


def _is_reserved(filename: str) -> bool:
    return filename.casefold() == SETTINGS_FILENAME.casefold()


class ConfigStore:
    """Thread-safe, atomically-written JSON storage under a config directory."""

    def __init__(self, config_dir: str = DEFAULT_CONFIG_DIR):
        self.config_dir = config_dir
        os.makedirs(self.config_dir, exist_ok=True)
        self._lock = threading.RLock()

    # -- paths -------------------------------------------------------------
    def _path(self, filename: str) -> str:
        return os.path.join(self.config_dir, filename)

    def _game_config_path(self, filename: str) -> str:
        name = normalize_filename(filename)
        if _is_reserved(name):
            raise ReservedFilenameError("'settings.json' is reserved for global settings.")
        return self._path(name)

    # -- low level ---------------------------------------------------------
    def _read_json(self, path: str) -> dict:
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("Error reading %s: %s", path, e)
            return {}
        return data if isinstance(data, dict) else {}

    def _atomic_write(self, path: str, data) -> None:
        directory = os.path.dirname(path) or "."
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, path)
        except BaseException:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            raise

    # -- game config files -------------------------------------------------
    def read_configs(self, filename: str = DEFAULT_CONFIG_FILE) -> dict:
        path = self._game_config_path(filename)
        with self._lock:
            return self._read_json(path)

    def write_configs(self, filename: str, configs: dict) -> None:
        path = self._game_config_path(filename)
        with self._lock:
            self._atomic_write(path, configs)

    def save_gun(self, filename: str, gun_name: str, gun_data: dict) -> None:
        """Atomically upsert a single gun entry (read-modify-write under lock)."""
        path = self._game_config_path(filename)
        with self._lock:
            configs = self._read_json(path)
            configs[gun_name] = gun_data
            self._atomic_write(path, configs)

    def delete_gun(self, filename: str, gun_name: str) -> bool:
        """Atomically delete a gun entry; returns False if it was not present."""
        path = self._game_config_path(filename)
        with self._lock:
            configs = self._read_json(path)
            if gun_name not in configs:
                return False
            del configs[gun_name]
            self._atomic_write(path, configs)
            return True

    def list_config_files(self) -> list[str]:
        try:
            with self._lock:
                entries = os.listdir(self.config_dir)
        except OSError:
            return []
        files = [
            name
            for name in entries
            if name.endswith(".json")
            and not name.startswith(".tmp-")
            and not _is_reserved(name)
            and CONFIG_FILENAME_RE.match(name)
            and os.path.isfile(self._path(name))
        ]
        return sorted(files)

    def create_config_file(self, filename: str) -> str:
        path = self._game_config_path(filename)
        name = os.path.basename(path)
        with self._lock:
            if os.path.exists(path):
                raise ConfigExistsError(f"Config file '{name}' already exists.")
            self._atomic_write(path, {})
        return name

    def delete_config_file(self, filename: str) -> None:
        name = normalize_filename(filename)
        if name.casefold() == DEFAULT_CONFIG_FILE.casefold():
            raise DefaultConfigError("Cannot delete default config.")
        if _is_reserved(name):
            raise ReservedFilenameError("'settings.json' is reserved for global settings.")
        path = self._path(name)
        with self._lock:
            if not os.path.exists(path):
                raise ConfigNotFoundError("Config file not found.")
            os.remove(path)

    # -- settings ----------------------------------------------------------
    def load_settings(self) -> dict:
        path = self._path(SETTINGS_FILENAME)
        with self._lock:
            return self._read_json(path)

    def save_settings(self, data: dict) -> None:
        path = self._path(SETTINGS_FILENAME)
        with self._lock:
            self._atomic_write(path, data)

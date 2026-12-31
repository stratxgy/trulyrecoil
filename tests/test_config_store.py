import json
import os

import pytest

from config_store import (
    ConfigExistsError,
    ConfigNotFoundError,
    ConfigStore,
    DefaultConfigError,
    InvalidFilenameError,
    ReservedFilenameError,
    normalize_filename,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("rust", "rust.json"),
        ("rust.json", "rust.json"),
        ("  my config-1  ", "my config-1.json"),
        ("R6_Test 2", "R6_Test 2.json"),
        ("R6.JSON", "R6.json"),
    ],
)
def test_normalize_filename_valid(raw, expected):
    assert normalize_filename(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        ".json",
        "../evil.json",
        "..\\evil.json",
        "sub/dir.json",
        "sub\\dir.json",
        "bad!name.json",
        "a..json",
        "con*.json",
        None,
        123,
    ],
)
def test_normalize_filename_invalid(raw):
    with pytest.raises(InvalidFilenameError):
        normalize_filename(raw)


def test_create_list_read_write_delete_roundtrip(tmp_path):
    store = ConfigStore(str(tmp_path / "configs"))

    created = store.create_config_file("rust")
    assert created == "rust.json"
    assert store.list_config_files() == ["rust.json"]
    assert store.read_configs("rust.json") == {}

    guns = {"ak": {"pull_down": 50.0, "horizontal": 0.0}}
    store.write_configs("rust.json", guns)
    assert store.read_configs("rust") == guns
    # No temporary files left behind by atomic writes.
    assert os.listdir(store.config_dir) == ["rust.json"]

    store.delete_config_file("rust.json")
    assert store.list_config_files() == []
    assert not os.path.exists(os.path.join(store.config_dir, "rust.json"))


def test_settings_excluded_from_config_list_and_reserved(tmp_path):
    store = ConfigStore(str(tmp_path))
    store.write_configs("r6.json", {})
    store.save_settings({"toggle_button": "M5"})
    written = open(os.path.join(store.config_dir, "settings.json"), "w")
    written.close()

    assert store.list_config_files() == ["r6.json"]
    with pytest.raises(ReservedFilenameError):
        store.create_config_file("settings")
    with pytest.raises(ReservedFilenameError):
        store.read_configs("settings.json")
    with pytest.raises(ReservedFilenameError):
        store.delete_config_file("settings.json")


def test_list_ignores_temp_and_invalid_files(tmp_path):
    store = ConfigStore(str(tmp_path))
    store.create_config_file("r6")
    store.create_config_file("rust")
    store.create_config_file("My Config")
    for junk in (".tmp-abc.json", "bad!name.json", "notes.txt", "subdir.json"):
        if junk == "subdir.json":
            os.makedirs(os.path.join(store.config_dir, junk))
        else:
            open(os.path.join(store.config_dir, junk), "w").close()
    assert store.list_config_files() == ["My Config.json", "r6.json", "rust.json"]


def test_create_duplicate_raises(tmp_path):
    store = ConfigStore(str(tmp_path))
    store.create_config_file("rust.json")
    with pytest.raises(ConfigExistsError):
        store.create_config_file("rust")


def test_default_config_cannot_be_deleted_case_insensitively(tmp_path):
    store = ConfigStore(str(tmp_path))
    store.create_config_file("r6")
    for name in ("r6.json", "R6.json", "r6"):
        with pytest.raises(DefaultConfigError):
            store.delete_config_file(name)
    assert store.list_config_files() == ["r6.json"]


def test_delete_missing_raises(tmp_path):
    store = ConfigStore(str(tmp_path))
    with pytest.raises(ConfigNotFoundError):
        store.delete_config_file("nope.json")


def test_delete_invalid_raises(tmp_path):
    store = ConfigStore(str(tmp_path))
    with pytest.raises(InvalidFilenameError):
        store.delete_config_file("../evil.json")


def test_corrupt_json_reads_as_empty(tmp_path):
    store = ConfigStore(str(tmp_path))
    with open(os.path.join(store.config_dir, "broken.json"), "w") as f:
        f.write("{not valid json")
    assert store.read_configs("broken.json") == {}
    with open(os.path.join(store.config_dir, "list.json"), "w") as f:
        json.dump([1, 2, 3], f)
    assert store.read_configs("list.json") == {}


def test_save_gun_and_delete_gun_are_atomic(tmp_path):
    store = ConfigStore(str(tmp_path))
    store.write_configs("r6.json", {"m4": {"pull_down": 10.0}})

    store.save_gun("r6.json", "ak12", {"pull_down": 20.0})
    store.save_gun("r6.json", "m4", {"pull_down": 30.0})
    data = store.read_configs("r6.json")
    assert data == {
        "m4": {"pull_down": 30.0},
        "ak12": {"pull_down": 20.0},
    }

    assert store.delete_gun("r6.json", "ak12") is True
    assert store.delete_gun("r6.json", "ak12") is False
    assert store.read_configs("r6.json") == {"m4": {"pull_down": 30.0}}


def test_legacy_numeric_gun_values_are_preserved(tmp_path):
    store = ConfigStore(str(tmp_path))
    store.write_configs("r6.json", {"legacy": 42, "modern": {"pull_down": 10.0}})
    store.save_gun("r6.json", "new_gun", {"pull_down": 20.0})
    data = store.read_configs("r6.json")
    assert data["legacy"] == 42  # old single-number format is not discarded
    assert data["modern"] == {"pull_down": 10.0}
    assert data["new_gun"] == {"pull_down": 20.0}
    assert store.delete_gun("r6.json", "legacy") is True
    assert "legacy" not in store.read_configs("r6.json")


def test_settings_roundtrip(tmp_path):
    store = ConfigStore(str(tmp_path))
    assert store.load_settings() == {}

    settings = {"toggle_button": "", "current_config_file": "rust.json"}
    store.save_settings(settings)
    assert store.load_settings() == settings

    # Non-dict or corrupt settings files degrade to {} instead of crashing.
    with open(os.path.join(store.config_dir, "settings.json"), "w") as f:
        json.dump([1, 2, 3], f)
    assert store.load_settings() == {}

    with open(os.path.join(store.config_dir, "settings.json"), "w") as f:
        f.write("{broken")
    assert store.load_settings() == {}


def test_config_store_creates_missing_directory(tmp_path):
    target = tmp_path / "nested" / "configs"
    store = ConfigStore(str(target))
    assert target.is_dir()
    assert store.list_config_files() == []

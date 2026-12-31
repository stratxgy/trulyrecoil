import pytest

from config_store import ConfigStore
from state import (
    DEFAULT_CONFIG_FILE,
    AppState,
    Settings,
)


def test_settings_defaults():
    s = Settings()
    assert s.toggle_button == "M5"
    assert s.rapid_fire_enabled is False
    assert s.rapid_fire_delay_ms == 100
    assert s.rapid_fire_random_enabled is False
    assert s.rapid_fire_random_min == 50
    assert s.rapid_fire_random_max == 150
    assert s.rapid_fire_toggle_button == "LMB"
    assert s.require_rmb is False
    assert s.current_config_file == DEFAULT_CONFIG_FILE


def test_from_partial_preserves_empty_toggle_button():
    # Regression: "" (no key) used to be discarded as if it were missing.
    s = Settings.from_partial({"toggle_button": ""})
    assert s.toggle_button == ""


def test_from_partial_preserves_empty_rapid_fire_button():
    s = Settings.from_partial({"rapid_fire_toggle_button": ""})
    assert s.rapid_fire_toggle_button == ""


@pytest.mark.parametrize(
    "raw, field, expected",
    [
        ({"toggle_button": "LMB"}, "toggle_button", "M5"),  # invalid for master
        ({"toggle_button": "M4"}, "toggle_button", "M4"),
        ({"rapid_fire_delay_ms": 0}, "rapid_fire_delay_ms", 100),
        ({"rapid_fire_delay_ms": 99999}, "rapid_fire_delay_ms", 100),
        ({"rapid_fire_delay_ms": 5000}, "rapid_fire_delay_ms", 5000),
        ({"rapid_fire_delay_ms": "250"}, "rapid_fire_delay_ms", 250),
        ({"rapid_fire_delay_ms": "abc"}, "rapid_fire_delay_ms", 100),
        ({"rapid_fire_random_min": 0}, "rapid_fire_random_min", 50),
        ({"rapid_fire_random_max": 5001}, "rapid_fire_random_max", 150),
        ({"require_rmb": "true"}, "require_rmb", True),
        ({"require_rmb": "false"}, "require_rmb", False),
        ({"rapid_fire_toggle_button": "RMB"}, "rapid_fire_toggle_button", "LMB"),
        ({"current_config_file": "rust.json"}, "current_config_file", "rust.json"),
        ({"current_config_file": "../evil.json"}, "current_config_file", "r6.json"),
        ({"current_config_file": "settings.json"}, "current_config_file", "r6.json"),
        ({"unknown_key": 123}, "rapid_fire_delay_ms", 100),
    ],
)
def test_from_partial_validates_per_field(raw, field, expected):
    assert getattr(Settings.from_partial(raw), field) == expected


def test_from_partial_non_dict_returns_defaults():
    assert Settings.from_partial(None) == Settings()
    assert Settings.from_partial([1, 2, 3]) == Settings()
    assert Settings.from_partial("nonsense") == Settings()


def test_appstate_from_store_restores_settings(tmp_path):
    store = ConfigStore(str(tmp_path))
    store.write_configs("r6.json", {})
    store.write_configs("rust.json", {})
    store.save_settings(
        {
            "toggle_button": "",
            "rapid_fire_enabled": True,
            "rapid_fire_delay_ms": 42,
            "rapid_fire_random_enabled": True,
            "rapid_fire_random_min": 10,
            "rapid_fire_random_max": 20,
            "rapid_fire_toggle_button": "M4",
            "require_rmb": True,
            "current_config_file": "rust.json",
        }
    )
    state = AppState.from_store(store)
    assert state.get_toggle_button() == ""
    assert state.get_rapid_fire_enabled() is True
    assert state.get_rapid_fire_delay_ms() == 42
    assert state.get_rapid_fire_random_enabled() is True
    assert state.get_rapid_fire_random_min() == 10
    assert state.get_rapid_fire_random_max() == 20
    assert state.get_rapid_fire_toggle_button() == "M4"
    assert state.get_require_rmb() is True
    assert state.get_current_config_file() == "rust.json"


def test_appstate_from_store_falls_back_when_config_missing(tmp_path):
    store = ConfigStore(str(tmp_path))
    store.write_configs("r6.json", {})
    store.save_settings({"current_config_file": "missing.json"})
    assert AppState.from_store(store).get_current_config_file() == "r6.json"

    # settings.json is not a game config, so it must not be accepted either.
    store.save_settings({"current_config_file": "settings.json"})
    assert AppState.from_store(store).get_current_config_file() == "r6.json"


def test_legacy_v1_2_2_settings_load_without_new_fields(tmp_path):
    """Settings written by v1.2.2 lack sensitivity/current_config_file."""
    store = ConfigStore(str(tmp_path))
    store.write_configs("r6.json", {})
    store.save_settings(
        {
            "toggle_button": "M4",
            "rapid_fire_enabled": False,
            "rapid_fire_delay_ms": 100,
            "rapid_fire_random_enabled": False,
            "rapid_fire_random_min": 50,
            "rapid_fire_random_max": 150,
            "rapid_fire_toggle_button": "LMB",
            "require_rmb": False,
        }
    )
    state = AppState.from_store(store)
    assert state.get_toggle_button() == "M4"
    assert state.get_current_config_file() == "r6.json"
    profile = state.get_sensitivity_profile()
    assert profile.enabled is False
    assert state.get_recoil_scale() == (1.0, 1.0)


def test_setters_clamp_and_return_values():
    state = AppState()
    assert state.set_active_value(999) == 300.0
    assert state.set_active_value(-5) == 0.0
    assert state.set_horizontal_value(999) == 300.0
    assert state.set_horizontal_value(-999) == -300.0
    assert state.set_horizontal_delay(-1) == 0
    assert state.set_horizontal_delay(99999) == 5000
    assert state.set_horizontal_duration(99999) == 10000
    assert state.set_rapid_fire_delay_ms(0) == 1
    assert state.set_rapid_fire_delay_ms(99999) == 5000
    assert state.set_rapid_fire_random_min(0) == 1
    assert state.set_rapid_fire_random_max(99999) == 5000
    assert state.set_toggle_button("") == ""
    assert state.set_toggle_button("BOGUS") is None
    assert state.get_toggle_button() == ""
    assert state.set_rapid_fire_toggle_button("") == ""
    assert state.set_rapid_fire_toggle_button("BOGUS") is None
    assert state.get_rapid_fire_toggle_button() == ""
    assert state.set_current_config_file("bad/../name.json") is None


def test_non_finite_recoil_values_are_rejected():
    state = AppState()
    state.set_active_value(50)
    state.set_horizontal_value(-10)
    assert state.set_active_value(float("nan")) is None
    assert state.set_active_value(float("inf")) is None
    assert state.set_horizontal_value(float("nan")) is None
    assert state.set_horizontal_value(float("-inf")) is None
    assert state.set_active_value("not a number") is None
    assert state.get_active_value() == 50
    assert state.get_horizontal_value() == -10


def test_get_settings_roundtrips_through_settings_model():
    state = AppState()
    state.set_toggle_button("")
    state.set_rapid_fire_enabled(True)
    state.set_rapid_fire_delay_ms(222)
    state.set_rapid_fire_toggle_button("")
    state.set_require_rmb(True)
    state.set_current_config_file("rust.json")

    snapshot = state.get_settings()
    validated = Settings.model_validate(snapshot)
    assert validated.toggle_button == ""
    assert validated.rapid_fire_enabled is True
    assert validated.rapid_fire_delay_ms == 222
    assert validated.rapid_fire_toggle_button == ""
    assert validated.require_rmb is True
    assert validated.current_config_file == "rust.json"
    # Transient runtime values are not persisted.
    assert "is_enabled" not in snapshot
    assert "pull_down" not in snapshot

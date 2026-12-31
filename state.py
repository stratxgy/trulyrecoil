"""Application state, settings validation and shared constants."""
from __future__ import annotations

import math
import re
import threading
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from humanization import HumanizationRuntime, HumanizationSettings
from sensitivity import (
    SensitivityProfile,
    compute_scales,
)

# ---------------------------------------------------------------------------
# Shared constants (single source of truth for validation and UI limits)
# ---------------------------------------------------------------------------

DEFAULT_CONFIG_FILE = "r6.json"
SETTINGS_FILENAME = "settings.json"
CONFIG_FILENAME_PATTERN = r"^[A-Za-z0-9_\- ]+\.json$"
CONFIG_FILENAME_RE = re.compile(CONFIG_FILENAME_PATTERN)
GUN_NAME_PATTERN = r"^[a-zA-Z0-9_\- ]+$"
GUN_NAME_RE = re.compile(GUN_NAME_PATTERN)

VALID_TOGGLE_BUTTONS = ("", "MMB", "M4", "M5")
VALID_RAPID_FIRE_BUTTONS = ("", "LMB", "MMB", "M4", "M5")

PULL_DOWN_MIN, PULL_DOWN_MAX = 0.0, 300.0
HORIZONTAL_MIN, HORIZONTAL_MAX = -300.0, 300.0
HORIZONTAL_DELAY_MIN, HORIZONTAL_DELAY_MAX = 0, 5000
HORIZONTAL_DURATION_MIN, HORIZONTAL_DURATION_MAX = 0, 10000
RAPID_FIRE_MS_MIN, RAPID_FIRE_MS_MAX = 1, 5000

GLOBAL_SETTINGS_FIELDS = [
    "toggle_button",
    "rapid_fire_enabled",
    "rapid_fire_delay_ms",
    "rapid_fire_random_enabled",
    "rapid_fire_random_min",
    "rapid_fire_random_max",
    "rapid_fire_toggle_button",
    "require_rmb",
    "current_config_file",
    "sensitivity",
    "humanization",
]


def clamp(value, low, high):
    return max(low, min(high, value))


class Settings(BaseModel):
    """Validated global settings persisted to configs/settings.json."""

    model_config = ConfigDict(extra="ignore")

    toggle_button: Literal["", "MMB", "M4", "M5"] = "M5"
    rapid_fire_enabled: bool = False
    rapid_fire_delay_ms: int = Field(
        default=100, ge=RAPID_FIRE_MS_MIN, le=RAPID_FIRE_MS_MAX
    )
    rapid_fire_random_enabled: bool = False
    rapid_fire_random_min: int = Field(
        default=50, ge=RAPID_FIRE_MS_MIN, le=RAPID_FIRE_MS_MAX
    )
    rapid_fire_random_max: int = Field(
        default=150, ge=RAPID_FIRE_MS_MIN, le=RAPID_FIRE_MS_MAX
    )
    rapid_fire_toggle_button: Literal["", "LMB", "MMB", "M4", "M5"] = "LMB"
    require_rmb: bool = False
    current_config_file: str = Field(
        default=DEFAULT_CONFIG_FILE, pattern=CONFIG_FILENAME_PATTERN
    )
    # Per game-config-file sensitivity conversion profile (disabled by default).
    sensitivity: dict[str, SensitivityProfile] = Field(default_factory=dict)
    # Optional humanization (global, disabled by default).
    humanization: HumanizationSettings = Field(default_factory=HumanizationSettings)

    @field_validator("sensitivity", mode="before")
    @classmethod
    def _validate_sensitivity(cls, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise ValueError("sensitivity must be an object keyed by config file.")
        cleaned = {}
        for filename, profile in value.items():
            if not isinstance(filename, str) or not CONFIG_FILENAME_RE.match(filename):
                raise ValueError(f"Invalid sensitivity profile key: {filename!r}")
            if isinstance(profile, SensitivityProfile):
                cleaned[filename] = profile
            else:
                cleaned[filename] = SensitivityProfile.model_validate(profile)
        return cleaned

    @field_validator("current_config_file")
    @classmethod
    def _current_config_not_settings(cls, value: str) -> str:
        if value.casefold() == SETTINGS_FILENAME.casefold():
            raise ValueError("settings.json is reserved for global settings")
        return value

    @classmethod
    def from_partial(cls, raw) -> "Settings":
        """Build settings from a possibly partial/invalid dict.

        Missing keys use defaults, invalid individual values fall back to their
        default instead of rejecting the whole file. Empty strings are valid
        values (``toggle_button: ""`` means "no key") and are preserved.
        """
        base = cls()
        if not isinstance(raw, dict):
            return base
        data = base.model_dump()
        for name in cls.model_fields:
            if name not in raw:
                continue
            if name == "humanization":
                # Validate nested Humanization fields independently so one
                # corrupt value does not discard other saved preferences.
                data[name] = HumanizationSettings.from_partial(raw[name])
                continue
            try:
                validated = cls.model_validate({name: raw[name]})
                data[name] = getattr(validated, name)
            except ValidationError:
                pass
        return cls(**data)


class AppState:
    """Thread-safe runtime state shared by the API and the control engine."""

    def __init__(self, settings: Settings | None = None):
        s = settings or Settings()
        self.lock = threading.RLock()
        self.active_pull_down_value = 1.0
        self.active_horizontal_value = 0.0
        self.horizontal_delay_ms = 500
        self.horizontal_duration_ms = 2000
        self.is_enabled = False
        self.toggle_button = s.toggle_button
        self.current_config_file = s.current_config_file
        self.rapid_fire_enabled = s.rapid_fire_enabled
        self.rapid_fire_delay_ms = s.rapid_fire_delay_ms
        self.rapid_fire_random_enabled = s.rapid_fire_random_enabled
        self.rapid_fire_random_min = s.rapid_fire_random_min
        self.rapid_fire_random_max = s.rapid_fire_random_max
        self.rapid_fire_toggle_button = s.rapid_fire_toggle_button
        self.require_rmb = s.require_rmb
        self.sensitivity = {
            name: profile.model_copy(deep=True)
            for name, profile in s.sensitivity.items()
        }
        self.humanization = s.humanization.model_copy(deep=True)
        self.current_gun = ""

    @classmethod
    def from_store(cls, store) -> "AppState":
        """Load state from persisted settings, validating the active config file."""
        settings = Settings.from_partial(store.load_settings())
        if settings.current_config_file not in store.list_config_files():
            settings = settings.model_copy(
                update={"current_config_file": DEFAULT_CONFIG_FILE}
            )
        return cls(settings)

    # -- recoil ------------------------------------------------------------
    def set_active_value(self, value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(number):
            return None
        with self.lock:
            self.active_pull_down_value = float(
                clamp(number, PULL_DOWN_MIN, PULL_DOWN_MAX)
            )
            return self.active_pull_down_value

    def get_active_value(self):
        with self.lock:
            return self.active_pull_down_value

    def set_horizontal_value(self, value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(number):
            return None
        with self.lock:
            self.active_horizontal_value = float(
                clamp(number, HORIZONTAL_MIN, HORIZONTAL_MAX)
            )
            return self.active_horizontal_value

    def get_horizontal_value(self):
        with self.lock:
            return self.active_horizontal_value

    def set_horizontal_delay(self, ms):
        with self.lock:
            self.horizontal_delay_ms = int(
                clamp(int(ms), HORIZONTAL_DELAY_MIN, HORIZONTAL_DELAY_MAX)
            )
            return self.horizontal_delay_ms

    def get_horizontal_delay(self):
        with self.lock:
            return self.horizontal_delay_ms

    def set_horizontal_duration(self, ms):
        with self.lock:
            self.horizontal_duration_ms = int(
                clamp(int(ms), HORIZONTAL_DURATION_MIN, HORIZONTAL_DURATION_MAX)
            )
            return self.horizontal_duration_ms

    def get_horizontal_duration(self):
        with self.lock:
            return self.horizontal_duration_ms

    # -- master switch -----------------------------------------------------
    def get_enabled(self):
        with self.lock:
            return self.is_enabled

    def toggle_enabled(self):
        with self.lock:
            self.is_enabled = not self.is_enabled
            return self.is_enabled

    def set_toggle_button(self, button):
        with self.lock:
            if button not in VALID_TOGGLE_BUTTONS:
                return None
            self.toggle_button = button
            return self.toggle_button

    def get_toggle_button(self):
        with self.lock:
            return self.toggle_button

    # -- config file -------------------------------------------------------
    def set_current_config_file(self, filename):
        with self.lock:
            if not isinstance(filename, str) or not CONFIG_FILENAME_RE.match(filename):
                return None
            self.current_config_file = filename
            self.current_gun = ""
            return self.current_config_file

    def get_current_config_file(self):
        with self.lock:
            return self.current_config_file

    # -- active gun / sensitivity conversion ------------------------------
    def set_current_gun(self, gun_name):
        with self.lock:
            name = str(gun_name or "").strip()
            if len(name) > 50 or (name and not GUN_NAME_RE.match(name)):
                return None
            self.current_gun = name
            return self.current_gun

    def get_current_gun(self):
        with self.lock:
            return self.current_gun

    def get_sensitivity_profile(self, config_file: str | None = None) -> SensitivityProfile:
        with self.lock:
            filename = config_file or self.current_config_file
            profile = self.sensitivity.get(filename)
            if profile is None:
                return SensitivityProfile()
            return profile.model_copy(deep=True)

    def set_sensitivity_profile(
        self, profile, config_file: str | None = None
    ) -> SensitivityProfile:
        with self.lock:
            filename = config_file or self.current_config_file
            validated = (
                profile
                if isinstance(profile, SensitivityProfile)
                else SensitivityProfile.model_validate(profile)
            )
            stored = validated.model_copy(deep=True)
            self.sensitivity[filename] = stored
            return stored.model_copy(deep=True)

    def remove_sensitivity_profile(self, filename: str) -> None:
        with self.lock:
            for key in list(self.sensitivity):
                if key.casefold() == str(filename).casefold():
                    del self.sensitivity[key]

    def get_sensitivity_info(self, gun_name=None) -> dict:
        with self.lock:
            filename = self.current_config_file
            profile = self.sensitivity.get(filename)
            if profile is None:
                profile = SensitivityProfile()
            gun = self.current_gun if gun_name is None else gun_name
            result = compute_scales(profile, gun)
            return {
                "enabled": profile.enabled,
                "scale_x": result.scale_x,
                "scale_y": result.scale_y,
                "baseline_zoom": result.baseline_zoom,
                "user_zoom": result.user_zoom,
                "gun": gun,
                "gun_selected": bool(gun),
                "config_file": filename,
            }

    def get_recoil_scale(self) -> tuple[float, float]:
        """Return (scale_x, scale_y) applied to baseline recoil values."""
        with self.lock:
            profile = self.sensitivity.get(self.current_config_file)
            if profile is None or not profile.enabled:
                return 1.0, 1.0
            result = compute_scales(profile, self.current_gun)
            return result.scale_x, result.scale_y

    # -- humanization ------------------------------------------------------
    def get_humanization_settings(self) -> HumanizationSettings:
        with self.lock:
            return self.humanization.model_copy(deep=True)

    def set_humanization_settings(self, value) -> HumanizationSettings:
        with self.lock:
            validated = (
                value
                if isinstance(value, HumanizationSettings)
                else HumanizationSettings.model_validate(value)
            )
            self.humanization = validated.model_copy(deep=True)
            return self.humanization.model_copy(deep=True)

    def reset_humanization_settings(self) -> HumanizationSettings:
        with self.lock:
            self.humanization = HumanizationSettings()
            return self.humanization.model_copy(deep=True)

    def get_humanization_runtime(self) -> HumanizationRuntime | None:
        """Return a lightweight active snapshot, or None when disabled.

        Keeping the disabled path allocation-free matters because the recoil
        loop calls this every tick even when Humanization is off.
        """
        with self.lock:
            h = self.humanization
            if not h.enabled:
                return None
            return HumanizationRuntime(
                seed=h.seed,
                vertical_jitter_pct=h.vertical_jitter_pct,
                horizontal_jitter_pct=h.horizontal_jitter_pct,
                timing_jitter_pct=h.timing_jitter_pct,
                variation_interval_ms=h.variation_interval_ms,
            )

    # -- rapid fire --------------------------------------------------------
    def set_rapid_fire_enabled(self, enabled):
        with self.lock:
            self.rapid_fire_enabled = bool(enabled)
            return self.rapid_fire_enabled

    def get_rapid_fire_enabled(self):
        with self.lock:
            return self.rapid_fire_enabled

    def set_rapid_fire_delay_ms(self, ms):
        with self.lock:
            self.rapid_fire_delay_ms = int(
                clamp(int(ms), RAPID_FIRE_MS_MIN, RAPID_FIRE_MS_MAX)
            )
            return self.rapid_fire_delay_ms

    def get_rapid_fire_delay_ms(self):
        with self.lock:
            return self.rapid_fire_delay_ms

    def set_rapid_fire_random_enabled(self, enabled):
        with self.lock:
            self.rapid_fire_random_enabled = bool(enabled)
            return self.rapid_fire_random_enabled

    def get_rapid_fire_random_enabled(self):
        with self.lock:
            return self.rapid_fire_random_enabled

    def set_rapid_fire_random_min(self, ms):
        with self.lock:
            self.rapid_fire_random_min = int(
                clamp(int(ms), RAPID_FIRE_MS_MIN, RAPID_FIRE_MS_MAX)
            )
            return self.rapid_fire_random_min

    def get_rapid_fire_random_min(self):
        with self.lock:
            return self.rapid_fire_random_min

    def set_rapid_fire_random_max(self, ms):
        with self.lock:
            self.rapid_fire_random_max = int(
                clamp(int(ms), RAPID_FIRE_MS_MIN, RAPID_FIRE_MS_MAX)
            )
            return self.rapid_fire_random_max

    def get_rapid_fire_random_max(self):
        with self.lock:
            return self.rapid_fire_random_max

    def set_rapid_fire_toggle_button(self, button):
        with self.lock:
            if button not in VALID_RAPID_FIRE_BUTTONS:
                return None
            self.rapid_fire_toggle_button = button
            return self.rapid_fire_toggle_button

    def get_rapid_fire_toggle_button(self):
        with self.lock:
            return self.rapid_fire_toggle_button

    def set_require_rmb(self, value):
        with self.lock:
            self.require_rmb = bool(value)
            return self.require_rmb

    def get_require_rmb(self):
        with self.lock:
            return self.require_rmb

    # -- snapshots ---------------------------------------------------------
    def get_settings(self) -> dict:
        with self.lock:
            snapshot = {}
            for field in GLOBAL_SETTINGS_FIELDS:
                value = getattr(self, field)
                if field == "sensitivity":
                    value = {
                        name: profile.model_dump()
                        for name, profile in self.sensitivity.items()
                    }
                elif field == "humanization":
                    value = self.humanization.model_dump()
                snapshot[field] = value
            return snapshot

    def get_status(self) -> dict:
        with self.lock:
            return {
                "is_enabled": self.is_enabled,
                "toggle_button": self.toggle_button,
                "pull_down": self.active_pull_down_value,
                "horizontal": self.active_horizontal_value,
                "horizontal_delay_ms": self.horizontal_delay_ms,
                "horizontal_duration_ms": self.horizontal_duration_ms,
                "current_config_file": self.current_config_file,
                "current_gun": self.current_gun,
                "rapid_fire_enabled": self.rapid_fire_enabled,
                "rapid_fire_delay_ms": self.rapid_fire_delay_ms,
                "rapid_fire_random_enabled": self.rapid_fire_random_enabled,
                "rapid_fire_random_min": self.rapid_fire_random_min,
                "rapid_fire_random_max": self.rapid_fire_random_max,
                "rapid_fire_toggle_button": self.rapid_fire_toggle_button,
                "require_rmb": self.require_rmb,
            }

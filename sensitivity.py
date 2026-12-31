"""Rainbow Six Siege sensitivity conversion for the baseline recoil values.

All game-specific formulas are implemented as pure functions so they can be
unit-tested without FastAPI or MAKCU hardware.

R6 (Y5S3+ / current) model:
    hip_deg_per_count = 0.286479 * MouseSensitivityMultiplierUnit * hip_sens
    ads_deg_per_count = hip_deg_per_count
                        * (ads_slider * XFactorAiming)
                        * tan(FOVMultiplier * vFOV / 2) / tan(vFOV / 2)

The 0.286479 constant and the MouseSensitivityMultiplierUnit cancel out when
converting between the baseline and the user, so the scale only depends on:
    baseline hip sens * baseline ADS factor * baseline XFactor
    ----------------------------------------------------------------
    user hip sens     * user ADS factor     * user XFactor

DPI does not appear in deg/count: it is only used by the "match baseline feel
for my DPI" helper (hip_sens * baseline_dpi / user_dpi keeps cm/360 equal).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# R6 zoom levels (Ubisoft Y5S3 ADS sensitivity guide lookup table)
# FOV multipliers for 1.0x-5.0x/12.0x come from Ubisoft's published table.
# 3.5x is the current consolidated magnified tier and uses 0.30 (community-
# verified); 8.0x is not included because its FOV multiplier is unverified.
# ---------------------------------------------------------------------------

ZOOM_IDS = (
    "1.0x",
    "1.5x",
    "2.0x",
    "2.5x",
    "3.0x",
    "3.5x",
    "4.0x",
    "5.0x",
    "12.0x",
)

ZOOM_LABELS = {
    "1.0x": "Holo / Red Dot / Reflex / Iron (1.0x)",
    "1.5x": "1.5x Scope",
    "2.0x": "2.0x Scope",
    "2.5x": "ACOG / Magnified (2.5x)",
    "3.0x": "3.0x Scope",
    "3.5x": "3.5x Telescopic",
    "4.0x": "4.0x Scope",
    "5.0x": "5.0x Scope",
    "12.0x": "12.0x Sniper",
}

# Optic FOV multipliers from Ubisoft's Y5S3 "Zoom Level Multiplier Lookup Table".
FOV_MULTIPLIERS = {
    "1.0x": 0.90,
    "1.5x": 0.59,
    "2.0x": 0.49,
    "2.5x": 0.42,
    "3.0x": 0.35,
    "3.5x": 0.30,
    "4.0x": 0.30,
    "5.0x": 0.22,
    "12.0x": 0.092,
}

# Legacy (pre-Y5S3) ADS multipliers; kept for reference/regression tests only.
LEGACY_ADS_MULTIPLIERS = {
    "1.0x": 0.60,
    "1.5x": 0.59,
    "2.0x": 0.49,
    "2.5x": 0.42,
    "3.0x": 0.35,
    "3.5x": 0.30,
    "4.0x": 0.30,
    "5.0x": 0.22,
    "12.0x": 0.14,
}

HOLO_ZOOM = "1.0x"
ACOG_ZOOM = "2.5x"

# ---------------------------------------------------------------------------
# Baseline (author's settings, documented in README / repo)
#   - 4-4 hipfire, 800 DPI
#   - Advanced ADS: 1.0x = 60, 2.5x = 67
#   - Windows pointer speed 6/11 + enhance pointer precision off
#   - Vertical FOV 90 and aspect ratio 4:3 are editable assumptions.
#   - Other zoom levels have NO calibrated baseline ADS values.
# ---------------------------------------------------------------------------

ASSUMED_BASELINE_FOV = 90.0
ASSUMED_BASELINE_ASPECT = 4.0 / 3.0

# Guns in configs/r6.json that are carried by Attackers (all attacker weapons
# have the Magnified ~2.5x scope available in current R6). Defender automatic
# weapons lost magnified scopes in Operation High Stakes (Y10S3), so they
# default to Holo (1.0x). This list is an editable assumption: use the
# per-gun "Baseline scope" override in the UI if a weapon differs.
DEFAULT_ACOG_GUNS = frozenset(
    {
        "f2",
        "r4c",
        "ak12",
        "t95lsw",
        "v308",
        "c8-sfw",
        "type89",
        "l85a2",
        "aug-a2",
        "pdw9",
        "ak74m",
        "556xi",
        "g36c",
        "mk17-cqb",
        "para308",
        "552commando",
        "sc3000k",
        "m4",
    }
)

USER_OPTIC_LITERAL = Literal[
    "auto",
    "1.0x",
    "1.5x",
    "2.0x",
    "2.5x",
    "3.0x",
    "3.5x",
    "4.0x",
    "5.0x",
    "12.0x",
]


def _default_user_ads() -> dict[str, float]:
    # Defaults mirror the baseline (1.0x = 60, 2.5x = 67) so enabling
    # conversion without editing anything gives a scale of exactly 1.0.
    # Other zooms use R6's default/neutral slider value 50 (not calibrated
    # baseline values; they are only the user's own input defaults).
    ads = {zoom: 50.0 for zoom in ZOOM_IDS}
    ads[HOLO_ZOOM] = 60.0
    ads[ACOG_ZOOM] = 67.0
    return ads


def _clean_ads(value, *, fill_missing: bool) -> dict[str, float]:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ValueError("ADS values must be an object mapping zoom levels to numbers.")
    cleaned: dict[str, float] = {}
    for key, raw in value.items():
        if key not in ZOOM_IDS:
            raise ValueError(f"Unsupported scope zoom level: {key!r}")
        if isinstance(raw, bool):
            raise ValueError(f"ADS value for {key} must be a number.")
        try:
            number = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"ADS value for {key} must be a number.")
        if not math.isfinite(number) or not (1.0 <= number <= 200.0):
            raise ValueError(f"ADS value for {key} must be between 1 and 200.")
        cleaned[key] = number
    if fill_missing:
        for zoom in ZOOM_IDS:
            cleaned.setdefault(zoom, 50.0)
    return cleaned


class SensitivityBaseline(BaseModel):
    """Calibrated baseline settings (editable in the UI)."""

    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)

    dpi: int = Field(default=800, ge=100, le=32000)
    hip_h: float = Field(default=4.0, ge=1, le=100)
    hip_v: float = Field(default=4.0, ge=1, le=100)
    ads: dict[str, float] = Field(
        default_factory=lambda: {HOLO_ZOOM: 60.0, ACOG_ZOOM: 67.0}
    )
    fov: float = Field(default=ASSUMED_BASELINE_FOV, ge=60, le=90)
    aspect: float = Field(default=ASSUMED_BASELINE_ASPECT, ge=0.5, le=4.0)
    multiplier_unit: float = Field(default=0.02, ge=0.0001, le=1.0)
    x_factor_aiming: float = Field(default=0.02, ge=0.0001, le=1.0)

    @field_validator("ads", mode="before")
    @classmethod
    def _validate_ads(cls, value):
        return _clean_ads(value, fill_missing=False)

    @model_validator(mode="after")
    def _require_calibrated_zooms(self):
        # The author's baseline optics are Holo (1.0x) and ACOG (2.5x).
        # Unsupported zoom levels intentionally have no baseline ADS values.
        for zoom in (HOLO_ZOOM, ACOG_ZOOM):
            if zoom not in self.ads:
                raise ValueError(
                    f"Baseline ADS value for {zoom} is required (calibrated baseline)."
                )
        return self


class SensitivityUser(BaseModel):
    """The end user's in-game R6 mouse settings. Defaults mirror the baseline."""

    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)

    dpi: int = Field(default=800, ge=100, le=32000)
    hip_h: float = Field(default=4.0, ge=1, le=100)
    hip_v: float = Field(default=4.0, ge=1, le=100)
    ads_mode: Literal["standard", "advanced"] = "advanced"
    ads_standard: float = Field(default=50.0, ge=1, le=200)
    ads: dict[str, float] = Field(default_factory=_default_user_ads)
    fov: float = Field(default=ASSUMED_BASELINE_FOV, ge=60, le=90)
    aspect: float = Field(default=16.0 / 9.0, ge=0.5, le=4.0)
    multiplier_unit: float = Field(default=0.02, ge=0.0001, le=1.0)
    x_factor_aiming: float = Field(default=0.02, ge=0.0001, le=1.0)
    zoom: USER_OPTIC_LITERAL = "auto"

    @field_validator("ads", mode="before")
    @classmethod
    def _validate_ads(cls, value):
        return _clean_ads(value, fill_missing=True)


class SensitivityProfile(BaseModel):
    """Per game-config sensitivity conversion settings."""

    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)

    enabled: bool = False
    baseline: SensitivityBaseline = Field(default_factory=SensitivityBaseline)
    user: SensitivityUser = Field(default_factory=SensitivityUser)
    # Optional per-gun baseline scope overrides (gun name -> calibrated zoom).
    gun_zooms: dict[str, str] = Field(default_factory=dict)
    # Optional residual multiplier for empirical fine-tuning.
    trim: float = Field(default=1.0, ge=0.5, le=2.0)

    @field_validator("gun_zooms", mode="before")
    @classmethod
    def _validate_gun_zooms(cls, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise ValueError("gun_zooms must be an object mapping gun names to zoom levels.")
        cleaned: dict[str, str] = {}
        for gun, zoom in value.items():
            name = str(gun).strip()
            if not name:
                continue
            if zoom not in ZOOM_IDS:
                raise ValueError(f"Unsupported zoom level for {name!r}: {zoom!r}")
            cleaned[name] = zoom
        return cleaned

    @model_validator(mode="after")
    def _overrides_must_be_calibrated(self):
        for gun, zoom in self.gun_zooms.items():
            if zoom not in self.baseline.ads:
                raise ValueError(
                    f"Baseline scope for {gun!r} uses {zoom}, which has no calibrated "
                    "baseline ADS value."
                )
        return self


# ---------------------------------------------------------------------------
# Pure math
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ScaleResult:
    scale_x: float
    scale_y: float
    baseline_zoom: str
    user_zoom: str


def effective_vertical_fov(vfov: float, aspect: float) -> float:
    """Ubisoft clamps horizontal FOV to 150 degrees by recomputing vFOV."""
    vfov = float(vfov)
    aspect = float(aspect)
    hfov = math.degrees(
        2.0 * math.atan(math.tan(math.radians(vfov / 2.0)) * aspect)
    )
    if hfov > 150.0:
        vfov = math.degrees(
            2.0
            * math.atan(math.tan(math.radians(150.0 / 2.0)) / aspect)
        )
    return vfov


def fov_adjustment(zoom: str, vfov: float, aspect: float) -> float:
    """tan(FOVMultiplier * vFOV / 2) / tan(vFOV / 2), with the 150° hFOV clamp."""
    if zoom not in FOV_MULTIPLIERS:
        raise ValueError(f"Unsupported zoom level: {zoom!r}")
    v = effective_vertical_fov(vfov, aspect)
    multiplier = FOV_MULTIPLIERS[zoom]
    return math.tan(math.radians(multiplier * v / 2.0)) / math.tan(
        math.radians(v / 2.0)
    )


def legacy_new_ads_from_old(old_ads: float, zoom: str, vfov: float, aspect: float) -> float:
    """Ubisoft Y5S3 conversion formula (reference/regression helper only)."""
    return (LEGACY_ADS_MULTIPLIERS[zoom] / fov_adjustment(zoom, vfov, aspect)) * old_ads


def normalize_gun_name(name) -> str:
    return str(name or "").strip().casefold()


def baseline_zoom_for_gun(gun_name, profile: SensitivityProfile) -> str:
    """Return the calibrated baseline zoom for a gun (1.0x by default)."""
    key = normalize_gun_name(gun_name)
    if key:
        for gun, zoom in profile.gun_zooms.items():
            if normalize_gun_name(gun) == key:
                return zoom
        if key in DEFAULT_ACOG_GUNS:
            return ACOG_ZOOM
    return HOLO_ZOOM


def effective_user_ads_slider(user: SensitivityUser, zoom: str) -> float:
    if user.ads_mode == "standard":
        return user.ads_standard
    return user.ads.get(zoom, 50.0)


def compute_scales(profile: SensitivityProfile, gun_name=None) -> ScaleResult:
    """Scale factors to convert baseline counts to the user's settings.

    scale_x / scale_y are multiplied with the raw baseline pull_down/horizontal
    counts: user_counts = baseline_counts * scale.
    """
    baseline = profile.baseline
    user = profile.user

    baseline_zoom = baseline_zoom_for_gun(gun_name, profile)
    user_zoom = baseline_zoom if user.zoom == "auto" else user.zoom

    if not profile.enabled:
        return ScaleResult(1.0, 1.0, baseline_zoom, user_zoom)

    baseline_slider = baseline.ads.get(baseline_zoom)
    if baseline_slider is None:
        # Should be impossible for valid profiles (gun_zooms are validated).
        return ScaleResult(1.0, 1.0, baseline_zoom, user_zoom)

    user_slider = effective_user_ads_slider(user, user_zoom)

    baseline_ads = (
        baseline_slider
        * baseline.x_factor_aiming
        * fov_adjustment(baseline_zoom, baseline.fov, baseline.aspect)
    )
    user_ads = (
        user_slider
        * user.x_factor_aiming
        * fov_adjustment(user_zoom, user.fov, user.aspect)
    )

    baseline_x = baseline.hip_h * baseline.multiplier_unit * baseline_ads
    baseline_y = baseline.hip_v * baseline.multiplier_unit * baseline_ads
    user_x = user.hip_h * user.multiplier_unit * user_ads
    user_y = user.hip_v * user.multiplier_unit * user_ads

    if user_x <= 0 or user_y <= 0:
        return ScaleResult(1.0, 1.0, baseline_zoom, user_zoom)

    return ScaleResult(
        scale_x=(baseline_x / user_x) * profile.trim,
        scale_y=(baseline_y / user_y) * profile.trim,
        baseline_zoom=baseline_zoom,
        user_zoom=user_zoom,
    )


def hip_sens_for_dpi(baseline_hip: float, baseline_dpi: int, user_dpi: int) -> float:
    """Hip sensitivity at user_dpi that keeps the baseline cm/360 turn speed."""
    if baseline_dpi <= 0 or user_dpi <= 0:
        raise ValueError("DPI must be positive.")
    return baseline_hip * baseline_dpi / user_dpi


def sensitivity_meta() -> dict:
    """Metadata for the frontend (zoom list, defaults, documented assumptions)."""
    return {
        "zoom_levels": [
            {
                "id": zoom,
                "label": ZOOM_LABELS[zoom],
                "fov_multiplier": FOV_MULTIPLIERS[zoom],
                "calibrated_baseline": zoom in (HOLO_ZOOM, ACOG_ZOOM),
            }
            for zoom in ZOOM_IDS
        ],
        "gun_zoom_options": [HOLO_ZOOM, ACOG_ZOOM],
        "assumed_acog_guns": sorted(DEFAULT_ACOG_GUNS),
        "baseline_defaults": SensitivityBaseline().model_dump(),
        "assumptions": [
            "Baseline FOV 90 and aspect 4:3 are editable assumptions.",
            "Baseline INI multipliers are assumed default (0.02 / 0.02).",
            "Baseline optic per gun is assumed ACOG (2.5x) on attacker guns and Holo (1.0x) on defender automatics; override per gun if needed.",
            "Only 1.0x (60) and 2.5x (67) have calibrated baseline ADS values; other baseline zooms are not invented.",
            "Windows pointer speed must be 6/11 with Enhance Pointer Precision off.",
        ],
    }

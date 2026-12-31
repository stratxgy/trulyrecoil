import math

import pytest
from pydantic import ValidationError

from sensitivity import (
    DEFAULT_ACOG_GUNS,
    SensitivityBaseline,
    SensitivityProfile,
    SensitivityUser,
    baseline_zoom_for_gun,
    compute_scales,
    effective_vertical_fov,
    fov_adjustment,
    hip_sens_for_dpi,
    legacy_new_ads_from_old,
)


def enabled_profile(**user_overrides):
    user = SensitivityUser(**user_overrides)
    return SensitivityProfile(enabled=True, user=user)


# ---------------------------------------------------------------------------
# R6 formula checks
# ---------------------------------------------------------------------------


def test_fov_adjustment_matches_published_values():
    assert fov_adjustment("1.0x", 90, 16 / 9) == pytest.approx(0.8541, abs=5e-4)
    assert fov_adjustment("2.5x", 90, 16 / 9) == pytest.approx(0.3424, abs=5e-4)
    assert fov_adjustment("1.0x", 84, 16 / 9) == pytest.approx(0.8615, abs=5e-4)
    assert fov_adjustment("2.5x", 84, 16 / 9) == pytest.approx(0.3532, abs=5e-4)


def test_legacy_conversion_regression_ubisoft_example():
    # Old ADS 30, FOV 60, 16:9, 1.0x -> NewADS ~20 (Ubisoft's own example)
    new_ads = legacy_new_ads_from_old(30, "1.0x", 60, 16 / 9)
    assert round(new_ads) == 20


def test_horizontal_fov_clamp_at_150_degrees():
    # A 4:1 aspect at 90 vFOV exceeds 150 hFOV and must recompute vertical FOV.
    aspect = 4.0
    hfov = math.degrees(2 * math.atan(math.tan(math.radians(45)) * aspect))
    assert hfov > 150
    adjusted = effective_vertical_fov(90, aspect)
    assert adjusted < 90
    new_hfov = math.degrees(
        2 * math.atan(math.tan(math.radians(adjusted / 2)) * aspect)
    )
    assert new_hfov == pytest.approx(150.0, abs=1e-6)
    assert math.isfinite(fov_adjustment("2.5x", 90, aspect))


def test_unsupported_zoom_raises():
    with pytest.raises(ValueError):
        fov_adjustment("8.0x", 90, 16 / 9)
    with pytest.raises(ValueError):
        fov_adjustment("bogus", 90, 16 / 9)


# ---------------------------------------------------------------------------
# Baseline rules and validation
# ---------------------------------------------------------------------------


def test_default_profile_disabled_has_unit_scale():
    profile = SensitivityProfile()
    assert profile.enabled is False
    assert compute_scales(profile, "f2").scale_x == 1.0
    assert compute_scales(profile, "mp5").scale_y == 1.0


def test_default_profile_uses_baseline_values():
    p = SensitivityProfile()
    assert p.baseline.dpi == 800
    assert p.baseline.hip_h == 4
    assert p.baseline.hip_v == 4
    assert p.baseline.ads == {"1.0x": 60.0, "2.5x": 67.0}
    assert p.baseline.fov == 90.0
    assert p.baseline.aspect == pytest.approx(4 / 3)
    assert p.baseline.multiplier_unit == 0.02
    assert p.baseline.x_factor_aiming == 0.02


def test_only_calibrated_baseline_ads_values_exist():
    baseline = SensitivityBaseline()
    assert set(baseline.ads) == {"1.0x", "2.5x"}
    # Other zooms are deliberately absent from baseline ADS.
    for zoom in ("1.5x", "2.0x", "3.0x", "3.5x", "4.0x", "5.0x", "12.0x"):
        assert zoom not in baseline.ads


def test_baseline_requires_holo_and_acog_values():
    with pytest.raises(ValidationError):
        SensitivityBaseline(ads={"1.0x": 60.0})


def test_baseline_zoom_defaults_and_overrides():
    p = SensitivityProfile()
    assert baseline_zoom_for_gun("f2", p) == "2.5x"
    assert baseline_zoom_for_gun("AK12", p) == "2.5x"  # case-insensitive
    assert baseline_zoom_for_gun("mp5", p) == "1.0x"
    assert baseline_zoom_for_gun("", p) == "1.0x"
    assert baseline_zoom_for_gun(None, p) == "1.0x"

    p_override = SensitivityProfile(gun_zooms={"mp5": "2.5x", "f2": "1.0x"})
    assert baseline_zoom_for_gun("MP5", p_override) == "2.5x"
    assert baseline_zoom_for_gun("f2", p_override) == "1.0x"


def test_gun_zoom_override_must_be_calibrated():
    with pytest.raises(ValidationError):
        SensitivityProfile(gun_zooms={"mp5": "3.5x"})
    with pytest.raises(ValidationError):
        SensitivityProfile(gun_zooms={"mp5": "bogus"})


def test_sensitivity_models_reject_non_finite_values():
    with pytest.raises(ValidationError):
        SensitivityUser(hip_h=float("nan"))
    with pytest.raises(ValidationError):
        SensitivityUser(fov=float("inf"))
    with pytest.raises(ValidationError):
        SensitivityUser(ads={"1.0x": float("inf"), "2.5x": 67})
    with pytest.raises(ValidationError):
        SensitivityProfile(trim=float("nan"))
    with pytest.raises(ValidationError):
        SensitivityProfile(baseline={"fov": float("nan")})


def test_user_ads_validation_and_fill_missing():
    user = SensitivityUser(ads={"1.0x": 40})
    assert user.ads["1.0x"] == 40.0
    assert user.ads["2.5x"] == 50.0  # missing user zooms default to neutral 50
    with pytest.raises(ValidationError):
        SensitivityUser(ads={"bogus": 50})
    with pytest.raises(ValidationError):
        SensitivityUser(ads={"1.0x": 0})
    with pytest.raises(ValidationError):
        SensitivityUser(ads={"1.0x": 201})
    with pytest.raises(ValidationError):
        SensitivityUser(hip_h=0)
    with pytest.raises(ValidationError):
        SensitivityUser(fov=100)
    with pytest.raises(ValidationError):
        SensitivityUser(zoom="8.0x")


# ---------------------------------------------------------------------------
# Conversion scales
# ---------------------------------------------------------------------------


def test_enabled_default_user_equals_baseline_scale():
    p = enabled_profile()
    for gun in ("mp5", "f2"):
        r = compute_scales(p, gun)
        assert r.scale_x == pytest.approx(1.0)
        assert r.scale_y == pytest.approx(1.0)


def test_higher_hip_sensitivity_needs_fewer_counts():
    p = enabled_profile(hip_h=8, hip_v=8)  # ADS values default to baseline 60/67
    r = compute_scales(p, "mp5")  # baseline Holo 1.0x = 60, user 1.0x = 60
    assert r.scale_x == pytest.approx(0.5)
    assert r.scale_y == pytest.approx(0.5)


def test_half_sensitivity_needs_twice_counts():
    p = enabled_profile(
        hip_h=2, hip_v=2, ads={"1.0x": 60, "2.5x": 67}
    )
    r = compute_scales(p, "mp5")
    assert r.scale_x == pytest.approx(2.0)
    assert r.scale_y == pytest.approx(2.0)


def test_dpi_alone_does_not_change_scale():
    # DPI is not part of deg/count; changing only DPI must not rescale counts.
    p_low = enabled_profile(dpi=800)
    p_high = enabled_profile(dpi=1600)
    assert compute_scales(p_low, "mp5").scale_y == pytest.approx(
        compute_scales(p_high, "mp5").scale_y
    )


def test_issue_2_user_example():
    # User: 6-6 @ 800 DPI, 39 Holo, 67 ACOG (issue #2)
    user = SensitivityUser(
        hip_h=6,
        hip_v=6,
        dpi=800,
        fov=90,
        aspect=16 / 9,
        ads={"1.0x": 39, "2.5x": 67},
    )
    p = SensitivityProfile(enabled=True, user=user)

    holo = compute_scales(p, "mp5")  # baseline Holo 1.0x = 60
    assert holo.baseline_zoom == "1.0x"
    assert holo.user_zoom == "1.0x"
    # (4 * 60) / (6 * 39) = 1.02564 (not 0.411)
    assert holo.scale_y == pytest.approx((4 * 60) / (6 * 39), rel=1e-6)

    acog = compute_scales(p, "f2")  # baseline ACOG 2.5x = 67, user 67
    assert acog.baseline_zoom == "2.5x"
    assert acog.user_zoom == "2.5x"
    # Same ADS value, sens 6 vs 4 -> fewer counts (not multiplied by 1.5)
    assert acog.scale_y == pytest.approx(4 / 6, rel=1e-6)


def test_acog_gun_with_user_on_holo_uses_cross_zoom_ratio():
    # f2 baseline is ACOG (2.5x=67); user explicitly selects Holo 1.0x=60.
    p = enabled_profile(zoom="1.0x")
    r = compute_scales(p, "f2")
    assert r.baseline_zoom == "2.5x"
    assert r.user_zoom == "1.0x"
    expected = (67 * fov_adjustment("2.5x", 90, 4 / 3)) / (
        60 * fov_adjustment("1.0x", 90, 16 / 9)
    )
    assert r.scale_y == pytest.approx(expected, rel=1e-6)
    assert r.scale_y == pytest.approx(0.4478, abs=1e-3)


def test_standard_ads_mode_uses_single_value_for_all_zooms():
    p = enabled_profile(
        ads_mode="standard",
        ads_standard=60,
    )
    holo = compute_scales(p, "mp5")  # baseline 60 vs standard 60 at 1.0x
    assert holo.scale_y == pytest.approx(1.0)
    acog = compute_scales(p, "f2")  # baseline 67@2.5x vs standard 60@2.5x
    assert acog.scale_y == pytest.approx(67 / 60, rel=1e-6)


def test_fov_difference_is_applied_to_ads_scale():
    p = enabled_profile(fov=84, aspect=16 / 9)
    r = compute_scales(p, "f2")
    expected = fov_adjustment("2.5x", 90, 4 / 3) / fov_adjustment(
        "2.5x", 84, 16 / 9
    )
    assert r.scale_y == pytest.approx(expected, rel=1e-6)
    assert r.scale_y == pytest.approx(0.9694, abs=1e-3)


def test_baseline_aspect_only_matters_for_extreme_hfov():
    # Normal aspects at 90 vFOV do not hit the 150 degree horizontal clamp.
    assert effective_vertical_fov(90, 4 / 3) == pytest.approx(90.0)
    assert effective_vertical_fov(90, 16 / 9) == pytest.approx(90.0)


def test_split_horizontal_vertical_sensitivity_scales_per_axis():
    p = enabled_profile(
        hip_h=4, hip_v=10, ads={"1.0x": 60, "2.5x": 67, "12.0x": 50}
    )
    r = compute_scales(p, "mp5")
    assert r.scale_x == pytest.approx(1.0)
    assert r.scale_y == pytest.approx(0.4)


def test_custom_ini_multiplier_and_xfactor():
    # 40 sens with unit 0.002 equals effective sens 4 at default unit 0.02.
    p = enabled_profile(
        hip_h=40,
        hip_v=40,
        multiplier_unit=0.002,
        x_factor_aiming=0.02,
        ads={"1.0x": 60, "2.5x": 67},
    )
    r = compute_scales(p, "mp5")
    assert r.scale_y == pytest.approx(1.0)

    # XFactorAiming scales ADS sensitivity: 0.04 is twice as fast as 0.02.
    p2 = enabled_profile(
        x_factor_aiming=0.04,
        ads={"1.0x": 60, "2.5x": 67},
    )
    assert compute_scales(p2, "mp5").scale_y == pytest.approx(0.5)


def test_trim_multiplier_applies_to_both_axes():
    p = SensitivityProfile(enabled=True, trim=1.1)
    r = compute_scales(p, "mp5")
    assert r.scale_x == pytest.approx(1.1)
    assert r.scale_y == pytest.approx(1.1)


def test_other_user_zooms_are_supported():
    p = enabled_profile(
        zoom="3.5x",
        ads={"1.0x": 60, "2.5x": 67, "3.5x": 80},
    )
    r = compute_scales(p, "mp5")
    assert r.baseline_zoom == "1.0x"
    assert r.user_zoom == "3.5x"
    expected = (60 * fov_adjustment("1.0x", 90, 4 / 3)) / (
        80 * fov_adjustment("3.5x", 90, 16 / 9)
    )
    assert r.scale_y == pytest.approx(expected, rel=1e-6)


def test_dpi_helper():
    assert hip_sens_for_dpi(4, 800, 1600) == pytest.approx(2.0)
    assert hip_sens_for_dpi(4, 800, 400) == pytest.approx(8.0)
    assert hip_sens_for_dpi(4, 800, 800) == pytest.approx(4.0)
    with pytest.raises(ValueError):
        hip_sens_for_dpi(4, 800, 0)


def test_default_acog_gun_list_contains_known_attackers():
    for gun in ("f2", "r4c", "ak12", "m4", "c8-sfw"):
        assert gun in DEFAULT_ACOG_GUNS
    for gun in ("mp5", "p90", "mpx", "vector"):
        assert gun not in DEFAULT_ACOG_GUNS

"""Humanization model, deterministic RNG, engine integration and API tests."""
import json

import pytest
from fastapi.testclient import TestClient

from app import create_app
from config_store import ConfigStore
from control_loop import ControlEngine, RecoilLoopState
from humanization import (
    HUMANIZATION_DEFAULT_SEED,
    HUMANIZATION_INTERVAL_MAX,
    HUMANIZATION_INTERVAL_MIN,
    HUMANIZATION_JITTER_MAX,
    HUMANIZATION_SEED_MAX,
    HumanizationSettings,
    Humanizer,
)
from state import AppState, Settings
from tests.fakes import FakeController


# ---------------------------------------------------------------------------
# Settings / validation
# ---------------------------------------------------------------------------


def test_humanization_defaults_disabled_and_bounded():
    h = HumanizationSettings()
    assert h.enabled is False
    assert h.mode == "simple"
    assert h.vertical_jitter_pct == 8.0
    assert h.horizontal_jitter_pct == 8.0
    assert h.timing_jitter_pct == 10.0
    assert h.variation_interval_ms == 100
    assert h.seed == HUMANIZATION_DEFAULT_SEED


def test_settings_and_appstate_roundtrip_humanization():
    state = AppState()
    state.set_humanization_settings(
        HumanizationSettings(
            enabled=True,
            mode="advanced",
            vertical_jitter_pct=12.5,
            horizontal_jitter_pct=22.5,
            timing_jitter_pct=15.0,
            variation_interval_ms=250,
            seed=98765,
        )
    )
    snapshot = state.get_settings()
    assert snapshot["humanization"]["enabled"] is True
    assert snapshot["humanization"]["mode"] == "advanced"
    assert snapshot["humanization"]["seed"] == 98765
    validated = Settings.model_validate(snapshot)
    assert validated.humanization.vertical_jitter_pct == 12.5
    assert validated.humanization.variation_interval_ms == 250

    restored = AppState(validated)
    assert restored.get_humanization_settings().enabled is True
    assert restored.get_humanization_settings().seed == 98765


def test_humanization_from_partial_handles_legacy_and_corrupt_fields():
    assert Settings.from_partial({}).humanization.enabled is False
    assert Settings.from_partial({"humanization": None}).humanization.enabled is False
    assert Settings.from_partial({"humanization": "garbage"}).humanization.enabled is False

    partial = Settings.from_partial(
        {
            "humanization": {
                "enabled": True,
                "mode": "bogus",
                "vertical_jitter_pct": 999,  # invalid -> default 8
                "horizontal_jitter_pct": 15.5,
                "timing_jitter_pct": -5,  # invalid -> default 10
                "variation_interval_ms": 250,
                "seed": 42,
                "unknown": 123,
            }
        }
    ).humanization
    assert partial.enabled is True
    assert partial.mode == "simple"
    assert partial.vertical_jitter_pct == 8.0
    assert partial.horizontal_jitter_pct == 15.5
    assert partial.timing_jitter_pct == 10.0
    assert partial.variation_interval_ms == 250
    assert partial.seed == 42


@pytest.mark.parametrize(
    "field, bad_value",
    [
        ("vertical_jitter_pct", -0.1),
        ("vertical_jitter_pct", HUMANIZATION_JITTER_MAX + 0.1),
        ("horizontal_jitter_pct", -1),
        ("horizontal_jitter_pct", 51),
        ("timing_jitter_pct", 100),
        ("variation_interval_ms", HUMANIZATION_INTERVAL_MIN - 1),
        ("variation_interval_ms", HUMANIZATION_INTERVAL_MAX + 1),
        ("seed", -1),
        ("seed", HUMANIZATION_SEED_MAX + 1),
        ("seed", 1.5),
    ],
)
def test_humanization_model_rejects_invalid_values(field, bad_value):
    with pytest.raises(Exception):
        HumanizationSettings.model_validate({field: bad_value})


def test_humanization_model_rejects_non_finite_values():
    for field in ("vertical_jitter_pct", "horizontal_jitter_pct", "timing_jitter_pct"):
        for value in (float("nan"), float("inf"), float("-inf")):
            with pytest.raises(Exception):
                HumanizationSettings.model_validate({field: value})


# ---------------------------------------------------------------------------
# Deterministic Humanizer
# ---------------------------------------------------------------------------


def test_movement_factors_are_deterministic_by_seed_and_bounded():
    h1 = Humanizer()
    h2 = Humanizer()
    h3 = Humanizer()
    assert h1.sync(True, 1234) and h2.sync(True, 1234) and h3.sync(True, 4321)
    seq1 = [h1.movement_factors(i * 0.1, 25.0, 15.0, 100) for i in range(30)]
    seq2 = [h2.movement_factors(i * 0.1, 25.0, 15.0, 100) for i in range(30)]
    seq3 = [h3.movement_factors(i * 0.1, 25.0, 15.0, 100) for i in range(30)]
    assert seq1 == seq2
    assert seq1 != seq3
    for vy, hx in seq1:
        assert 0.75 <= vy <= 1.25
        assert 0.85 <= hx <= 1.15


def test_movement_factors_cached_until_interval_elapses():
    h = Humanizer()
    h.sync(True, 777)
    first = h.movement_factors(1.0, 50.0, 50.0, 100)
    assert h.movement_factors(1.05, 50.0, 50.0, 100) == first
    assert h.movement_factors(1.099, 50.0, 50.0, 100) == first
    # After the interval, a fresh random draw is made (very likely different).
    later = [h.movement_factors(1.1 + i * 0.1, 50.0, 50.0, 100) for i in range(20)]
    assert any(sample != first for sample in later)


def test_movement_zero_percent_is_exact_and_consumes_no_variation():
    h = Humanizer()
    h.sync(True, 5)
    assert h.movement_factors(0.0, 0.0, 0.0, 100) == (1.0, 1.0)
    assert h.movement_factors(1.0, 0.0, 20.0, 100)[0] == 1.0


def test_timing_delay_is_deterministic_by_seed_and_within_bounds():
    h1 = Humanizer()
    h2 = Humanizer()
    h3 = Humanizer()
    h1.sync(True, 99)
    h2.sync(True, 99)
    h3.sync(True, 100)
    seq1 = [h1.timing_delay_ms(100, 25.0) for _ in range(100)]
    seq2 = [h2.timing_delay_ms(100, 25.0) for _ in range(100)]
    seq3 = [h3.timing_delay_ms(100, 25.0) for _ in range(100)]
    assert seq1 == seq2
    assert seq1 != seq3
    assert all(75 <= v <= 125 for v in seq1)
    assert len(set(seq1)) > 1


def test_timing_delay_zero_percent_and_clamps():
    h = Humanizer()
    assert h.timing_delay_ms(250, 0.0) == 250
    assert h.timing_delay_ms(1, 50.0) >= 1
    assert h.timing_delay_ms(5000, 50.0) <= 5000
    # Extreme inputs are still clamped by the pure helper.
    assert h.timing_delay_ms(0, 50.0) >= 1
    assert h.timing_delay_ms(999999, 50.0) <= 5000


def test_seed_change_resets_deterministic_sequence():
    h = Humanizer()
    h.sync(True, 123)
    first = [h.timing_delay_ms(100, 20.0) for _ in range(5)]
    h.sync(True, 123)  # same seed while active: sequence continues
    continued = [h.timing_delay_ms(100, 20.0) for _ in range(5)]
    h.sync(True, 456)
    h.sync(True, 123)
    restarted = [h.timing_delay_ms(100, 20.0) for _ in range(5)]
    assert restarted == first
    assert continued != first


# ---------------------------------------------------------------------------
# ControlEngine offline simulation with the fake controller
# ---------------------------------------------------------------------------


def _run_recoil_offline(seed=1234, humanization=None, ticks=60):
    state = AppState()
    if humanization is not None:
        state.set_humanization_settings(humanization)
    state.toggle_enabled()
    state.set_active_value(50.0)
    state.set_horizontal_value(25.0)
    state.set_horizontal_delay(0)
    state.set_horizontal_duration(0)
    fake = FakeController()
    engine = ControlEngine(state, fake)
    ls = RecoilLoopState()
    fake.buttons["LMB"] = True
    for i in range(ticks):
        engine.process_recoil_tick(i * 0.01, 0.01, ls)
    return fake.moves


def test_engine_humanization_disabled_by_default_is_exact_baseline():
    moves = _run_recoil_offline(humanization=None)
    assert moves == [(5, 10)] * 60


def test_engine_humanization_is_reproducible_with_seed_and_bounded():
    settings = HumanizationSettings(
        enabled=True,
        vertical_jitter_pct=20.0,
        horizontal_jitter_pct=20.0,
        timing_jitter_pct=20.0,
        variation_interval_ms=50,
        seed=4242,
    )
    moves_a = _run_recoil_offline(humanization=settings)
    moves_b = _run_recoil_offline(humanization=settings)
    assert moves_a == moves_b
    assert moves_a != [(5, 10)] * 60
    # Every per-tick move stays within the configured +/-20% envelope
    # (small rounding from the fractional accumulator is expected).
    assert all(abs(dx) <= 7 and dx >= 3 for dx, _ in moves_a)
    assert all(7 <= dy <= 13 for _, dy in moves_a)
    assert sum(dy for _, dy in moves_a) > 0
    assert sum(dx for dx, _ in moves_a) > 0

    other = HumanizationSettings(
        enabled=True,
        vertical_jitter_pct=20.0,
        horizontal_jitter_pct=20.0,
        timing_jitter_pct=20.0,
        variation_interval_ms=50,
        seed=9999,
    )
    assert _run_recoil_offline(humanization=other) != moves_a


def test_engine_rapid_fire_timing_humanization_reproducible_and_range_bounded():
    def run(seed):
        state = AppState()
        state.set_humanization_settings(
            HumanizationSettings(
                enabled=True,
                timing_jitter_pct=25.0,
                seed=seed,
            )
        )
        fake = FakeController()
        engine = ControlEngine(state, fake)
        # Existing fixed/random base delay is chosen first; Humanization adds
        # bounded timing variation on top in a reproducible sequence.
        return [engine._humanized_rapid_fire_delay(100) for _ in range(20)]

    first = run(555)
    second = run(555)
    other = run(556)
    assert first == second
    assert first != other
    assert all(75 <= value <= 125 for value in first)
    assert len(set(first)) > 1

    # Disabled Humanization leaves the chosen base delay untouched.
    state = AppState()
    engine = ControlEngine(state, FakeController())
    assert [engine._humanized_rapid_fire_delay(123) for _ in range(5)] == [123] * 5


def test_engine_humanization_toggle_off_restores_baseline():
    state = AppState()
    state.set_humanization_settings(
        HumanizationSettings(
            enabled=True,
            vertical_jitter_pct=50.0,
            horizontal_jitter_pct=50.0,
            variation_interval_ms=20,
            seed=7,
        )
    )
    state.toggle_enabled()
    state.set_active_value(50.0)
    fake = FakeController()
    engine = ControlEngine(state, fake)
    ls = RecoilLoopState()
    fake.buttons["LMB"] = True
    for i in range(10):
        engine.process_recoil_tick(i * 0.01, 0.01, ls)
    assert any(move != (0, 10) for move in fake.moves)

    state.set_humanization_settings(
        HumanizationSettings(enabled=False, seed=7)
    )
    fake.moves.clear()
    fake.buttons["LMB"] = False
    engine.process_recoil_tick(0.2, 0.01, ls)
    fake.buttons["LMB"] = True
    for i in range(10):
        engine.process_recoil_tick(0.3 + i * 0.01, 0.01, ls)
    assert fake.moves == [(0, 10)] * 10


# ---------------------------------------------------------------------------
# API / persistence / reset
# ---------------------------------------------------------------------------


class HumEnv:
    def __init__(self, tmp_path):
        self.config_dir = str(tmp_path / "configs")
        self.store = ConfigStore(self.config_dir)
        self.store.write_configs("r6.json", {})
        self.state = AppState.from_store(self.store)
        self.fake = FakeController()
        self.engine = ControlEngine(self.state, self.fake)
        self.app = create_app(self.state, self.store, self.engine, self.fake)
        self.persister = self.app.state.persister
        self.client = TestClient(self.app)


@pytest.fixture
def hum_env(tmp_path):
    return HumEnv(tmp_path)


def test_api_humanization_get_put_persist_restart(hum_env, tmp_path):
    data = hum_env.client.get("/humanization").json()
    assert data["profile"]["enabled"] is False
    assert data["profile"]["mode"] == "simple"
    assert data["profile"]["seed"] == HUMANIZATION_DEFAULT_SEED
    assert data["meta"]["limits"]["jitter_pct"] == {"min": 0.0, "max": 50.0}
    assert data["meta"]["limits"]["seed"]["max"] == HUMANIZATION_SEED_MAX

    payload = {
        "enabled": True,
        "mode": "advanced",
        "vertical_jitter_pct": 12.5,
        "horizontal_jitter_pct": 6,
        "timing_jitter_pct": 18,
        "variation_interval_ms": 250,
        "seed": 20261230,
    }
    r = hum_env.client.put("/humanization", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["profile"] == {
        **payload,
        "vertical_jitter_pct": 12.5,
        "horizontal_jitter_pct": 6.0,
        "timing_jitter_pct": 18.0,
        "seed": 20261230,
    }
    assert hum_env.client.get("/humanization").json()["profile"]["enabled"] is True

    hum_env.persister.flush()
    saved = json.loads(
        (tmp_path / "configs" / "settings.json").read_text(encoding="utf-8")
    )
    assert saved["humanization"]["enabled"] is True
    assert saved["humanization"]["seed"] == 20261230

    # Simulate restart with a fresh store/state in the same directory.
    restored = AppState.from_store(ConfigStore(hum_env.config_dir))
    profile = restored.get_humanization_settings()
    assert profile.enabled is True
    assert profile.mode == "advanced"
    assert profile.vertical_jitter_pct == 12.5
    assert profile.horizontal_jitter_pct == 6.0
    assert profile.timing_jitter_pct == 18.0
    assert profile.variation_interval_ms == 250
    assert profile.seed == 20261230


def test_api_humanization_reset_defaults(hum_env, tmp_path):
    hum_env.client.put(
        "/humanization",
        json={
            "enabled": True,
            "mode": "advanced",
            "vertical_jitter_pct": 30,
            "horizontal_jitter_pct": 25,
            "timing_jitter_pct": 20,
            "variation_interval_ms": 500,
            "seed": 77,
        },
    )
    r = hum_env.client.post("/humanization/reset")
    assert r.status_code == 200
    profile = r.json()["profile"]
    assert profile == HumanizationSettings().model_dump()
    hum_env.persister.flush()
    restored = AppState.from_store(ConfigStore(hum_env.config_dir))
    assert restored.get_humanization_settings().enabled is False
    assert restored.get_humanization_settings().seed == HUMANIZATION_DEFAULT_SEED


@pytest.mark.parametrize(
    "bad_patch",
    [
        {"vertical_jitter_pct": 50.1},
        {"horizontal_jitter_pct": -1},
        {"timing_jitter_pct": 9999},
        {"variation_interval_ms": 19},
        {"variation_interval_ms": 1001},
        {"seed": -1},
        {"seed": HUMANIZATION_SEED_MAX + 1},
        {"seed": 1.5},
        {"mode": "expert"},
        {"enabled": "not-a-bool"},
    ],
)
def test_api_humanization_rejects_invalid_values(hum_env, bad_patch):
    payload = {**HumanizationSettings().model_dump(), **bad_patch}
    r = hum_env.client.put("/humanization", json=payload)
    assert r.status_code == 422
    assert hum_env.state.get_humanization_settings().enabled is False


def test_api_humanization_rejects_non_finite_json(hum_env):
    for raw in (
        '{"vertical_jitter_pct": NaN}',
        '{"timing_jitter_pct": Infinity}',
        '{"seed": -Infinity}',
    ):
        r = hum_env.client.put(
            "/humanization",
            content=raw,
            headers={"Content-Type": "application/json"},
        )
        assert r.status_code == 422, raw


def test_legacy_settings_without_humanization_load_disabled(tmp_path):
    store = ConfigStore(str(tmp_path / "configs"))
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
            "current_config_file": "r6.json",
            "sensitivity": {},
        }
    )
    state = AppState.from_store(store)
    assert state.get_toggle_button() == "M4"
    profile = state.get_humanization_settings()
    assert profile.enabled is False
    assert profile == HumanizationSettings()
    assert state.get_humanization_runtime() is None

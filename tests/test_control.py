import random
import time

from control_loop import (
    ControlEngine,
    RecoilCompensator,
    RecoilLoopState,
    compute_rapid_fire_delay_ms,
)
from state import AppState
from tests.fakes import FakeController


# ---------------------------------------------------------------------------
# RecoilCompensator
# ---------------------------------------------------------------------------


def test_fractional_pull_down_is_not_lost():
    comp = RecoilCompensator()
    moves = [
        comp.step(0.01, 1.0, 0.0, hold_ms=1000, delay_ms=500, duration_ms=2000)
        for _ in range(10)
    ]
    total_y = sum(dy for _, dy in moves)
    assert total_y == 2  # 10 ticks * (1/5) = 2 units, accumulated across ticks
    assert any(dy == 0 for _, dy in moves)  # proves fractional accumulation
    assert all(dx == 0 for dx, _ in moves)


def test_rate_matches_original_behaviour():
    comp = RecoilCompensator()
    for _ in range(5):
        dx, dy = comp.step(0.01, 50.0, 0.0, 1000, 500, 2000)
        assert (dx, dy) == (0, 10)  # round(50/5) = 10 per 10 ms tick


def test_movement_scales_with_elapsed_time():
    comp = RecoilCompensator()
    assert comp.step(0.02, 50.0, 0.0, 1000, 500, 2000) == (0, 20)
    assert comp.step(0.005, 50.0, 0.0, 1000, 500, 2000) == (0, 5)
    assert comp.step(0.0, 50.0, 0.0, 1000, 500, 2000) == (0, 0)


def test_horizontal_delay_and_duration_window():
    comp = RecoilCompensator()
    results = {}
    for hold_ms in (50, 100, 400, 600, 601):
        results[hold_ms] = comp.step(0.01, 0.0, 25.0, hold_ms, 100, 500)
    assert results[50] == (0, 0)  # before delay
    assert results[100] == (5, 0)  # delay reached (inclusive)
    assert results[400] == (5, 0)  # inside window
    assert results[600] == (5, 0)  # window end inclusive
    assert results[601] == (0, 0)  # after delay + duration


def test_zero_duration_means_forever():
    comp = RecoilCompensator()
    assert comp.step(0.01, 0.0, 10.0, 123456, 0, 0) == (2, 0)


def test_negative_horizontal_moves_left():
    comp = RecoilCompensator()
    assert comp.step(0.01, 0.0, -25.0, 1000, 0, 0) == (-5, 0)


def test_reset_clears_fractional_remainder():
    comp = RecoilCompensator()
    for _ in range(3):
        comp.step(0.01, 1.0, 0.0, 1000, 500, 2000)  # would round to 1 on the 4th tick
    comp.reset()
    assert comp.step(0.01, 1.0, 0.0, 1000, 500, 2000) == (0, 0)
    assert comp.step(0.01, 1.0, 0.0, 1000, 500, 2000) == (0, 0)


# ---------------------------------------------------------------------------
# Rapid fire delay
# ---------------------------------------------------------------------------


def test_rapid_fire_fixed_delay():
    assert compute_rapid_fire_delay_ms(False, 100, 50, 150) == 100


def test_rapid_fire_random_delay_in_range():
    rng = random.Random(1234)
    values = [
        compute_rapid_fire_delay_ms(True, 100, 50, 150, rng) for _ in range(50)
    ]
    assert all(50 <= v <= 150 for v in values)
    assert len(set(values)) > 1


def test_rapid_fire_random_with_inverted_range_uses_min():
    assert compute_rapid_fire_delay_ms(True, 100, 150, 50) == 150
    assert compute_rapid_fire_delay_ms(True, 100, 150, 150) == 150


# ---------------------------------------------------------------------------
# ControlEngine tick logic
# ---------------------------------------------------------------------------


def make_engine(arm_delay=2.0):
    state = AppState()
    fake = FakeController()
    engine = ControlEngine(state, fake, rapid_fire_arm_delay=arm_delay)
    return state, fake, engine


def test_master_toggle_button_edge_detection():
    state, fake, engine = make_engine()
    ls = RecoilLoopState()
    fake.buttons["M5"] = True
    engine.process_recoil_tick(1.0, 0.01, ls)
    assert state.get_enabled() is True
    engine.process_recoil_tick(1.01, 0.01, ls)  # still held: no double toggle
    assert state.get_enabled() is True
    fake.buttons["M5"] = False
    engine.process_recoil_tick(1.02, 0.01, ls)
    fake.buttons["M5"] = True
    engine.process_recoil_tick(1.03, 0.01, ls)
    assert state.get_enabled() is False


def test_recoil_requires_master_enable_and_lmb():
    state, fake, engine = make_engine()
    ls = RecoilLoopState()
    state.set_active_value(50.0)
    fake.buttons["LMB"] = True
    engine.process_recoil_tick(1.0, 0.01, ls)  # master disabled
    assert fake.moves == []

    state.toggle_enabled()
    engine.process_recoil_tick(1.01, 0.01, ls)
    engine.process_recoil_tick(1.02, 0.01, ls)
    assert fake.moves == [(0, 10), (0, 10)]

    fake.buttons["LMB"] = False
    engine.process_recoil_tick(1.03, 0.01, ls)
    assert len(fake.moves) == 2


def test_recoil_require_rmb():
    state, fake, engine = make_engine()
    ls = RecoilLoopState()
    state.toggle_enabled()
    state.set_active_value(50.0)
    state.set_require_rmb(True)
    fake.buttons["LMB"] = True
    engine.process_recoil_tick(1.0, 0.01, ls)
    assert fake.moves == []

    fake.buttons["RMB"] = True
    engine.process_recoil_tick(1.01, 0.01, ls)
    assert fake.moves == [(0, 10)]


def test_recoil_horizontal_window_in_engine_tick():
    state, fake, engine = make_engine()
    ls = RecoilLoopState()
    state.toggle_enabled()
    state.set_active_value(0.0)
    state.set_horizontal_value(25.0)
    state.set_horizontal_delay(100)
    state.set_horizontal_duration(500)
    fake.buttons["LMB"] = True

    engine.process_recoil_tick(0.0, 0.01, ls)  # hold 0
    assert fake.moves == []
    engine.process_recoil_tick(0.1, 0.01, ls)  # hold 100 ms -> active
    assert fake.moves == [(5, 0)]
    engine.process_recoil_tick(0.7, 0.01, ls)  # hold 700 ms -> past window
    assert fake.moves == [(5, 0)]


def test_rapid_fire_toggle_arming_and_reset():
    state, fake, engine = make_engine(arm_delay=2.0)
    ls = RecoilLoopState()
    state.set_rapid_fire_enabled(True)
    state.set_rapid_fire_toggle_button("MMB")
    fake.buttons["MMB"] = True

    engine.process_recoil_tick(0.0, 0.01, ls)  # armed at t=0, still inside 2 s window
    assert engine.rapid_fire_active is False

    fake.buttons["MMB"] = False
    engine.process_recoil_tick(1.0, 0.01, ls)
    fake.buttons["MMB"] = True
    engine.process_recoil_tick(2.5, 0.01, ls)  # rising edge after arming delay
    assert engine.rapid_fire_active is True

    fake.buttons["MMB"] = False
    engine.process_recoil_tick(3.0, 0.01, ls)
    assert engine.rapid_fire_active is True  # stays active

    state.set_rapid_fire_enabled(False)
    engine.process_recoil_tick(3.1, 0.01, ls)
    assert engine.rapid_fire_active is False


def test_rapid_fire_toggle_button_cleared_does_not_stick():
    state, fake, engine = make_engine(arm_delay=0.0)
    ls = RecoilLoopState()
    state.set_rapid_fire_enabled(True)
    state.set_rapid_fire_toggle_button("")
    fake.buttons["MMB"] = True  # held while no button is configured
    engine.process_recoil_tick(0.0, 0.01, ls)
    assert engine.rapid_fire_active is False

    # Assigning MMB while it is still held counts as a fresh rising edge.
    state.set_rapid_fire_toggle_button("MMB")
    engine.process_recoil_tick(1.0, 0.01, ls)
    assert engine.rapid_fire_active is True


def test_engine_reconnects_and_resets_state():
    state, fake, engine = make_engine()
    ls = RecoilLoopState()
    state.toggle_enabled()
    state.set_active_value(50.0)
    fake.buttons["LMB"] = True
    engine.process_recoil_tick(1.0, 0.01, ls)
    assert len(fake.moves) == 1

    fake.connected = False
    engine.start()
    try:
        deadline = time.monotonic() + 2.0
        while fake.connect_calls == 0 and time.monotonic() < deadline:
            time.sleep(0.005)
        assert fake.connect_calls >= 1
    finally:
        engine.stop()
    assert not engine.is_running()


def test_engine_applies_sensitivity_scale_per_gun_and_axis():
    from sensitivity import SensitivityProfile, SensitivityUser

    state, fake, engine = make_engine()
    ls = RecoilLoopState()
    state.set_sensitivity_profile(
        SensitivityProfile(
            enabled=True,
            user=SensitivityUser(
                hip_h=2,
                hip_v=2,
                ads={"1.0x": 60, "2.5x": 134},
            ),
        )
    )
    state.toggle_enabled()
    state.set_active_value(50.0)
    state.set_horizontal_value(25.0)
    state.set_horizontal_delay(0)
    state.set_horizontal_duration(0)
    fake.buttons["LMB"] = True

    # mp5 baseline is Holo 1.0x=60 vs user 1.0x=60 with hip 2 -> 2x counts.
    state.set_current_gun("mp5")
    engine.process_recoil_tick(1.0, 0.01, ls)
    assert fake.moves[-1] == (10, 20)  # x = 25/5 * 2, y = 50/5 * 2

    # f2 baseline is ACOG 2.5x=67 vs user 2.5x=134 with hip 2 -> 1x counts.
    state.set_current_gun("f2")
    ls2 = RecoilLoopState()
    engine.process_recoil_tick(1.0, 0.01, ls2)
    assert fake.moves[-1] == (5, 10)

    # Disabling conversion returns to raw baseline counts.
    profile = state.get_sensitivity_profile()
    profile.enabled = False
    state.set_sensitivity_profile(profile)
    ls3 = RecoilLoopState()
    engine.process_recoil_tick(1.0, 0.01, ls3)
    assert fake.moves[-1] == (5, 10)


def test_engine_threads_run_recoil_and_rapid_fire_concurrently():
    state, fake, engine = make_engine(arm_delay=0.0)
    engine._tick_interval = 0.002
    state.toggle_enabled()
    state.set_active_value(50.0)
    state.set_rapid_fire_enabled(True)
    state.set_rapid_fire_toggle_button("MMB")
    state.set_rapid_fire_delay_ms(5)
    fake.buttons["LMB"] = True
    fake.buttons["MMB"] = True  # rising edge -> rapid fire on

    engine.start()
    try:
        deadline = time.monotonic() + 2.0
        while (fake.clicks < 3 or not fake.moves) and time.monotonic() < deadline:
            time.sleep(0.005)
        assert fake.clicks >= 3
        assert sum(dy for _, dy in fake.moves) > 0
        assert engine.rapid_fire_active is True
    finally:
        engine.stop()

    assert not engine.is_running()

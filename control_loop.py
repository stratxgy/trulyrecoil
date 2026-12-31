"""Recoil compensation and rapid-fire engine (no web-framework dependencies)."""
from __future__ import annotations

import logging
import random
import threading
import time
from dataclasses import dataclass
from typing import Protocol

from humanization import Humanizer
from state import RAPID_FIRE_MS_MAX

logger = logging.getLogger(__name__)

TICK_INTERVAL_S = 0.01
RAPID_FIRE_ARM_DELAY_S = 2.0
RECONNECT_INTERVAL_S = 0.5
MOVE_DIVISOR = 5.0
MAX_TICK_DT_S = 0.1  # cap catch-up jump after a stall


class MouseController(Protocol):
    """Hardware interface implemented by mouse.makcu.makcu_controller."""

    def is_connected(self) -> bool: ...

    def connect(self): ...

    def get_button_state(self, button_name: str) -> bool: ...

    def simple_move_mouse(self, x: int, y: int) -> bool: ...

    def click_lmb(self) -> bool: ...


class RecoilCompensator:
    """Converts recoil config values into integer mouse moves.

    Fractional movement is accumulated across ticks so small values are never
    lost to rounding, and movement scales with actual elapsed time (``dt_s``)
    so a slow or delayed tick does not change the recoil rate.
    """

    def __init__(self) -> None:
        self._acc_x = 0.0
        self._acc_y = 0.0

    def reset(self) -> None:
        self._acc_x = 0.0
        self._acc_y = 0.0

    def step(
        self,
        dt_s: float,
        pull_down: float,
        horizontal: float,
        hold_ms: float,
        delay_ms: float,
        duration_ms: float,
    ) -> tuple[int, int]:
        scale = max(0.0, dt_s) / TICK_INTERVAL_S

        if pull_down > 0:
            self._acc_y += (pull_down / MOVE_DIVISOR) * scale

        horizontal_active = (
            horizontal != 0
            and hold_ms >= delay_ms
            and (duration_ms == 0 or hold_ms <= delay_ms + duration_ms)
        )
        if horizontal_active:
            self._acc_x += (horizontal / MOVE_DIVISOR) * scale

        dx = round(self._acc_x)
        dy = round(self._acc_y)
        self._acc_x -= dx
        self._acc_y -= dy
        return int(dx), int(dy)


def compute_rapid_fire_delay_ms(
    random_enabled: bool,
    delay_ms: int,
    random_min: int,
    random_max: int,
    rng: random.Random | None = None,
) -> int:
    """Delay in milliseconds until the next rapid-fire click."""
    if random_enabled:
        if random_max > random_min:
            return (rng or random).randint(random_min, random_max)
        return random_min
    return delay_ms


@dataclass
class RecoilLoopState:
    """Edge-detection state for the recoil/button loop."""

    toggle_was_pressed: bool = False
    rf_toggle_was_pressed: bool = False
    lmb_hold_start: float | None = None
    rf_toggled_on: bool = False
    rf_was_enabled: bool = False
    rf_enable_time: float = 0.0


class ControlEngine:
    """Runs the recoil loop and rapid-fire loop in separate daemon threads.

    Rapid fire runs on its own thread so the blocking ``click_lmb`` (press /
    release with short sleeps) never stalls recoil compensation.
    """

    def __init__(
        self,
        state,
        controller: MouseController,
        *,
        tick_interval: float = TICK_INTERVAL_S,
        rapid_fire_arm_delay: float = RAPID_FIRE_ARM_DELAY_S,
        rng: random.Random | None = None,
        clock=time.monotonic,
    ):
        self.state = state
        self.controller = controller
        self._tick_interval = tick_interval
        self._rf_arm_delay = rapid_fire_arm_delay
        self._rng = rng or random.Random()
        self._clock = clock
        self._stop = threading.Event()
        self._rf_active = threading.Event()
        self._io_lock = threading.Lock()
        self._recoil = RecoilCompensator()
        self._humanizer = Humanizer()
        self._humanization_active = False
        self._threads: list[threading.Thread] = []

    # -- lifecycle ---------------------------------------------------------
    def start(self) -> None:
        if self.is_running():
            return
        self._stop.clear()
        self._threads = [
            threading.Thread(
                target=self._recoil_loop, name="recoil-loop", daemon=True
            ),
            threading.Thread(
                target=self._rapid_fire_loop, name="rapid-fire-loop", daemon=True
            ),
        ]
        for thread in self._threads:
            thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        self._rf_active.clear()
        current = threading.current_thread()
        for thread in self._threads:
            if thread is not current:
                thread.join(timeout)
        self._threads = []

    def is_running(self) -> bool:
        return any(t.is_alive() for t in self._threads)

    @property
    def rapid_fire_active(self) -> bool:
        return self._rf_active.is_set()

    # -- helpers -----------------------------------------------------------
    def _wait(self, seconds: float) -> None:
        if seconds > 0:
            self._stop.wait(seconds)

    def new_loop_state(self) -> RecoilLoopState:
        return RecoilLoopState()

    def _active_humanization(self):
        """Return the active Humanization snapshot or None (cheap when off)."""
        runtime = self.state.get_humanization_runtime()
        if runtime is None:
            if self._humanization_active:
                self._humanizer.sync(False, 0)
                self._humanization_active = False
            return None
        if self._humanizer.sync(True, runtime.seed):
            self._humanization_active = True
        return runtime

    def _humanized_rapid_fire_delay(self, base_delay_ms: int) -> int:
        humanization = self._active_humanization()
        if humanization is None:
            return base_delay_ms
        return self._humanizer.timing_delay_ms(
            base_delay_ms,
            humanization.timing_jitter_pct,
            max_ms=RAPID_FIRE_MS_MAX,
        )

    # -- recoil / button tick ---------------------------------------------
    def process_recoil_tick(self, now: float, dt: float, ls: RecoilLoopState) -> None:
        """Process one recoil/button tick (controller is assumed connected)."""
        state = self.state
        controller = self.controller
        # Sync enable/seed transitions even while no recoil hold is active.
        humanization = self._active_humanization()

        btn = state.get_toggle_button()
        toggle_pressed = controller.get_button_state(btn) if btn else False
        if toggle_pressed and not ls.toggle_was_pressed:
            state.toggle_enabled()
        ls.toggle_was_pressed = toggle_pressed

        lmb_now = controller.get_button_state("LMB")
        rmb_now = controller.get_button_state("RMB")
        rf_enabled = state.get_rapid_fire_enabled()
        if rf_enabled and not ls.rf_was_enabled:
            # Arming delay prevents the UI toggle click itself from triggering.
            ls.rf_enable_time = now

        rf_btn = state.get_rapid_fire_toggle_button()
        rf_toggle_pressed = controller.get_button_state(rf_btn) if rf_btn else False
        if (
            rf_toggle_pressed
            and not ls.rf_toggle_was_pressed
            and (now - ls.rf_enable_time >= self._rf_arm_delay)
        ):
            ls.rf_toggled_on = not ls.rf_toggled_on
        ls.rf_toggle_was_pressed = rf_toggle_pressed

        if not rf_enabled:
            ls.rf_toggled_on = False
        ls.rf_was_enabled = rf_enabled

        if ls.rf_toggled_on:
            self._rf_active.set()
        else:
            self._rf_active.clear()

        require_rmb = state.get_require_rmb()
        recoil_ok = lmb_now and (not require_rmb or rmb_now)
        if state.get_enabled() and recoil_ok:
            if ls.lmb_hold_start is None:
                ls.lmb_hold_start = now
                self._recoil.reset()
                self._humanizer.reset_movement()
            hold_ms = (now - ls.lmb_hold_start) * 1000.0
            # Sensitivity conversion (disabled by default -> (1.0, 1.0)).
            scale_x, scale_y = state.get_recoil_scale()
            pull_down = state.get_active_value() * scale_y
            horizontal = state.get_horizontal_value() * scale_x
            # Humanization is applied after scaling, disabled -> no RNG work.
            if humanization is not None:
                factor_y, factor_x = self._humanizer.movement_factors(
                    now,
                    humanization.vertical_jitter_pct,
                    humanization.horizontal_jitter_pct,
                    humanization.variation_interval_ms,
                )
                pull_down *= factor_y
                horizontal *= factor_x
            dx, dy = self._recoil.step(
                dt_s=dt,
                pull_down=pull_down,
                horizontal=horizontal,
                hold_ms=hold_ms,
                delay_ms=state.get_horizontal_delay(),
                duration_ms=state.get_horizontal_duration(),
            )
            if dx or dy:
                with self._io_lock:
                    controller.simple_move_mouse(dx, dy)
        else:
            ls.lmb_hold_start = None
            self._recoil.reset()
            self._humanizer.reset_movement()

    def _recoil_loop(self) -> None:
        ls = self.new_loop_state()
        last_tick = self._clock()
        while not self._stop.is_set():
            now = self._clock()
            dt = min(max(now - last_tick, 0.0), MAX_TICK_DT_S)
            last_tick = now

            if not self.controller.is_connected():
                self._rf_active.clear()
                self._recoil.reset()
                ls = self.new_loop_state()
                try:
                    self.controller.connect()
                except Exception:
                    logger.exception("Error connecting to mouse controller")
                if not self.controller.is_connected():
                    self._wait(RECONNECT_INTERVAL_S)
                last_tick = self._clock()
                continue

            try:
                self.process_recoil_tick(now, dt, ls)
            except Exception:
                logger.exception("Error in recoil control loop")

            elapsed = self._clock() - now
            self._wait(max(0.0, self._tick_interval - elapsed))

    # -- rapid fire loop ---------------------------------------------------
    def _rapid_fire_loop(self) -> None:
        next_click = 0.0
        was_active = False
        while not self._stop.is_set():
            if not self._rf_active.is_set() or not self.controller.is_connected():
                was_active = False
                next_click = 0.0
                self._stop.wait(0.005)
                continue

            if not was_active:
                was_active = True
                next_click = 0.0  # click immediately when toggled on

            now = self._clock()
            if now >= next_click:
                try:
                    with self._io_lock:
                        self.controller.click_lmb()
                except Exception:
                    logger.exception("Error during rapid-fire click")
                state = self.state
                base_delay_ms = compute_rapid_fire_delay_ms(
                    state.get_rapid_fire_random_enabled(),
                    state.get_rapid_fire_delay_ms(),
                    state.get_rapid_fire_random_min(),
                    state.get_rapid_fire_random_max(),
                    self._rng,
                )
                # Optional timing humanization layers on top of the existing
                # fixed/random rapid-fire delay without changing it when off.
                delay_ms = self._humanized_rapid_fire_delay(base_delay_ms)
                # Schedule from when the click started so the click's own
                # duration does not stretch the configured delay.
                next_click = now + delay_ms / 1000.0
            else:
                self._wait(min(next_click - now, 0.01))

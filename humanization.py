"""Optional deterministic humanization for recoil movement and rapid-fire timing.

The module is intentionally free of FastAPI and MAKCU imports so it can be
unit-tested offline.  All variation is driven by bounded percentages and a
reproducible integer seed:

* Movement jitter multiplies the scaled recoil pull-down / horizontal values by
  a random factor in ``[1 - pct/100, 1 + pct/100]``.  A new factor is sampled
  at most once per ``variation_interval_ms`` (default 100 ms), so RNG work stays
  tiny even at a 100 Hz control loop.
* Timing jitter adjusts each rapid-fire delay by the same bounded factor after
  the existing fixed/random rapid-fire delay logic has chosen the base delay.
  It never changes the configured delay outside the allowed range.

Movement and timing use separate seeded RNG streams, so toggling rapid fire or
its random range does not perturb recoil variation and repeated runs with the
same seed and settings are byte-for-byte reproducible in tests.
"""
from __future__ import annotations

import random
import threading
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

# ---------------------------------------------------------------------------
# Bounds (single source of truth for validation, UI and docs)
# ---------------------------------------------------------------------------

HUMANIZATION_JITTER_MIN = 0.0
HUMANIZATION_JITTER_MAX = 50.0
HUMANIZATION_INTERVAL_MIN = 20
HUMANIZATION_INTERVAL_MAX = 1000
HUMANIZATION_SEED_MIN = 0
HUMANIZATION_SEED_MAX = 2_147_483_647
HUMANIZATION_DEFAULT_SEED = 1337

HUMANIZATION_DEFAULT_VERTICAL_PCT = 8.0
HUMANIZATION_DEFAULT_HORIZONTAL_PCT = 8.0
HUMANIZATION_DEFAULT_TIMING_PCT = 10.0
HUMANIZATION_DEFAULT_INTERVAL_MS = 100

HUMANIZATION_MODES = ("simple", "advanced")


class HumanizationSettings(BaseModel):
    """Persisted humanization preferences (global, disabled by default)."""

    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)

    enabled: bool = False
    mode: Literal["simple", "advanced"] = "simple"
    vertical_jitter_pct: float = Field(
        default=HUMANIZATION_DEFAULT_VERTICAL_PCT,
        ge=HUMANIZATION_JITTER_MIN,
        le=HUMANIZATION_JITTER_MAX,
    )
    horizontal_jitter_pct: float = Field(
        default=HUMANIZATION_DEFAULT_HORIZONTAL_PCT,
        ge=HUMANIZATION_JITTER_MIN,
        le=HUMANIZATION_JITTER_MAX,
    )
    timing_jitter_pct: float = Field(
        default=HUMANIZATION_DEFAULT_TIMING_PCT,
        ge=HUMANIZATION_JITTER_MIN,
        le=HUMANIZATION_JITTER_MAX,
    )
    variation_interval_ms: int = Field(
        default=HUMANIZATION_DEFAULT_INTERVAL_MS,
        ge=HUMANIZATION_INTERVAL_MIN,
        le=HUMANIZATION_INTERVAL_MAX,
    )
    seed: int = Field(
        default=HUMANIZATION_DEFAULT_SEED,
        ge=HUMANIZATION_SEED_MIN,
        le=HUMANIZATION_SEED_MAX,
    )

    @classmethod
    def from_partial(cls, raw) -> "HumanizationSettings":
        """Build settings from a partial/corrupt dict, falling back per field.

        A missing object (e.g. settings written by v1.3.0 before Humanization
        existed) or a non-dict yields defaults with Humanization disabled.
        """
        base = cls()
        if not isinstance(raw, dict):
            return base
        data = base.model_dump()
        for name in cls.model_fields:
            if name not in raw:
                continue
            try:
                validated = cls.model_validate({name: raw[name]})
                data[name] = getattr(validated, name)
            except ValidationError:
                pass
        return cls(**data)


@dataclass(frozen=True)
class HumanizationRuntime:
    """Lightweight snapshot for the control loops (no deep copies per tick)."""

    seed: int
    vertical_jitter_pct: float
    horizontal_jitter_pct: float
    timing_jitter_pct: float
    variation_interval_ms: int


class Humanizer:
    """Deterministic, bounded variation generator with cached movement factors.

    Thread-safe because the recoil loop reads movement factors while the
    rapid-fire loop draws timing values; the two streams are independent.
    """

    def __init__(self, seed: int = HUMANIZATION_DEFAULT_SEED):
        self._lock = threading.Lock()
        self._seed: int | None = None
        self._active = False
        self._movement_rng = random.Random()
        self._timing_rng = random.Random()
        self._move_factors = (1.0, 1.0)
        self._last_sample_s: float | None = None
        self.configure(seed, force=True)

    def configure(self, seed: int, *, force: bool = False) -> None:
        """Reseed both streams when the seed changes (or a fresh run starts)."""
        with self._lock:
            self._configure_locked(int(seed), force=force)

    def _configure_locked(self, seed: int, *, force: bool = False) -> None:
        if not force and seed == self._seed:
            return
        self._seed = seed
        # Distinct string seeds give independent, stable streams.  String seeds
        # use Python's version-2 seeding algorithm, so values are reproducible.
        self._movement_rng.seed(f"{seed}:movement")
        self._timing_rng.seed(f"{seed}:timing")
        self._move_factors = (1.0, 1.0)
        self._last_sample_s = None

    def sync(self, enabled: bool, seed: int) -> bool:
        """Update active state/seed and return whether humanization is active.

        Enabling (or changing the seed while enabled) starts from a clean
        deterministic sequence so tests and offline runs reproduce exactly.
        """
        with self._lock:
            if not enabled:
                if self._active:
                    self._active = False
                    self._move_factors = (1.0, 1.0)
                    self._last_sample_s = None
                return False
            if not self._active:
                self._active = True
                self._configure_locked(int(seed), force=True)
            else:
                self._configure_locked(int(seed), force=False)
            return True

    def reset_movement(self) -> None:
        """Forget cached movement factors (called at the start/end of a hold)."""
        with self._lock:
            self._move_factors = (1.0, 1.0)
            self._last_sample_s = None

    def movement_factors(
        self,
        now_s: float,
        vertical_pct: float,
        horizontal_pct: float,
        interval_ms: int,
    ) -> tuple[float, float]:
        """Return cached ``(vertical_factor, horizontal_factor)`` for ``now_s``.

        Factors are resampled only when the variation interval has elapsed,
        keeping CPU/RNG work negligible.  ``pct == 0`` yields exactly 1.0.
        """
        v_pct = max(0.0, min(HUMANIZATION_JITTER_MAX, float(vertical_pct)))
        h_pct = max(0.0, min(HUMANIZATION_JITTER_MAX, float(horizontal_pct)))
        interval_s = (
            max(HUMANIZATION_INTERVAL_MIN, min(HUMANIZATION_INTERVAL_MAX, int(interval_ms)))
            / 1000.0
        )
        with self._lock:
            now = float(now_s)
            if (
                self._last_sample_s is None
                or now < self._last_sample_s
                or now - self._last_sample_s >= interval_s
            ):
                v_factor = (
                    1.0 + self._movement_rng.uniform(-v_pct, v_pct) / 100.0
                    if v_pct > 0
                    else 1.0
                )
                h_factor = (
                    1.0 + self._movement_rng.uniform(-h_pct, h_pct) / 100.0
                    if h_pct > 0
                    else 1.0
                )
                self._move_factors = (v_factor, h_factor)
                self._last_sample_s = now
            return self._move_factors

    def timing_delay_ms(
        self,
        base_delay_ms: int,
        timing_pct: float,
        *,
        min_ms: int = 1,
        max_ms: int = 5000,
    ) -> int:
        """Apply bounded timing jitter to a chosen rapid-fire delay."""
        base = int(max(min_ms, min(max_ms, int(base_delay_ms))))
        pct = max(0.0, min(HUMANIZATION_JITTER_MAX, float(timing_pct)))
        if pct <= 0:
            return base
        with self._lock:
            factor = 1.0 + self._timing_rng.uniform(-pct, pct) / 100.0
        varied = int(round(base * factor))
        return int(max(min_ms, min(max_ms, varied)))


def humanization_meta() -> dict:
    """Metadata for the frontend (bounds, defaults, mode list)."""
    return {
        "defaults": HumanizationSettings().model_dump(),
        "modes": list(HUMANIZATION_MODES),
        "limits": {
            "jitter_pct": {
                "min": HUMANIZATION_JITTER_MIN,
                "max": HUMANIZATION_JITTER_MAX,
            },
            "variation_interval_ms": {
                "min": HUMANIZATION_INTERVAL_MIN,
                "max": HUMANIZATION_INTERVAL_MAX,
            },
            "seed": {
                "min": HUMANIZATION_SEED_MIN,
                "max": HUMANIZATION_SEED_MAX,
            },
        },
        "description": (
            "Optional human-like variation applied to recoil movement and "
            "rapid-fire delay. Disabled by default; persisted in settings."
        ),
    }

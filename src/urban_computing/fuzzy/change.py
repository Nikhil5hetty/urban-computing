"""Fuzzy "missed" for one change, between the official minimum and the planned time (D-045).

Pure NumPy (no pandas, no I/O). One membership for the study (H21c, H22c) and the app's
Exact trip, so both judge a change the same way (docs/methods.md §5.6).

For one change day at a hub:

- c = actual change time (minutes) = planned change time + departure delay - arrival delay
  of the two trains; -inf if a train of the change did not run;
- T = official minimum transfer time of the train pair (HRDF, D-033: T_pair);
- P = planned change time (timetable);
- r = c - T (minutes left above the official minimum), b = P - T (the timetable's spare).

The crisp official rule says the change is made iff c >= T (`crisp_missed`). The fuzzy word
`missed` keeps that rule's side of a day almost everywhere and grades it, with two anchors
from the timetable: the passenger's real need lies somewhere between T (a station or line
standard, D-038) and P (what the timetable planned for this change, D-039)::

    mu = 1                          r <= -F            (F = full_short_min, 3 min short of T)
    mu = 1 -> h, linear             -F < r <= -g       (g = grace_min, 1 min)
    mu = h -> 0, linear             -g < r <  b - g    (part of the planned spare lost)
    mu = 0                          r >= max(b - g, -g)
    with h = knee * clip(b / g, 0, 1)   (knee = 0.5)

So a day is fully missed only from F minutes short of the official minimum; losing part of
the planned spare above T - g is at most `knee` (tight, never missed); keeping the planned
time up to g minutes is not missed. With no spare (P = T) the word equals the grace word of
D-038 (1 at 3 min short, 0 at 1 min short). The word is monotone non-increasing in c and
continuous in c and b.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ChangeMissed:
    """Membership of "missed" for a change: `mu(change_min, required_min, planned_min)`.

    Parameters (minutes, config/vocabulary.yaml `change_missed`): `full_short_min` F > g,
    `grace_min` g > 0, `knee` h_max in [0, 1]. Raises ValueError otherwise.
    """

    full_short_min: float = 3.0
    grace_min: float = 1.0
    knee: float = 0.5

    def __post_init__(self) -> None:
        f, g, k = float(self.full_short_min), float(self.grace_min), float(self.knee)
        if any(math.isnan(v) for v in (f, g, k)):
            raise ValueError(f"change_missed parameters must not be NaN: {(f, g, k)}")
        if not (g > 0 and f > g and 0.0 <= k <= 1.0):
            raise ValueError(f"change_missed needs full_short > grace > 0 and 0 <= knee <= 1, "
                             f"got full_short={f}, grace={g}, knee={k}")  # fmt: skip

    def knee_value(self, spare_min: np.ndarray) -> np.ndarray:
        """h(b) = knee * clip(b / grace, 0, 1): membership at r = -grace."""
        b = np.asarray(spare_min, dtype=np.float64)
        return float(self.knee) * np.clip(b / float(self.grace_min), 0.0, 1.0)

    def __call__(
        self,
        change_min: np.ndarray,
        required_min: np.ndarray | float,
        planned_min: np.ndarray | float,
    ) -> np.ndarray:
        """Degrees in [0, 1] (float64, broadcast shape) that the change was missed.

        Inputs in minutes: actual change time c (-inf = a train did not run, fully missed),
        official minimum T, planned change time P. NaN in any input gives NaN.
        """
        c = np.asarray(change_min, dtype=np.float64)
        t = np.asarray(required_min, dtype=np.float64)
        p = np.asarray(planned_min, dtype=np.float64)
        c, t, p = np.broadcast_arrays(c, t, p)
        f, g = float(self.full_short_min), float(self.grace_min)
        b = p - t
        h = self.knee_value(b)
        with np.errstate(invalid="ignore", divide="ignore"):
            r = c - t
            short = 1.0 - (1.0 - h) * (r + f) / (f - g)  # -F < r <= -g
            lost = np.where(b > 0, h * (b - g - r) / np.where(b > 0, b, 1.0), 0.0)
        out = np.zeros(c.shape, dtype=np.float64)
        out = np.where((r > -g) & (r < b - g), lost, out)
        out = np.where((r > -f) & (r <= -g), short, out)
        out = np.where(r <= -f, 1.0, out)
        out = np.clip(out, 0.0, 1.0)
        nan = np.isnan(c) | np.isnan(t) | np.isnan(p)
        return np.where(nan, np.nan, out)


def crisp_missed(change_min: np.ndarray, required_min: np.ndarray | float) -> np.ndarray:
    """Crisp official rule: 1.0 if c < T (short of the official minimum), else 0.0; NaN in
    gives NaN. -inf (a train did not run) is missed."""
    c = np.asarray(change_min, dtype=np.float64)
    t = np.asarray(required_min, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        out = (c < t).astype(np.float64)
    return np.where(np.isnan(c) | np.isnan(t), np.nan, out)

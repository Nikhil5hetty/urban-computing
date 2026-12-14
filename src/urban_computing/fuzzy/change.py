"""Fuzzy "missed" for one change: the official rule, softened around the official minimum (D-045).

Pure NumPy (no pandas, no I/O). One membership for the study (H21c, H22c) and the app's
Exact trip, so both judge a change the same way (docs/methods.md §5.8).

For one change day at a hub:

- c = actual change time (minutes) = actual departure of the connecting train - actual
  arrival of the feeder (= planned change time + departure delay - arrival delay); -inf if a
  train of the change did not run;
- T = official minimum transfer time of the train pair (HRDF, D-033: T_pair).

The crisp official rule says the change is missed iff c < T (`crisp_missed`). The fuzzy word
`missed` is the same rule with a soft edge of half-width w (`width_min`, 1 min) centred on T::

    mu = 1                        c <= T - w
    mu = (T + w - c) / (2 w)      T - w < c < T + w
    mu = 0                        c >= T + w

Properties: the crisp rule is exactly the cut mu > 0.5 (c < T); mu(T) = 0.5; the soft edge
is symmetric around T, so the fuzzy view is neither more lenient nor more cautious than the
crisp one by construction; monotone non-increasing and continuous in c. Reading: if a
passenger's real need is spread evenly over [T - w, T + w], mu(c) is the share of passengers
who could not make a change of c minutes. The planned change time plays no part in "missed"
(it only describes the timetable's spare, P - T, used to group H22c and in the app's text).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ChangeMissed:
    """Membership of "missed" for a change: `mu(change_min, required_min)`.

    Parameter (minutes, config/vocabulary.yaml `change_missed.width_minutes`): `width_min`
    w > 0, the half-width of the soft edge around the official minimum. Raises ValueError
    otherwise.
    """

    width_min: float = 1.0

    def __post_init__(self) -> None:
        w = float(self.width_min)
        if math.isnan(w) or not w > 0 or math.isinf(w):
            raise ValueError(f"change_missed needs a finite width > 0, got width={w}")

    def fully_missed_below(self, required_min: float) -> float:
        """c at or below which the change is fully missed: T - w (minutes)."""
        return float(required_min) - float(self.width_min)

    def not_missed_from(self, required_min: float) -> float:
        """c from which the change is not missed at all: T + w (minutes)."""
        return float(required_min) + float(self.width_min)

    def __call__(
        self,
        change_min: np.ndarray | float,
        required_min: np.ndarray | float,
        planned_min: np.ndarray | float | None = None,
    ) -> np.ndarray:
        """Degrees in [0, 1] (float64, broadcast shape) that the change was missed.

        Inputs in minutes: actual change time c (-inf = a train did not run, fully missed)
        and official minimum T. `planned_min` is accepted and ignored (the planned time is
        not part of the rule, D-045). NaN in c or T gives NaN.
        """
        c = np.asarray(change_min, dtype=np.float64)
        t = np.asarray(required_min, dtype=np.float64)
        c, t = np.broadcast_arrays(c, t)
        w = float(self.width_min)
        with np.errstate(invalid="ignore"):
            out = np.clip((t + w - c) / (2.0 * w), 0.0, 1.0)
        out = np.where(np.isneginf(c) & ~np.isnan(t), 1.0, out)
        return np.where(np.isnan(c) | np.isnan(t), np.nan, out)


def crisp_missed(change_min: np.ndarray, required_min: np.ndarray | float) -> np.ndarray:
    """Crisp official rule: 1.0 if c < T (short of the official minimum), else 0.0; NaN in
    gives NaN. -inf (a train did not run) is missed."""
    c = np.asarray(change_min, dtype=np.float64)
    t = np.asarray(required_min, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        out = (c < t).astype(np.float64)
    return np.where(np.isnan(c) | np.isnan(t), np.nan, out)

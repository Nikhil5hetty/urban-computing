"""Deterministic answer-test data at Olten: two lines, two weekdays, two time bands."""

from __future__ import annotations

import pandas as pd

from tests import factories


def tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(arrivals, connections) at Olten: two lines over two weekdays and two bands."""
    arrivals, connections = [], []
    pattern = [0.0, 0.5, 1.0, 2.0, 4.0, 0.0, 3.5, 7.0, 0.0, 1.5]
    for line, shift in (("IC1", 0.0), ("S3", 2.0)):
        for day in (factories.DEFAULT_DAY, factories.DEFAULT_DAY.replace(day=6)):
            for band, start in (("morning_peak", "06:00"), ("midday", "10:00")):
                delays = [d + shift for d in pattern * 3]
                arrivals.append(
                    factories.arrivals(
                        delays,
                        start=start,
                        every_min=5,
                        line=line,
                        time_band=band,
                        operating_day=day,
                    ).assign(  # fmt: skip
                        journey_id=lambda f, d=day, b=band, ln=line: [
                            f"{ln}-{d}-{b}-{i}" for i in range(len(f))
                        ]
                    )  # fmt: skip
                )
                connections.append(
                    factories.connections(
                        [4.0 - x for x in pattern * 3],
                        arr_line=line,
                        time_band=band,
                        operating_day=day,
                    )  # fmt: skip
                )
    return pd.concat(arrivals, ignore_index=True), pd.concat(connections, ignore_index=True)


def questions() -> list:
    q = factories.sample_question
    out = []
    for line in ("IC1", "S3"):
        for band in ("morning_peak", "midday"):
            for margin in (3.0, 5.0, 8.0):
                out.append(q(arr_line=line, dep_line=None, time_band=band, weekday_group="all",
                             margin_min=margin))  # fmt: skip
    out.append(q(arr_line="IC1", dep_line=None, time_band="morning_peak", weekday_group="monday"))
    return out

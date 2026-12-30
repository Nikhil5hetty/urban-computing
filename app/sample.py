"""The synthetic data set of `--sample`: trips with a change at Olten that run every day.

Built in memory at start-up: `stop_events` gives the stop events of the study period in the
STOP_EVENTS schema, and `app.data.load` passes them to the functions that build the arrivals
and connections tables from real data. No value is a measurement. The stations Musterdorf and
Beispielstadt, the operator TEST and all trains are invented; only the hubs and their official
default transfer times are real. The evaluation does not use this data: invariants, regression
snapshot and `make reproduce-sample` run on tests/fixtures/ist_sample.

From Musterdorf to Beispielstadt, searched from 07:00:
- 07:05, change 12 min: the first train is hardly late (safe);
- 08:05, change 7 min: often close to the minimum, rarely below it (at risk; the crisp rule
  says safe);
- 09:05, change 6 min: the first train is late on two days in five (risky), the second train
  is cancelled on two days, plan B is the S3 at 09:34;
- 10:05, direct train; 11:05, a train that has run on five days only (no verdict).
In the afternoon two in three runs of the R5 are late, which the network-wide sentence hides.
"""

from __future__ import annotations

from datetime import date, time, timedelta
from random import Random

import pandas as pd

from urban_computing.data.schemas import STOP_EVENTS, TZ
from urban_computing.data.track_schema import HUB_TRACKS

OLTEN = ("Olten", "8500218", "ch:1:sloid:218")
ORIGIN = ("Musterdorf", "8599001", "ch:1:sloid:99001")
DESTINATION = ("Beispielstadt", "8599002", "ch:1:sloid:99002")
EXAMPLE = {"from": ORIGIN[0], "to": DESTINATION[0], "time": time(7, 0)}  # prefilled search
OTHER_HUBS = (("Zürich HB", "8503000", "ch:1:sloid:3000"), ("Bern", "8507000", "ch:1:sloid:7000"))
COORDS = {"8599001": (7.70, 47.22), "8500218": (7.9077, 47.3519), "8599002": (7.75, 47.48)}

# Arrival delays (min) at Olten by day, repeated over the weekdays and over the weekend days.
HARDLY_LATE = (0.3, 1.0, 0.2, 2.5, 0.4, 0.3, 3.5, 0.6)
CLOSE = (0.3, 0.5, 1.75, 0.2, 0.4, 1.75, 0.3, 0.5, 1.75, 0.2, 1.75, 0.4, 4.0, 0.3, 0.2)
OFTEN_LATE = (0.3, 3.6, 0.2, 4.5, 0.4)
TWO_IN_THREE = (0.3, 4.5, 4.5)
ON_TIME = (0.2, 0.4, 0.3)
JITTER_MIN = 0.15
MIN_TRANSFER = {"Zürich HB": 7.0, "Bern": 6.0, "Olten": 5.0}  # official stop defaults (HRDF)
CANCELLED_DAYS = (date(2026, 11, 18), date(2026, 11, 21))  # the IR2 at 09:26
FEW_DAYS = tuple(date(2026, 12, d) for d in (7, 8, 9, 10, 11))  # the RE9

# line, train number, delays, [(stop, planned arrival, planned departure)]
TRAINS = [
    ("RE1", 9107, HARDLY_LATE, [(ORIGIN, "07:05", "07:05"), (OLTEN, "07:20", None)]),
    ("RE1", 9108, CLOSE, [(ORIGIN, "08:05", "08:05"), (OLTEN, "08:20", None)]),
    ("RE1", 9109, OFTEN_LATE, [(ORIGIN, "09:05", "09:05"), (OLTEN, "09:20", None)]),
    ("RE1", 9110, ON_TIME, [(ORIGIN, "10:05", "10:05"), (OLTEN, "10:20", "10:23"),
                            (DESTINATION, "10:50", None)]),
    ("RE9", 9911, ON_TIME, [(ORIGIN, "11:05", "11:05"), (OLTEN, "11:20", None)]),
    ("IR2", 9207, ON_TIME, [(OLTEN, None, "07:32"), (DESTINATION, "07:55", None)]),
    ("IR2", 9208, ON_TIME, [(OLTEN, None, "08:27"), (DESTINATION, "08:50", None)]),
    ("IR2", 9209, ON_TIME, [(OLTEN, None, "09:26"), (DESTINATION, "09:49", None)]),
    ("IR2", 9211, ON_TIME, [(OLTEN, None, "11:30"), (DESTINATION, "11:53", None)]),
    ("S3", 9309, ON_TIME, [(OLTEN, None, "09:34"), (DESTINATION, "10:04", None)]),
    *(("R5", 9500 + h, TWO_IN_THREE, [(ORIGIN, f"{h}:40", f"{h}:40"), (OLTEN, f"{h}:55", f"{h}:57"),
                                     (DESTINATION, f"{h + 1}:25", None)]) for h in range(13, 17)),
    *(("S8", 9800 + h, ON_TIME, [(DESTINATION, f"{h:02}:01", f"{h:02}:02"),
                                 (OLTEN, f"{h:02}:30", f"{h:02}:31"),
                                 (ORIGIN, f"{h:02}:46", None)]) for h in range(6, 21)),
]  # fmt: skip
TRACKS = {9107: "4", 9108: "4", 9109: "4", 9911: "4", 9207: "10", 9208: "10", 9209: "10",
          9211: "10", 9309: "7"}  # planned tracks at Olten, invented  # fmt: skip


def _minutes(hhmm: str | None) -> float | None:
    return None if hhmm is None else 60.0 * int(hhmm[:2]) + int(hhmm[3:])


def _journey(number: int) -> str:
    return f"ch:1:sjyid:999999:{number}-001"


def _days(period: dict) -> list[date]:
    start, end = (date.fromisoformat(str(period[k])) for k in ("start", "end"))
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def _runs(number: int, day: date) -> bool:
    return number != 9911 or day in FEW_DAYS


def stop_events(period: dict, seed: int) -> pd.DataFrame:
    """STOP_EVENTS of every train on every day of `period` (start, end); same input, same
    rows."""
    random = Random(seed)
    seen = {False: 0, True: 0}  # weekdays and weekend days so far
    rows = []
    for day in _days(period):
        weekend = day.weekday() >= 5
        index = seen[weekend]
        seen[weekend] += 1
        for line, number, delays, calls in TRAINS:
            if not _runs(number, day):
                continue
            # neighbouring runs of the R5 start at another place of the pattern
            delay = delays[(index + (number if line == "R5" else 0)) % len(delays)]
            cancelled = number == 9209 and day in CANCELLED_DAYS
            for position, ((name, stop_id, sloid), arrival, departure) in enumerate(calls):
                late = delay if position else min(delay, 0.5)  # delays build up on the way
                row = {"operating_day": day, "journey_id": _journey(number),
                       "operator_id": "85:TEST", "operator_abbr": "TEST", "product": "Zug",
                       "line": line, "transport_text": line.rstrip("0123456789"),
                       "additional_trip": False, "cancelled": cancelled, "stop_id": stop_id,
                       "sloid": sloid, "stop_name": name, "pass_through": False,
                       "source_file": "app/sample.py", "source_row": len(rows)}  # fmt: skip
                for side, hhmm in (("arrival", arrival), ("departure", departure)):
                    measured = hhmm is not None and not cancelled
                    at = None if hhmm is None else pd.Timestamp(f"{day} {hhmm}")
                    minutes = max(0.0, late + random.uniform(-JITTER_MIN, JITTER_MIN))
                    row[f"planned_{side}"] = at
                    row[f"actual_{side}"] = at + timedelta(minutes=minutes) if measured else None
                    row[f"{side}_status"] = "REAL" if measured else "FORECAST"
                rows.append(row)
    frame = pd.DataFrame(rows)[list(STOP_EVENTS)]
    for column in (c for c, kind in STOP_EVENTS.items() if kind == "timestamp"):
        frame[column] = pd.to_datetime(frame[column]).dt.round("s").dt.tz_localize(TZ)
    return frame


def service_points() -> pd.DataFrame:
    """The three stations of the trips and the other two hubs, in the
    columns of the service-point list."""
    rows = [(name, "CH", number, sloid, "", *COORDS.get(number, (None, None)))
            for name, number, sloid in (ORIGIN, DESTINATION, OLTEN, *OTHER_HUBS)]  # fmt: skip
    columns = ("designationOfficial", "isoCountryCode", "number", "sloid", "cantonAbbreviation",
               "wgs84East", "wgs84North")  # fmt: skip
    return pd.DataFrame(rows, columns=columns)


def transfer_times() -> dict:
    """The stop defaults in the shape of transfer_times.json, no line or train-pair rules."""
    rules = {"umsteigl": [], "umsteigv": [], "umsteigz": []}
    return {
        "hubs": {
            hub: {"name": hub, "umsteigb": {"ic_ic": t, "other": t}, **rules}
            for hub, t in MIN_TRANSFER.items()
        }
    }


def hub_tables(period: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(hub_trips, hub_tracks) at Olten, one row per train and day: the trips the timetable
    runs (columns of hrdf_hub_trips.parquet) and their planned tracks (HUB_TRACKS)."""
    trips, tracks = [], []
    for _, number, _, calls in TRAINS:
        arrival, departure = next(c[1:] for c in calls if c[0] == OLTEN)
        for day in _days(period):
            if not _runs(number, day):
                continue
            shared = {"hub": OLTEN[0], "operating_day": day, "trip_no": str(number),
                      "admin": "TEST"}  # fmt: skip
            trips.append({**shared, "sjyid": _journey(number), "arr_min": _minutes(arrival),
                          "dep_min": _minutes(departure)})  # fmt: skip
            if number in TRACKS:
                tracks.append({**shared, "journey_id": _journey(number), "track": TRACKS[number],
                               "hrdf_time": (arrival or departure).replace(":", "")})  # fmt: skip
    return pd.DataFrame(trips), pd.DataFrame(tracks).reindex(columns=list(HUB_TRACKS))

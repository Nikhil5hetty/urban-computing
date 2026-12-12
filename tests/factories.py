"""Builders for tiny, schema-correct tables and contract objects.

Use these to test a ticket BEFORE its upstream producer ticket is merged (soft
dependencies). They follow urban_computing.data.schemas exactly; tests/test_interfaces.py
checks that.

    from tests.factories import arrivals, connections, stop_events, sample_answer
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from urban_computing.data import schemas

TZ = schemas.TZ
DEFAULT_DAY = date(2026, 10, 5)  # a Monday, first half


def ts(day: date, hhmm: str, seconds: int = 0) -> pd.Timestamp:
    """Local Europe/Zurich timestamp."""
    h, m = map(int, hhmm.split(":"))
    return pd.Timestamp(datetime(day.year, day.month, day.day, h, m, seconds), tz=TZ)


def _coerce(df: pd.DataFrame, schema: dict[str, str]) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for col, kind in schema.items():
        s = df[col]
        if kind == "timestamp":
            t = pd.to_datetime(s)
            out[col] = t.dt.tz_localize(TZ) if t.dt.tz is None else t.dt.tz_convert(TZ)
        elif kind == "float":
            out[col] = s.astype("float64")
        elif kind == "int":
            out[col] = s.astype("int64")
        elif kind == "bool":
            out[col] = s.astype(bool)
        elif kind == "date":
            out[col] = s
        else:
            out[col] = s.astype(object)
    return out


PREREGISTERED_PERIOD = {"start": date(2026, 10, 1), "end": date(2026, 10, 28)}  # D-005
PREREGISTERED_HALVES = {"first": [date(2026, 10, 1), date(2026, 10, 14)],
                        "second": [date(2026, 10, 15), date(2026, 10, 28)]}  # fmt: skip


def preregistered_period(config: dict) -> dict:
    """A copy of `config` on the pre-registered 1-28 Oct 2026 (D-005) instead of the study's
    13 weeks (D-041): for tests whose rows sit just outside October to test the period
    filter, or that compare with texts recorded on October."""
    out = copy.deepcopy(config)
    out["data"]["period"] = dict(PREREGISTERED_PERIOD)
    out["data"]["halves"] = {k: list(v) for k, v in PREREGISTERED_HALVES.items()}
    return out


def _half(day: date) -> str:
    return "first" if day.day <= 14 else "second"


def stop_events(rows: Sequence[dict]) -> pd.DataFrame:
    """STOP_EVENTS frame; each row dict overrides defaults (planned/actual times optional)."""
    base = {
        "operating_day": DEFAULT_DAY,
        "journey_id": "J1",
        "operator_id": "85:11",
        "operator_abbr": "SBB",
        "product": "Zug",
        "line": "IC1",
        "transport_text": "IC",
        "additional_trip": False,
        "cancelled": False,
        "stop_id": "8500218",
        "sloid": "ch:1:sloid:218",
        "stop_name": "Olten",
        "planned_arrival": pd.NaT,
        "actual_arrival": pd.NaT,
        "arrival_status": "REAL",
        "planned_departure": pd.NaT,
        "actual_departure": pd.NaT,
        "departure_status": "REAL",
        "pass_through": False,
        "source_file": "synthetic.csv",
        "source_row": 0,
    }
    recs = []
    for i, r in enumerate(rows):
        rec = {**base, "source_row": i, **r}
        recs.append(rec)
    df = pd.DataFrame(recs, columns=list(schemas.STOP_EVENTS))
    return _coerce(df, schemas.STOP_EVENTS)


def arrivals(
    delays: Sequence[float | None], *, start: str = "07:00", every_min: int = 30, **overrides
) -> pd.DataFrame:
    """ARRIVALS frame with one row per delay (None = cancelled). Overrides apply to all rows."""
    day = overrides.pop("operating_day", DEFAULT_DAY)
    first = ts(day, start)
    recs = []
    for i, d in enumerate(delays):
        planned = first + timedelta(minutes=every_min * i)
        cancelled = d is None
        recs.append(
            {
                "operating_day": day,
                "journey_id": f"J{i}",
                "operator_abbr": "SBB",
                "product": "IC",
                "line": "IC1",
                "stop_id": "8500218",
                "stop_name": "Olten",
                "canton": "SO",
                "planned_arrival": planned,
                "actual_arrival": pd.NaT if cancelled else planned + timedelta(minutes=float(d)),
                "delay_min": np.nan if cancelled else float(d),
                "cancelled": cancelled,
                "time_band": "morning_peak",
                "weekday": day.weekday(),
                "half": _half(day),
                **overrides,
            }
        )
    df = pd.DataFrame(recs, columns=list(schemas.ARRIVALS))
    return _coerce(df, schemas.ARRIVALS)


def connections(
    actual_gaps: Sequence[float | None], *, planned_gap_min: float = 4.0, **overrides
) -> pd.DataFrame:
    """CONNECTIONS frame; actual gap None = departing train cancelled."""
    day = overrides.pop("operating_day", DEFAULT_DAY)
    recs = []
    for i, g in enumerate(actual_gaps):
        cancelled = g is None
        gap = np.nan if cancelled else float(g)
        recs.append(
            {
                "hub": "Olten",
                "operating_day": day,
                "arr_journey_id": f"A{i}",
                "dep_journey_id": f"B{i}",
                "arr_product": "IC",
                "dep_product": "IR",
                "arr_line": "IC1",
                "dep_line": "IR16",
                "planned_gap_min": planned_gap_min,
                "actual_gap_min": gap,
                "arr_delay_min": np.nan if cancelled else max(0.0, planned_gap_min - gap),
                "dep_delay_min": np.nan if cancelled else 0.0,
                "b_cancelled": cancelled,
                "time_band": "morning_peak",
                "weekday": day.weekday(),
                "half": _half(day),
                **overrides,
            }
        )
    df = pd.DataFrame(recs, columns=list(schemas.CONNECTIONS))
    return _coerce(df, schemas.CONNECTIONS)


def sample_question(**overrides):
    from urban_computing.assistant.contract import Question

    base = {
        "hub": "Olten",
        "arr_line": "IC1",
        "dep_line": "IR16",
        "time_band": "morning_peak",
        "weekday_group": "monday",
        "margin_min": 4.0,
        "question_id": "q-test-1",
    }
    return Question(**{**base, **overrides})


def sample_answer(decision: str = "at_risk", **overrides):
    """A plausible Answer for UI / LLM / evaluation tests (numbers are made up)."""
    from urban_computing.assistant.contract import Answer, Explanation, Provenance

    base = {
        "question": sample_question(),
        "decision": decision,
        "p_miss": 0.18,
        "explanations": [
            Explanation(
                sentence="Few of your connections at Olten are missed.",
                quantifier="few",
                summarizer="connection_slack_minutes:missed",
                restriction="hub=Olten&weekday_group=monday",
                truth=0.74,
                coverage=0.9,
                quality=0.67,
                n=38,
            )
        ],
        "crisp_decision": "safe",
        "crisp_sentences": ["Most IC1 arrivals at Olten are punctual."],
        "provenance": Provenance(period="2026-10-01..2026-10-28", config_hash="test"),
    }
    return Answer(**{**base, **overrides})


def assert_schema(df: pd.DataFrame, schema: dict[str, str]) -> None:
    """Assert exact column set/order and dtype families of a frame."""
    assert list(df.columns) == list(schema), (list(df.columns), list(schema))
    for col, kind in schema.items():
        dt = df[col].dtype
        if kind == "timestamp":
            assert isinstance(dt, pd.DatetimeTZDtype), (col, dt)
        elif kind == "float":
            assert pd.api.types.is_float_dtype(dt), (col, dt)
        elif kind == "int":
            assert pd.api.types.is_integer_dtype(dt), (col, dt)
        elif kind == "bool":
            assert pd.api.types.is_bool_dtype(dt), (col, dt)


# ---------------------------------------------------------------------------- exact trip
# UC-085 (D-035): a tiny synthetic multi-stop scenario for the "Exact trip" feature.
# Bern Bümpliz Nord -> (S52) Bern -> (IC1 or IR16) Zürich HB. Journey ids, train numbers,
# times, tracks, the small stops' ids and the administration code are synthetic. Bern's
# stop default of 6 min is the official UMSTEIGB value (D-033); with it the S52 -> IC1 pair
# (planned gap 5 min) is NOT offered and the S52 -> IR16 pair (10 min) is offered.

TRIP_DAYS = (
    date(2026, 10, 5),  # Mon: normal
    date(2026, 10, 6),  # Tue: normal (feeder +0.5 min)
    date(2026, 10, 7),  # Wed: late feeder (S52 +4 min at Bern) -> IC1 missed, IR16 caught
    date(2026, 10, 8),  # Thu: IR16 not planned (in Ist-Daten as cancelled, not in HRDF)
    date(2026, 10, 9),  # Fri: feeder +1 min, IC1 6 min late at Zürich HB, IC1 on track 8
    date(2026, 10, 10),  # Sat: outside the weekday group "weekday"
    date(2026, 10, 12),  # Mon: IR16 timetable change (Zürich HB 09:09 instead of 08:54)
)
TRIP_TUE, TRIP_WED, TRIP_THU, TRIP_FRI = TRIP_DAYS[1], TRIP_DAYS[2], TRIP_DAYS[3], TRIP_DAYS[4]
TRIP_SAT, TRIP_CHANGED = TRIP_DAYS[5], TRIP_DAYS[6]
TRIP_JOURNEYS = {
    "S52": "ch:1:sjyid:900001:15201-001",
    "IC1": "ch:1:sjyid:900002:701-001",
    "IR16": "ch:1:sjyid:900003:2001-001",
}
TRIP_TRAIN_NO = {"S52": "15201", "IC1": "701", "IR16": "2001"}
TRIP_STOPS = {  # name -> (stop_id, canton); hub ids as in the service points, others synthetic
    "Riedbach": ("8599901", "BE"),
    "Bern Bümpliz Nord": ("8599902", "BE"),
    "Bern": ("8507000", "BE"),
    "Zürich HB": ("8503000", "ZH"),
}
TRIP_MIN_TRANSFER_BERN = 6.0  # UMSTEIGB Bern (D-033)
TRIP_DEP_AT_BERN = {"IC1": "07:34", "IR16": "07:39"}  # planned departures from Bern
TRIP_FEEDER_DELAY = {TRIP_TUE: 0.5, TRIP_WED: 4.0, TRIP_FRI: 1.0}  # S52 at Bern, else 0
TRIP_ZH_DELAY = {  # arrival delay at Zürich HB, minutes (else 0)
    "IC1": {TRIP_DAYS[0]: 1.0, TRIP_WED: 2.0, TRIP_FRI: 6.0},
    "IR16": {TRIP_TUE: 1.0, TRIP_WED: 3.0, TRIP_CHANGED: 0.5},
}


def _trip_runs(day: date) -> dict[str, list[tuple[str, str]]]:
    """Planned calls (stop, HH:MM arrival) per train on `day`."""
    ir16_zh = "09:09" if day == TRIP_CHANGED else "08:54"
    return {
        "S52": [("Riedbach", "07:14"), ("Bern Bümpliz Nord", "07:20"), ("Bern", "07:29")],
        "IC1": [("Bern", "07:32"), ("Zürich HB", "08:28")],
        "IR16": [("Bern", "07:37"), ("Zürich HB", ir16_zh)],
    }


def _trip_delay(line: str, stop: str, day: date) -> float:
    if line == "S52":
        return TRIP_FEEDER_DELAY.get(day, 0.0)
    return TRIP_ZH_DELAY[line].get(day, 0.0) if stop == "Zürich HB" else 0.0


def trip_arrivals() -> pd.DataFrame:
    """ARRIVALS frame of the exact-trip scenario: every call of S52, IC1, IR16 on TRIP_DAYS;
    the IR16 on TRIP_THU is present but cancelled (like a planned cancellation in Ist-Daten)."""
    recs = []
    for day in TRIP_DAYS:
        for line, calls in _trip_runs(day).items():
            cancelled = line == "IR16" and day == TRIP_THU
            for stop, hhmm in calls:
                planned = ts(day, hhmm)
                delay = _trip_delay(line, stop, day)
                stop_id, canton = TRIP_STOPS[stop]
                recs.append(
                    {
                        "operating_day": day,
                        "journey_id": TRIP_JOURNEYS[line],
                        "operator_abbr": "SBB",
                        "product": "Zug",
                        "line": line,
                        "stop_id": stop_id,
                        "stop_name": stop,
                        "canton": canton,
                        "planned_arrival": planned,
                        "actual_arrival": (
                            pd.NaT if cancelled else planned + timedelta(minutes=delay)
                        ),
                        "delay_min": np.nan if cancelled else delay,
                        "cancelled": cancelled,
                        "time_band": "morning_peak" if hhmm < "09:00" else "midday",
                        "weekday": day.weekday(),
                        "half": _half(day),
                    }
                )
    df = pd.DataFrame(recs, columns=list(schemas.ARRIVALS))
    return _coerce(df, schemas.ARRIVALS)


def trip_connections() -> pd.DataFrame:
    """CONNECTIONS frame of the scenario at Bern: S52 -> IC1 (planned gap 5 min, not offered
    under T = 6) and S52 -> IR16 (10 min, offered) on every TRIP_DAYS day. Departures leave
    on time; actual gap = planned gap - feeder delay. The IR16 on TRIP_THU is cancelled."""
    recs = []
    for day in TRIP_DAYS:
        arr_delay = TRIP_FEEDER_DELAY.get(day, 0.0)
        for line, dep in TRIP_DEP_AT_BERN.items():
            gap = (ts(day, dep) - ts(day, "07:29")).total_seconds() / 60
            cancelled = line == "IR16" and day == TRIP_THU
            recs.append(
                {
                    "hub": "Bern",
                    "operating_day": day,
                    "arr_journey_id": TRIP_JOURNEYS["S52"],
                    "dep_journey_id": TRIP_JOURNEYS[line],
                    "arr_product": "Zug",
                    "dep_product": "Zug",
                    "arr_line": "S52",
                    "dep_line": line,
                    "planned_gap_min": gap,
                    "actual_gap_min": np.nan if cancelled else gap - arr_delay,
                    "arr_delay_min": arr_delay,
                    "dep_delay_min": np.nan if cancelled else 0.0,
                    "b_cancelled": cancelled,
                    "time_band": "morning_peak",
                    "weekday": day.weekday(),
                    "half": _half(day),
                }
            )
    df = pd.DataFrame(recs, columns=list(schemas.CONNECTIONS))
    return _coerce(df, schemas.CONNECTIONS)


def trip_hub_trips() -> pd.DataFrame:
    """HRDF hub trips (columns of `data/transfer_times.py: build_hub_trips`) at Bern: one row
    per train and day the timetable runs it (minutes after midnight); no IR16 on TRIP_THU."""
    minutes = {"S52": (449, None), "IC1": (452, 454), "IR16": (457, 459)}
    recs = [
        {
            "sjyid": TRIP_JOURNEYS[line],
            "trip_no": TRIP_TRAIN_NO[line],
            "admin": "000000",  # synthetic administration code
            "hub": "Bern",
            "operating_day": day,
            "arr_min": arr,
            "dep_min": dep,
        }
        for day in TRIP_DAYS
        for line, (arr, dep) in minutes.items()
        if not (line == "IR16" and day == TRIP_THU)
    ]
    columns = ["sjyid", "trip_no", "admin", "hub", "operating_day", "arr_min", "dep_min"]
    return pd.DataFrame(recs, columns=columns).astype({"arr_min": "Int64", "dep_min": "Int64"})


def trip_hub_tracks() -> pd.DataFrame:
    """HUB_TRACKS frame (`data/track_schema.py`) at Bern: planned tracks S52 '4', IC1 '7'
    ('8' on TRIP_FRI), IR16 '6'; no IR16 row on TRIP_THU."""
    from urban_computing.data.track_schema import HUB_TRACKS

    times = {"S52": "0729", "IC1": "0734", "IR16": "0739"}
    recs = []
    for day in TRIP_DAYS:
        for line, hrdf_time in times.items():
            if line == "IR16" and day == TRIP_THU:
                continue
            track = {"S52": "4", "IC1": "8" if day == TRIP_FRI else "7", "IR16": "6"}[line]
            recs.append(
                {
                    "hub": "Bern",
                    "operating_day": day,
                    "journey_id": TRIP_JOURNEYS[line],
                    "trip_no": TRIP_TRAIN_NO[line],
                    "admin": "000000",
                    "hrdf_time": hrdf_time,
                    "track": track,
                    "sectors": None,
                    "platform_sloid": None,
                    "lv95_e": np.nan,
                    "lv95_n": np.nan,
                }
            )
    return _coerce(pd.DataFrame(recs, columns=list(HUB_TRACKS)), HUB_TRACKS)


def trip_transfer_times() -> dict:
    """Official transfer times in the shape of transfer_times.json (D-033), Bern only: stop
    default 6 min, no line / operator / trip-pair rules."""
    six = TRIP_MIN_TRANSFER_BERN
    bern = {"stop_id": TRIP_STOPS["Bern"][0], "name": "Bern",
            "umsteigb": {"ic_ic": six, "other": six},
            "umsteigl": [], "umsteigv": [], "umsteigz": []}  # fmt: skip
    return {"hubs": {"Bern": bern}}


def exact_trip_scenario() -> dict:
    """All tables of the exact-trip scenario: days, arrivals, connections, hub_trips,
    hub_tracks, transfer_times (see the trip_* builders)."""
    return {
        "days": list(TRIP_DAYS),
        "arrivals": trip_arrivals(),
        "connections": trip_connections(),
        "hub_trips": trip_hub_trips(),
        "hub_tracks": trip_hub_tracks(),
        "transfer_times": trip_transfer_times(),
    }


def trip_question(**overrides):
    """TripQuestion of the scenario: Bern Bümpliz Nord -> Bern -> Zürich HB, weekdays,
    leaving 07:00-08:00, judged against the official T_pair (my_change_min None)."""
    from urban_computing.assistant.trip_contract import TripQuestion

    base = {
        "origin": "Bern Bümpliz Nord",
        "destination": "Zürich HB",
        "change_at": "Bern",
        "weekday_group": "weekday",
        "depart_from": "07:00",
        "depart_to": "08:00",
        "question_id": "trip-test-1",
    }
    return TripQuestion(**{**base, **overrides})


# ---------------------------------------------------------------------------- UC-095


def _slack_rows(hub, arr, dep, slacks, weekend=False, t_pair=6.0, cancelled=()) -> list[dict]:
    rows = []
    for i, s in enumerate(slacks):
        day = date(2026, 10, 5) + timedelta(days=i)
        rows.append({
            "hub": hub, "operating_day": day,
            "arr_journey_id": f"ch:1:sjyid:100001:{arr[1]}-001", "arr_line": arr[0],
            "dep_journey_id": f"ch:1:sjyid:100002:{dep[1]}-001", "dep_line": dep[0],
            "planned_gap_min": t_pair, "actual_gap_min": np.nan if i in cancelled else t_pair + s,
            "b_cancelled": i in cancelled, "weekday": 5 if weekend else i % 5,
            "offered": True, "t_pair": t_pair,
        })  # fmt: skip
    return rows


def slack_grace_connections() -> pd.DataFrame:
    """UC-095: CONNECTIONS annotated like `transfer.with_official` (t_pair, offered) for the
    slack-grace analysis; the patterns and their verdicts are worked out in
    tests/test_slack_grace.py."""
    rows = (
        _slack_rows("Bern", ("IC1", "728"), ("S52", "16270"), [-0.6] * 4 + [0.5] * 6)
        + _slack_rows(
            "Zürich HB", ("IR16", "2163"), ("IC8", "828"), [-3.5] * 3 + [2.0] * 7, t_pair=7.0
        )
        + _slack_rows(
            "Bern", ("S5", "15525"), ("IC81", "809"), [-2.0] * 2 + [1.0] * 8, weekend=True
        )
        + _slack_rows(
            "Olten", ("IR35", "2361"), ("S20", "1"), [0.0] * 2 + [3.0] * 10, cancelled=(0, 1)
        )
        + _slack_rows("Bern", ("S1", "1"), ("S2", "2"), [-5.0, 1.0, 1.0, 1.0, 1.0])
    )
    rows.append({**rows[0], "offered": False, "actual_gap_min": 0.0})  # not offered
    rows.append({**rows[1], "b_cancelled": False, "actual_gap_min": np.nan})  # no gap
    return pd.DataFrame(rows)

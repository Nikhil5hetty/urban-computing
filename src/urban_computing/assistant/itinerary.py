"""Exact trip: trip finder, per-day replay and plan B (UC-087, D-035). App only.

Interfaces frozen by UC-085 (tests/test_exact_trip_interfaces.py); bodies are UC-087.

Inputs (the data period, rail only, D-035, D-041):
- `arrivals`: ARRIVALS frame (`data/processed/arrivals.parquet`), every rail stop of every
  run; the same `journey_id` along a run, the train number inside it
  (`ch:1:sjyid:100015:16223-002` -> '16223'). No departure rows: the planned departure at
  the origin is taken as the planned arrival there, so a trip cannot start at a train's
  first stop.
- `connections`: CONNECTIONS frame annotated by `assistant.transfer.with_official`
  (columns `t_pair`, `offered`; D-033): arriving / departing pairs at the three hubs with
  planned and actual gap, 2-15 min window. The planned departure at the hub is the
  feeder's planned arrival + `planned_gap_min`.
- `hub_trips`: `data/processed/hrdf_hub_trips.parquet` (`data/transfer_times.py:
  build_hub_trips`: sjyid, trip_no, admin, hub, operating_day, arr_min, dep_min; one row
  per HRDF trip, hub and day the timetable runs it).
- `tracks`: HUB_TRACKS frame (`data/track_schema.py`, `data/processed/hub_tracks.parquet`,
  UC-086).
- `config`: the study config (`config/study.yaml`).

Replay rules (docs/methods.md "Exact trip (app only)"): a combination is one row of
origin call x hub call (same run) x connection row x destination call (same run) on one
operating day; an itinerary is the set of such rows with the same `itinerary_key` (train
numbers AND planned times). All times are wall-clock minutes after midnight of the
operating day (Europe/Zurich).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from urban_computing.assistant.crisp import _WEEKDAY_GROUPS
from urban_computing.assistant.trip_contract import (
    DayReplay,
    Itinerary,
    Leg,
    PlanB,
    TrackInfo,
    TripQuestion,
    itinerary_key,
    minutes_of,
)
from urban_computing.data.schemas import TZ
from urban_computing.data.transfer_times import as_date

_SJYID = re.compile(r"^ch:1:sjyid:[^:]+:([^:-]+)-[^:]*$")
_CANDIDATES_SHOWN = 12  # stop names listed in a find_stop error


# ---------------------------------------------------------------------------- names


def train_number(journey_id: str) -> str:
    """Train number inside a Swiss journey id: the part after the last ':' up to the
    variant suffix ('ch:1:sjyid:100015:16223-002' -> '16223'). Ids without that shape are
    returned unchanged (stripped).

    Input: journey id string. Output: train number string.
    """
    text = str(journey_id).strip()
    match = _SJYID.match(text)
    return match.group(1) if match else text


def _fold(text: str) -> str:
    """Case- and accent-insensitive form of a stop name, whitespace collapsed."""
    decomposed = unicodedata.normalize("NFKD", str(text))
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(plain.casefold().split())


def find_stop(name: str, arrivals: pd.DataFrame) -> str:
    """Resolve a typed stop name to exactly one `arrivals.stop_name`: exact match first,
    then case- and accent-insensitive match, then a unique prefix, then a unique match at
    the start of a word ('Bumpliz Nord' -> 'Bern Bümpliz Nord').

    Inputs: the name, the ARRIVALS frame. Output: the canonical stop name. Raises
    ValueError if no stop or more than one stop matches (the message lists candidates).
    """
    names = sorted({str(s) for s in arrivals["stop_name"].dropna().unique()})
    typed = str(name).strip()
    if typed in names:
        return typed
    query = _fold(typed)
    if not query:
        raise ValueError("empty stop name")
    folded = {n: _fold(n) for n in names}
    tiers = (
        [n for n in names if folded[n] == query],
        [n for n in names if folded[n].startswith(query)],
        [n for n in names if (" " + folded[n]).find(" " + query) >= 0],
    )
    for hits in tiers:
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            shown = ", ".join(hits[:_CANDIDATES_SHOWN])
            more = (
                f" (+{len(hits) - _CANDIDATES_SHOWN} more)" if len(hits) > _CANDIDATES_SHOWN else ""
            )
            raise ValueError(f"stop {name!r} is ambiguous: {shown}{more}")
    raise ValueError(f"no stop matches {name!r}")


# ---------------------------------------------------------------------------- helpers


def _hhmm(minutes: int) -> str:
    """Minutes after midnight of the operating day -> 'HH:MM' (may exceed 23:59)."""
    return f"{int(minutes) // 60:02d}:{int(minutes) % 60:02d}"


def _hrdf(hhmm: str) -> str:
    """'HH:MM' -> HRDF 'HHMM'."""
    return hhmm.replace(":", "")


def _wall_minutes(stamps: pd.Series, days: pd.Series) -> pd.Series:
    """Local wall-clock minutes (float, with seconds) after midnight of the operating day."""
    local = pd.to_datetime(stamps)
    local = local.dt.tz_localize(TZ) if local.dt.tz is None else local.dt.tz_convert(TZ)
    clock = local.dt.hour * 60 + local.dt.minute + local.dt.second / 60
    offset = (
        local.dt.tz_localize(None).dt.normalize()
        - pd.to_datetime(pd.Series(days, index=stamps.index))
    ).dt.days
    return (clock + offset * 1440).astype("float64")


def _calls(arrivals: pd.DataFrame, stops: Iterable[str]) -> pd.DataFrame:
    """Rows of ARRIVALS at the given stops with day (date), train number (`tno`), planned
    minute (`pmin`, int) and actual minute (`xmin`, float, NaN if missing / cancelled)."""
    rows = arrivals.loc[arrivals["stop_name"].isin(list(stops))]
    day = as_date(rows["operating_day"])
    ids = rows["journey_id"].astype(str)
    numbers = {j: train_number(j) for j in ids.unique()}
    out = pd.DataFrame(
        {
            "day": day,
            "stop": rows["stop_name"].astype(str),
            "j": ids,
            "line": rows["line"].fillna("").astype(str),
            "tno": ids.map(numbers),
            "pmin": np.floor(_wall_minutes(rows["planned_arrival"], day)),
            "xmin": _wall_minutes(rows["actual_arrival"], day),
            "cancelled": rows["cancelled"].fillna(False).astype(bool),
        },
        index=rows.index,
    )
    out = out.dropna(subset=["pmin"]).astype({"pmin": "int64"})
    out.loc[out["cancelled"], "xmin"] = np.nan
    return out.sort_values(["day", "j", "pmin", "stop"], kind="mergesort").reset_index(drop=True)


def _group_days(arrivals: pd.DataFrame, question: TripQuestion, config: dict) -> list[date]:
    """Operating days present in ARRIVALS, in the question's weekday group and (if the
    config names one) the data period, sorted."""
    days = set(as_date(pd.Series(arrivals["operating_day"].unique())))
    period = ((config or {}).get("data") or {}).get("period") or {}
    lo, hi = period.get("start"), period.get("end")
    lo = date.fromisoformat(str(lo)) if lo else None
    hi = date.fromisoformat(str(hi)) if hi else None
    keep = _WEEKDAY_GROUPS[question.weekday_group]
    return sorted(
        d
        for d in days
        if d.weekday() in keep and (lo is None or d >= lo) and (hi is None or d <= hi)
    )


def _mode(values: Iterable, prefer_high: bool = False):
    """Most frequent value; ties go to the smallest (or largest) value. None if empty."""
    counts = Counter(v for v in values if v is not None)
    if not counts:
        return None
    best = max(counts.values())
    tied = sorted(v for v, c in counts.items() if c == best)
    return tied[-1] if prefer_high else tied[0]


@dataclass
class _Tables:
    """Stop calls and combinations of a question (all days of the data, no window)."""

    origin: str
    destination: str
    hub: str | None
    calls: pd.DataFrame  # ARRIVALS rows at origin / hub / destination (`_calls`)
    combos: pd.DataFrame  # one row per day and train combination, with `key`
    hub_rows: pd.DataFrame | None = None  # all connection rows at the hub (any feeder)
    _deps: pd.DataFrame | None = field(default=None, repr=False)

    def departures(self, day: date) -> pd.DataFrame:
        """Runs leaving the hub on `day`: j, line, tno, p_dep (planned departure, minutes),
        x_dep (actual departure, minutes, NaN if unknown), proxy, cancelled. The departure
        is known from any connection row at the hub (feeder planned arrival + planned gap;
        + dep_delay_min), so runs starting at the hub are included. Runs with a hub arrival
        row but no connection row use the hub ARRIVAL as a proxy for the departure
        (proxy=True, TODO(verify))."""
        if self._deps is None:
            self._deps = _hub_departures(self.calls.loc[self.calls["stop"] == self.hub],
                                         self.hub_rows)  # fmt: skip
        return self._deps.loc[self._deps["day"] == day]


def _leg_key(line: str, tno: str, dep: int, arr: int) -> str:
    return f"{line}#{tno} {_hhmm(dep)}>{_hhmm(arr)}"


def _tables(question: TripQuestion, arrivals: pd.DataFrame, connections: pd.DataFrame) -> _Tables:
    """Resolve the stops and build every combination of the question on every day.

    Direct: origin call and a later destination call of the same run. One change: origin
    call, a later hub call of the same run (leg 1), a connection row at the hub from that
    run (leg 2 planned departure = leg 1 planned hub arrival + planned_gap_min), a later
    destination call of the departing run. Columns: day, j1, line1, tno1, p_o, c_o, and
    for a change also p_h, x_h, c_h, j2, line2, tno2, p_d, gap, ag, bc, t_pair; then
    p_z, x_z, c_z and key.
    """
    origin = find_stop(question.origin, arrivals)
    destination = find_stop(question.destination, arrivals)
    hub = question.change_at
    hub_rows = None
    stops = [origin, destination] + ([hub] if hub else [])
    calls = _calls(arrivals, stops)
    cols = ["day", "j", "line", "tno", "pmin", "xmin", "cancelled"]
    at = {s: calls.loc[calls["stop"] == s, cols] for s in stops}
    o = (
        at[origin]
        .rename(
            columns={"j": "j1", "line": "line1", "tno": "tno1", "pmin": "p_o", "cancelled": "c_o"}
        )
        .drop(columns="xmin")
    )
    if hub is None:
        z = (
            at[destination]
            .rename(columns={"j": "j1", "pmin": "p_z", "xmin": "x_z", "cancelled": "c_z"})
            .drop(columns=["line", "tno"])
        )
        m = o.merge(z, on=["day", "j1"])
        m = m.loc[m["p_z"] > m["p_o"]]
        m = m.drop_duplicates(["day", "j1"], keep="first")
        keys = [
            _leg_key(r.line1, r.tno1, r.p_o, r.p_z)
            for r in m[["line1", "tno1", "p_o", "p_z"]].itertuples(index=False)
        ]
    else:
        if "t_pair" not in connections.columns:
            raise ValueError(
                "connections lack `t_pair`: annotate them with assistant.transfer.with_official"
            )
        h = (
            at[hub]
            .rename(columns={"j": "j1", "pmin": "p_h", "xmin": "x_h", "cancelled": "c_h"})
            .drop(columns=["line", "tno"])
        )
        m = o.merge(h, on=["day", "j1"])
        m = m.loc[m["p_h"] > m["p_o"]].drop_duplicates(["day", "j1"], keep="first")
        c = connections.loc[connections["hub"] == hub]
        c = pd.DataFrame(
            {
                "day": as_date(c["operating_day"]),
                "j1": c["arr_journey_id"].astype(str),
                "j2": c["dep_journey_id"].astype(str),
                "line2": c["dep_line"].fillna("").astype(str),
                "gap": c["planned_gap_min"].astype("float64"),
                "ag": c["actual_gap_min"].astype("float64"),
                "bc": c["b_cancelled"].fillna(False).astype(bool),
                "t_pair": c["t_pair"].astype("float64"),
                "dep_delay": c["dep_delay_min"].astype("float64"),
            }
        )
        hub_rows = c
        m = m.merge(c.drop(columns="dep_delay"), on=["day", "j1"])
        m["p_d"] = (m["p_h"] + m["gap"]).round().astype("int64")
        z = (
            at[destination]
            .rename(columns={"j": "j2", "pmin": "p_z", "xmin": "x_z", "cancelled": "c_z"})
            .drop(columns="line")
        )
        z = z.rename(columns={"tno": "tno2"})
        m = m.merge(z, on=["day", "j2"])
        m = m.loc[(m["p_z"] > m["p_d"]) & (m["j2"] != m["j1"])]
        m = m.sort_values(["day", "j1", "j2", "p_d", "p_z"], kind="mergesort")
        m = m.drop_duplicates(["day", "j1", "j2"], keep="first")
        keys = [
            _leg_key(r.line1, r.tno1, r.p_o, r.p_h)
            + " | "
            + _leg_key(r.line2, r.tno2, r.p_d, r.p_z)
            for r in m[["line1", "tno1", "p_o", "p_h", "line2", "tno2", "p_d", "p_z"]].itertuples(
                index=False
            )
        ]
    m = m.assign(key=keys).sort_values(["day", "p_o", "p_z", "key"], kind="mergesort")
    return _Tables(origin, destination, hub, calls, m.reset_index(drop=True), hub_rows)


def _hub_departures(hub_calls: pd.DataFrame, hub_rows: pd.DataFrame | None) -> pd.DataFrame:
    """Departures at the hub per day (see `_Tables.departures`), sorted by day, j."""
    cols = ["day", "j", "line", "tno", "p_dep", "x_dep", "proxy", "cancelled"]
    parts = []
    if hub_rows is not None and len(hub_rows):
        arr = hub_calls[["day", "j", "pmin"]].rename(columns={"j": "j1"})
        d = hub_rows.merge(arr, on=["day", "j1"])
        d = d.assign(
            j=d["j2"],
            line=d["line2"],
            tno=d["j2"].map(train_number),
            p_dep=(d["pmin"] + d["gap"]).round().astype("int64"),
            proxy=False,
            cancelled=d["bc"],
        )
        d["x_dep"] = d["p_dep"] + d["dep_delay"]
        d = d.sort_values(["day", "j", "p_dep"], kind="mergesort")
        parts.append(d.drop_duplicates(["day", "j"], keep="first")[cols])
    known = set(zip(parts[0]["day"], parts[0]["j"], strict=True)) if parts else set()
    h = hub_calls.loc[[k not in known for k in zip(hub_calls["day"], hub_calls["j"], strict=True)]]
    parts.append(h.assign(p_dep=h["pmin"], x_dep=h["xmin"], proxy=True)[cols])
    out = pd.concat(parts, ignore_index=True)
    return out.sort_values(["day", "j"], kind="mergesort").reset_index(drop=True)


def _itinerary_of(rows: pd.DataFrame, t: _Tables) -> Itinerary:
    """Itinerary from the combination rows of one key (all days)."""
    r = rows.iloc[0]
    if t.hub is None:
        legs = [Leg(line=r.line1, train_no=r.tno1, from_stop=t.origin, to_stop=t.destination,
                    planned_dep=_hhmm(r.p_o), planned_arr=_hhmm(r.p_z))]  # fmt: skip
        return Itinerary(key=itinerary_key(legs), legs=legs, planned_arrival=legs[-1].planned_arr,
                         n_days=int(rows["day"].nunique()))  # fmt: skip
    legs = [
        Leg(line=r.line1, train_no=r.tno1, from_stop=t.origin, to_stop=t.hub,
            planned_dep=_hhmm(r.p_o), planned_arr=_hhmm(r.p_h)),
        Leg(line=r.line2, train_no=r.tno2, from_stop=t.hub, to_stop=t.destination,
            planned_dep=_hhmm(r.p_d), planned_arr=_hhmm(r.p_z)),
    ]  # fmt: skip
    planned_change = float(minutes_of(legs[1].planned_dep) - minutes_of(legs[0].planned_arr))
    required = _mode(rows["t_pair"].dropna().tolist(), prefer_high=True)
    if required is None:
        raise ValueError(f"no t_pair for {r.key!r}")
    required = float(required)
    offered = required < 999.0 and planned_change >= required
    return Itinerary(key=itinerary_key(legs), legs=legs, change_at=t.hub,
                     planned_change_min=planned_change, required_min=required, offered=offered,
                     planned_arrival=legs[-1].planned_arr,
                     n_days=int(rows["day"].nunique()))  # fmt: skip


# ---------------------------------------------------------------------------- finder


def find_itineraries(
    question: TripQuestion,
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
    config: dict,
) -> list[Itinerary]:
    """Concrete train combinations for a question, over the days of its weekday group.

    Direct (change_at None): runs that call at the origin with planned time in
    [depart_from, depart_to] and later at the destination. One change: such a run reaching
    `change_at`, paired (connection row at that hub, 2-15 min window) with a run that
    later calls at the destination. Combinations are grouped by `itinerary_key` (train
    numbers AND planned times, so a construction-timetable variant is its own itinerary)
    with n_days = days it occurs. `required_min` = T_pair (`t_pair`, the most frequent
    value over those days), `offered` from D-033; not-offered combinations are returned
    too, flagged. Stop names are resolved with `find_stop`.

    Inputs: question, ARRIVALS, annotated CONNECTIONS, study config. Output: itineraries
    sorted by (origin departure, destination arrival, key); empty list if none. Raises
    ValueError if `connections` lacks `t_pair` for a question with a change.
    """
    t = _tables(question, arrivals, connections)
    days = set(_group_days(arrivals, question, config))
    lo, hi = minutes_of(question.depart_from), minutes_of(question.depart_to)
    m = t.combos
    m = m.loc[m["day"].isin(days) & m["p_o"].between(lo, hi)]
    out = [_itinerary_of(rows, t) for _, rows in m.groupby("key", sort=True)]
    return sorted(
        out,
        key=lambda it: (
            minutes_of(it.legs[0].planned_dep),
            minutes_of(it.planned_arrival),
            it.key,
        ),  # fmt: skip
    )


# ---------------------------------------------------------------------------- replay


def _same_trains(m: pd.DataFrame, itinerary: Itinerary) -> pd.Series:
    """Rows of a combination frame with the itinerary's lines and train numbers."""
    first = itinerary.legs[0]
    sel = (m["line1"] == first.line) & (m["tno1"] == first.train_no)
    if len(itinerary.legs) == 2:
        second = itinerary.legs[1]
        sel &= (m["line2"] == second.line) & (m["tno2"] == second.train_no)
    return sel


def _train_calls(calls: pd.DataFrame, leg: Leg, stop: str) -> pd.DataFrame:
    return calls.loc[
        (calls["stop"] == stop) & (calls["line"] == leg.line) & (calls["tno"] == leg.train_no)
    ]


def _planned_set(hub_trips: pd.DataFrame | None, hub: str | None) -> tuple[set, set] | None:
    """(journey ids known to HRDF at the hub, {(journey id, day)} the timetable runs)."""
    if hub_trips is None:
        return None
    h = hub_trips if hub is None else hub_trips.loc[hub_trips["hub"] == hub]
    ids = h["sjyid"].astype(str)
    return set(ids), set(zip(ids, as_date(h["operating_day"]), strict=True))


def _plan_b_day(
    t: _Tables, day: date, j1: str, j2: set[str], x_h: float, required: float
) -> tuple[pd.Series, str] | None:
    """The train caught after a missed change on `day`: the earliest actual arrival at the
    destination among the same feeder's other connection rows with actual gap >= required
    ('connections'); else among the runs leaving the hub (`_Tables.departures`) with actual
    departure >= feeder actual arrival + required that then reach the destination
    ('arrivals_fallback'). Returns (row with line, tno, p_dep, p_z, x_z), source."""
    m = t.combos
    c = m.loc[(m["day"] == day) & (m["j1"] == j1) & ~m["j2"].isin(j2) & ~m["bc"] & ~m["c_z"]]
    c = c.loc[(c["ag"] >= required) & c["x_z"].notna()]
    if len(c):
        r = c.sort_values(["x_z", "p_d", "key"], kind="mergesort").iloc[0]
        return pd.Series({"line": r.line2, "tno": r.tno2, "p_dep": r.p_d, "p_z": r.p_z,
                          "x_z": r.x_z}), "connections"  # fmt: skip
    if not np.isfinite(x_h):
        return None
    deps = t.departures(day)
    h = deps.loc[
        ~deps["cancelled"] & ~deps["j"].isin([j1, *j2]) & (deps["x_dep"] >= x_h + required)
    ]
    calls = t.calls.loc[(t.calls["day"] == day) & (t.calls["stop"] == t.destination)]
    z = calls.loc[~calls["cancelled"], ["j", "pmin", "xmin"]]
    f = h.merge(z, on="j")
    f = f.loc[(f["pmin"] > f["p_dep"]) & f["xmin"].notna()]
    if not len(f):
        return None
    r = f.sort_values(["xmin", "p_dep", "j"], kind="mergesort").iloc[0]
    return pd.Series({"line": r.line, "tno": r.tno, "p_dep": r.p_dep, "p_z": r.pmin,
                      "x_z": r.xmin}), "arrivals_fallback"  # fmt: skip


def _changed(t: _Tables, itinerary: Itinerary, day: date, same: pd.DataFrame) -> bool:
    """The itinerary's trains ran on `day` with other planned times at its stops."""
    if (same["key"] != itinerary.key).any():
        return True
    calls = t.calls.loc[t.calls["day"] == day]
    first = itinerary.legs[0]
    last = itinerary.legs[-1]
    checks = [(first, first.from_stop, first.planned_dep), (last, last.to_stop, last.planned_arr)]
    if len(itinerary.legs) == 2:
        checks.append((first, first.to_stop, first.planned_arr))
    for leg, stop, hhmm in checks:
        rows = _train_calls(calls, leg, stop)
        if len(rows) and not (rows["pmin"] == minutes_of(hhmm)).any():
            return True
    return False


def replay(
    itinerary: Itinerary,
    question: TripQuestion,
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
    config: dict,
    hub_trips: pd.DataFrame | None = None,
) -> list[DayReplay]:
    """Replay the itinerary on every operating day of the question's weekday group in
    the data period, one DayReplay per day, sorted by day.

    Per day: `not_planned` if the timetable did not run a train of the itinerary (with
    `hub_trips`: no HRDF trip for its journey at the hub that day, e.g. a planned
    cancellation; without: the train has no row that day); `timetable_changed` if the
    trains ran with other planned times than the itinerary's; `no_data` if a needed actual
    time is missing. Else the change is judged against required_min = my_change_min or
    the day's T_pair: slack = actual gap - required_min; `made` if slack >= 0, else the
    next train to the destination is searched (`plan_b` rules, judged with the same
    required_min from the feeder's actual arrival): `missed_plan_b` or `missed_no_plan_b`.
    A cancelled leg counts as missed (cancelled=True). arrival_delay_min is measured at
    the destination against itinerary.planned_arrival.

    Order of the checks per day: timetable_changed, not_planned, then the replay. A
    cancelled feeder gives `missed_no_plan_b` (no routing to another feeder, D-035); a
    cancelled leg 2 is a miss and plan B is searched from the feeder's actual arrival.
    Journeys that never appear in `hub_trips` (other id shapes) fall back to the
    arrivals rule. For a direct trip `hub_trips` is checked at any hub.

    Inputs: itinerary, question, ARRIVALS, annotated CONNECTIONS, study config, optional
    HRDF hub trips. Output: list of DayReplay (minutes).
    """
    t = _tables(question, arrivals, connections)
    days = _group_days(arrivals, question, config)
    same_all = t.combos.loc[_same_trains(t.combos, itinerary)]
    planned = _planned_set(hub_trips, t.hub)
    two = len(itinerary.legs) == 2
    leg_stops = [(itinerary.legs[0], itinerary.legs[0].from_stop), (itinerary.legs[-1],
                 itinerary.legs[-1].to_stop)]  # fmt: skip
    all_ids = [set(_train_calls(t.calls, leg, stop)["j"]) for leg, stop in leg_stops]
    target = minutes_of(itinerary.planned_arrival)
    out: list[DayReplay] = []
    for day in days:
        same = same_all.loc[same_all["day"] == day]
        if _changed(t, itinerary, day, same):
            out.append(DayReplay(operating_day=day, status="timetable_changed"))
            continue
        calls = t.calls.loc[t.calls["day"] == day]
        day_ids = [set(_train_calls(calls, leg, stop)["j"]) for leg, stop in leg_stops]
        not_planned = False
        for ids, every in zip(day_ids, all_ids, strict=True):
            look = ids or every
            if planned is not None and look & planned[0]:
                not_planned |= not any((j, day) in planned[1] for j in look)
            else:
                not_planned |= not ids
        if not_planned:
            out.append(DayReplay(operating_day=day, status="not_planned"))
            continue
        exact = same.loc[same["key"] == itinerary.key]
        if not len(exact):
            out.append(_without_combination(t, itinerary, question, day, calls))
            continue
        r = exact.iloc[0]
        if not two:
            if r.c_o or r.c_z:
                out.append(DayReplay(operating_day=day, status="missed_no_plan_b", cancelled=True))
            elif pd.isna(r.x_z):
                out.append(DayReplay(operating_day=day, status="no_data"))
            else:
                out.append(DayReplay(operating_day=day, status="made", caught=itinerary.legs[0],
                                     arrival_delay_min=float(r.x_z - target)))  # fmt: skip
            continue
        required = (
            float(question.my_change_min) if question.my_change_min is not None else float(r.t_pair)
        )
        if r.c_o or r.c_h:  # feeder cancelled (no connection row is kept for it, D-033)
            out.append(DayReplay(operating_day=day, status="missed_no_plan_b", cancelled=True,
                                 required_min=required))  # fmt: skip
            continue
        cancelled = bool(r.bc or r.c_z)
        if not cancelled and pd.isna(r.ag):
            out.append(DayReplay(operating_day=day, status="no_data", required_min=required))
            continue
        actual = None if cancelled else float(r.ag)
        slack = None if cancelled else float(r.ag - required)
        if slack is not None and slack >= 0:
            if pd.isna(r.x_z):
                out.append(DayReplay(operating_day=day, status="no_data", required_min=required,
                                     actual_change_min=actual))  # fmt: skip
            else:
                out.append(DayReplay(operating_day=day, status="made", required_min=required,
                                     actual_change_min=actual, slack_min=slack,
                                     caught=itinerary.legs[1],
                                     arrival_delay_min=float(r.x_z - target)))  # fmt: skip
            continue
        out.append(
            _missed(t, itinerary, day, r.j1, {r.j2}, float(r.x_h), required, cancelled, actual)
        )
    return out


def _missed(
    t: _Tables,
    itinerary: Itinerary,
    day: date,
    j1: str,
    j2: set[str],
    x_h: float,
    required: float,
    cancelled: bool,
    actual: float | None,
) -> DayReplay:
    """DayReplay of a missed change (or a cancelled leg 2): the plan-B train caught from
    the feeder's actual hub arrival `x_h` (minutes) with the same `required` minutes."""
    slack = None if actual is None else actual - required
    found = _plan_b_day(t, day, j1, j2, x_h, required)
    if found is None:
        return DayReplay(operating_day=day, status="missed_no_plan_b", cancelled=cancelled,
                         required_min=required, actual_change_min=actual,
                         slack_min=slack)  # fmt: skip
    b, source = found
    caught = Leg(line=b["line"], train_no=b["tno"], from_stop=t.hub, to_stop=t.destination,
                 planned_dep=_hhmm(b["p_dep"]), planned_arr=_hhmm(b["p_z"]))  # fmt: skip
    delay = float(b["x_z"] - minutes_of(itinerary.planned_arrival))
    return DayReplay(operating_day=day, status="missed_plan_b", cancelled=cancelled,
                     required_min=required, actual_change_min=actual, slack_min=slack,
                     caught=caught, arrival_delay_min=delay, plan_b_source=source)  # fmt: skip


def _without_combination(
    t: _Tables, itinerary: Itinerary, question: TripQuestion, day: date, calls: pd.DataFrame
) -> DayReplay:
    """A planned day whose combination row is missing (connections drop pairs whose
    feeder is cancelled or whose departure is not REAL, D-009). A cancelled feeder:
    `missed_no_plan_b`, cancelled=True. Leg 2 cancelled at the destination with the
    feeder's actual hub arrival known: a miss, plan B searched against the itinerary's
    required_min (or my_change_min). Anything else is `no_data`."""
    first, last = itinerary.legs[0], itinerary.legs[-1]
    feeder = pd.concat([_train_calls(calls, first, s) for s in (first.from_stop, first.to_stop)])
    final = _train_calls(calls, last, last.to_stop)
    if feeder["cancelled"].any() or (len(itinerary.legs) == 1 and final["cancelled"].any()):
        return DayReplay(operating_day=day, status="missed_no_plan_b", cancelled=True)
    if len(itinerary.legs) == 2 and final["cancelled"].any():
        at_hub = feeder.loc[(feeder["stop"] == first.to_stop) & feeder["xmin"].notna()]
        required = (
            float(question.my_change_min)
            if question.my_change_min is not None
            else float(itinerary.required_min or 0.0)
        )
        if len(at_hub):
            h = at_hub.iloc[0]
            return _missed(t, itinerary, day, h["j"], set(final["j"]), float(h["xmin"]),
                           required, True, None)  # fmt: skip
        return DayReplay(operating_day=day, status="missed_no_plan_b", cancelled=True,
                         required_min=required)  # fmt: skip
    return DayReplay(operating_day=day, status="no_data")


# ---------------------------------------------------------------------------- plan B, tracks


def _track_rows(tracks: pd.DataFrame, hub: str, day: date, train_no: str, journeys: set):
    rows = tracks.loc[(tracks["hub"] == hub) & (tracks["_day"] == day)]
    sel = rows["journey_id"].astype(str).isin(journeys) | (
        rows["trip_no"].astype(str).str.lstrip("0") == train_no.lstrip("0")
    )
    return rows.loc[sel]


def _pick_track(rows: pd.DataFrame, hhmm: str, last: bool) -> str | None:
    """Track of the row at the given HRDF time; else a row without time; else the row
    nearest in time (ties: the later row for a departure, the earlier for an arrival)."""
    if not len(rows):
        return None
    want = _hrdf(hhmm)
    times = rows["hrdf_time"]
    hit = rows.loc[times == want]
    if len(hit):
        return str(hit["track"].iloc[0])
    blank = rows.loc[times.isna()]
    if len(blank):
        return str(blank["track"].iloc[0])
    dist = (pd.to_numeric(times, errors="coerce") - int(want)).abs()
    order = rows.assign(_d=dist, _t=times).sort_values(
        ["_d", "_t"], ascending=[True, not last], kind="mergesort"
    )
    return str(order["track"].iloc[0])


def _with_day(tracks: pd.DataFrame) -> pd.DataFrame:
    return tracks.assign(_day=as_date(tracks["operating_day"]))


def plan_b(
    itinerary: Itinerary,
    question: TripQuestion,
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
    config: dict,
    tracks: pd.DataFrame | None = None,
) -> PlanB | None:
    """The planned next train from the hub to the destination after leg 2: first among the
    same feeder's connection rows (15-min window, source 'connections'), else from
    arrivals (a later run calling at the hub and then at the destination,
    'arrivals_fallback'). Picked as the most frequent such train over the question's days;
    planned_track from `tracks` if given.

    Per day of the itinerary (weekday group): the candidate with the earliest planned
    arrival at the destination among the not-cancelled runs departing after leg 2's planned
    departure (fallback: the runs leaving the hub of `_Tables.departures`; a run known only
    from its hub arrival row uses that arrival as the departure, TODO(verify)).
    n_days = days on which the chosen train (same planned times) was that candidate.

    Inputs: a two-leg itinerary, question, ARRIVALS, annotated CONNECTIONS, study config,
    optional HUB_TRACKS. Output: PlanB, or None for a direct trip / no later train.
    """
    if len(itinerary.legs) != 2:
        return None
    t = _tables(question, arrivals, connections)
    days = set(_group_days(arrivals, question, config))
    m = t.combos
    mine = m.loc[(m["key"] == itinerary.key) & m["day"].isin(days)]
    if not len(mine):
        return None
    second = itinerary.legs[1]
    dep = minutes_of(second.planned_dep)
    picks: list[tuple] = []
    for source in ("connections", "arrivals_fallback"):
        picks = []
        for r in mine.itertuples(index=False):
            if source == "connections":
                c = m.loc[(m["day"] == r.day) & (m["j1"] == r.j1) & (m["j2"] != r.j2)]
                c = c.loc[(c["p_d"] > dep) & ~c["bc"] & ~c["c_z"]]
                c = c.sort_values(["p_z", "p_d", "key"], kind="mergesort")
                if len(c):
                    b = c.iloc[0]
                    picks.append((b.line2, b.tno2, int(b.p_d), int(b.p_z), r.day, b.j2))
                continue
            deps = t.departures(r.day)
            h = deps.loc[~deps["cancelled"] & ~deps["j"].isin([r.j1, r.j2]) & (deps["p_dep"] > dep)]
            calls = t.calls.loc[(t.calls["day"] == r.day) & (t.calls["stop"] == t.destination)]
            z = calls.loc[~calls["cancelled"], ["j", "pmin"]]
            f = h.merge(z, on="j")
            f = f.loc[f["pmin"] > f["p_dep"]].sort_values(["pmin", "p_dep", "j"], kind="mergesort")
            if len(f):
                b = f.iloc[0]
                picks.append((b.line, b.tno, int(b.p_dep), int(b.pmin), r.day, b.j))
        if picks:
            break
    if not picks:
        return None
    best = _mode([p[:4] for p in picks])
    chosen = [p for p in picks if p[:4] == best]
    line, tno, p_dep, p_z = best
    leg = Leg(line=line, train_no=tno, from_stop=t.hub, to_stop=t.destination,
              planned_dep=_hhmm(p_dep), planned_arr=_hhmm(p_z))  # fmt: skip
    track = None
    if tracks is not None and len(tracks):
        tr = _with_day(tracks)
        found = [
            _pick_track(_track_rows(tr, t.hub, p[4], tno, {p[5]}), leg.planned_dep, last=True)
            for p in chosen
        ]
        track = _mode([f for f in found if f is not None])
    return PlanB(leg=leg, wait_min=float(p_dep - dep),
                 extra_min=float(p_z - minutes_of(itinerary.planned_arrival)),
                 planned_track=track, source=source, n_days=len(chosen))  # fmt: skip


def planned_tracks(
    itinerary: Itinerary, days: list[DayReplay], tracks: pd.DataFrame
) -> TrackInfo | None:
    """Planned arrival track of leg 1 and departure track of leg 2 at the hub over the
    counted days (HUB_TRACKS joined on hub, operating_day and train number / journey id,
    the row whose HRDF time is the leg's planned time at the hub preferred);
    the most frequent track each, varies=True if it differs between days.

    Inputs: two-leg itinerary, its replay, HUB_TRACKS frame. Output: TrackInfo, or None
    for a direct trip or when no track is known.
    """
    if len(itinerary.legs) != 2 or tracks is None or not len(tracks):
        return None
    hub = itinerary.change_at
    first, second = itinerary.legs
    tr = _with_day(tracks)
    tr = tr.loc[tr["hub"] == hub]
    arr, dep = [], []
    n = 0
    for d in sorted({d.operating_day for d in days if d.counted}):
        a = _pick_track(
            _track_rows(tr, hub, d, first.train_no, {first.train_no}), first.planned_arr, False
        )
        b = _pick_track(
            _track_rows(tr, hub, d, second.train_no, {second.train_no}), second.planned_dep, True
        )
        arr += [a] if a is not None else []
        dep += [b] if b is not None else []
        n += int(a is not None or b is not None)
    if n == 0:
        return None
    return TrackInfo(hub=hub, arrival_track=_mode(arr), departure_track=_mode(dep),
                     varies=len(set(arr)) > 1 or len(set(dep)) > 1, n_days=n)  # fmt: skip

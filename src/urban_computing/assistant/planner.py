"""Journey-planner layer of the exact-trip feature (UC-090 backend, UC-091 view; D-036).

The passenger searches like in a journey planner: From, To, travel date, depart at. The
app lists the connections the timetable offers (never a not-offered pair), finds the change
station itself (direct, or one change at a study hub), and for a picked connection answers
"will I make this change?" from past runs of the same trains at the same planned times on
the same kind of day (weekday / weekend); on the new timetable, a train whose planned times
moved by at most MAX_SHIFT_MIN minutes keeps its history with its delays (D-042).

Rules (D-036, design board accepted by Nikhil on 11 Dec 2026):
- verdict = decide(p_miss) on the CHANGE (`exact_trip.verdict: change`; `arrival` keeps the
  UC-088 rule); a direct trip has no change and gets no verdict (D-037);
- days on which a train of the connection was cancelled are not counted (D-037): a journey
  planner shows a cancelled train, so the passenger would not have planned that connection.
  They are listed separately (`cancelled_days`, caption, headline, day table);
- no verdict below `exact_trip.min_days` (10) counted days of history;
- the change is identified at the hub (feeder train + planned hub arrival, connecting train
  + planned hub departure): days on which only the destination arrival time differed
  (timetable variants) count for the change verdict;
- plan B, the late-feeder evidence and the what-if are shown next to the verdict, never
  mixed into it; the destination arrival is information only.

Interface (UC-090): the models below are fixed; the functions are implemented by UC-090
(docs/methods.md §5.5). The two view-model dicts are the contract with the Streamlit view
(UC-091); their exact keys are documented on `list_view_model` / `detail_view_model` and
sample values live in tests/planner_samples.py.
"""

from __future__ import annotations

import math
import re
from datetime import date
from functools import lru_cache

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field, field_validator

from urban_computing.assistant import itinerary as itin
from urban_computing.assistant import trip_answer as ta
from urban_computing.assistant.contract import _default_study_config
from urban_computing.assistant.crisp import crisp_decision
from urban_computing.assistant.engine import (
    CAUTION,
    VOCAB_PATH,
    NoDataError,
    _best_quantifier,
    decide,
    decision_sets,
)
from urban_computing.assistant.render import DECISION_COLOR, DECISION_LABEL
from urban_computing.assistant.trip_answer import (
    CHANGE_WORD,
    LATE,
    MISSED_STATUSES,
    grace_of,
    slack_words,
    time_needed,
    trip_answer,
    trip_view_model,
    yardstick,
)
from urban_computing.assistant.trip_contract import (
    DayReplay,
    Itinerary,
    Leg,
    PlanB,
    TrackInfo,
    TripAnswer,
    TripQuestion,
    itinerary_key,
    minutes_of,
)
from urban_computing.data.transfer_times import as_date
from urban_computing.fuzzy.miner import QUANTIFIER_TEXT
from urban_computing.fuzzy.vocabulary import Trapezoid, Vocabulary, load_vocabulary

_HHMM_DAY = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
DayType = str  # "weekday" | "weekend" (contract.WeekdayGroup values used by the planner)


class PlannerQuery(BaseModel):
    """A journey-planner search. origin / destination: stop names as typed (resolved with
    `itinerary.find_stop`). travel_date: the day the passenger travels (today or later);
    only its day type is used to pick the history. depart_after: "HH:MM", connections
    departing the origin at or after this time. max_results: cards in the list."""

    origin: str
    destination: str
    travel_date: date
    depart_after: str
    max_results: int = Field(default=6, ge=1, le=20)

    @field_validator("depart_after")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        if not _HHMM_DAY.match(v):
            raise ValueError(f"time {v!r} must be 'HH:MM' (00:00-23:59)")
        return v


class FeederBucket(BaseModel):
    """One row of "How much time did you really have at <hub>?" (UC-094): label (e.g. "6 min
    or more (official minimum)", "5 to 6 min"), days in it, tone "good" | "warn" | "bad"."""

    label: str
    days: int = Field(ge=0)
    tone: str


class FeederEvidence(BaseModel):
    """The real change time at the hub on the counted change days (UC-094), minutes.

    required_min: official minimum (itinerary.required_min); spare_min = planned change
    time - required_min. buckets: counted days by real change time (feeder's actual arrival
    to the connecting train's actual departure), on the day's slack: >= required (slack >=
    0), then 1-minute steps below it, then the rest; n_days = days with a known slack.
    feeder_delays / departure_delays: the feeder's arrival delay and the connecting train's
    departure delay at the hub, one per counted day where known. full_days: days with
    slack >= 0 (status made) and the feeder delay that day (None if unknown).
    late_days_made: made days on which the feeder was more than spare_min late (one
    decimal), as (day, feeder delay, departure delay)."""

    feeder_line: str
    connecting_line: str = ""
    hub: str
    n_days: int = Field(ge=0)
    spare_min: float
    required_min: float = 0.0
    buckets: list[FeederBucket]
    feeder_delays: list[float] = Field(default_factory=list)
    departure_delays: list[float] = Field(default_factory=list)
    full_days: list[tuple[date, float | None]] = Field(default_factory=list)
    late_days_made: list[tuple[date, float, float]] = Field(default_factory=list)


class WhatIfRow(BaseModel):
    """If the feeder were `feeder_delay_min` late, on how many of the counted days would the
    passenger still have had the required change time, given the connecting train's REAL
    departure delay that day: made iff planned_change + dep_delay - feeder_delay >=
    required change time. Next to it how often the feeder really was that late (UC-094):
    late_days of n_late_days = days with a known feeder delay of at least
    feeder_delay_min, or for the 0 row under ON_TIME_BELOW minutes."""

    feeder_delay_min: float
    made_days: int = Field(ge=0)
    n_days: int = Field(ge=0)
    late_days: int = Field(default=0, ge=0)
    n_late_days: int = Field(default=0, ge=0)


class ConnectionCheck(BaseModel):
    """One listed connection and its check.

    itinerary: the variant shown (most frequent destination arrival). change_days /
    change_made / change_missed: counted days of the change pattern over all its variants,
    without the days on which a train was cancelled (D-037). verdict: None = no verdict
    (fewer than min_days counted days, or a direct trip); no_verdict_reason then says why
    ("only 3 Saturdays of history (minimum 10)"). answer: the UC-088 answer of the shown
    variant over the counted days (Why sentences, plan B, tracks), None below min_days.
    feeder / what_if: None for a direct trip. cancelled_days: the days with a counted
    status on which a leg was cancelled (Ist-Daten FAELLT_AUS), left out of every count
    above and shown separately (D-037)."""

    itinerary: Itinerary
    day_type: DayType
    change_days: int = Field(ge=0)
    change_made: int = Field(ge=0)
    change_missed: int = Field(ge=0)
    p_miss: float | None = None
    verdict: str | None = None  # "safe" | "at_risk" | "risky" | None
    no_verdict_reason: str | None = None
    answer: TripAnswer | None = None
    plan_b: PlanB | None = None
    tracks: TrackInfo | None = None
    feeder: FeederEvidence | None = None
    what_if: list[WhatIfRow] = Field(default_factory=list)
    cancelled_days: list[DayReplay] = Field(default_factory=list)
    yardstick: str = "official"  # D-039: what the change is judged against (trip_answer)
    half_life_days: float | None = None  # D-040: recency weights of the answer (None = equal)
    reference_day: date | None = None  # D-040: the day the weights count back from
    timetable: str | None = None  # UC-101: the planned timetable the listing came from
    strict_missed: int = Field(default=0, ge=0)  # D-045: counted days with c < T (crisp)
    strict_share: float | None = None  # D-045: strict_missed / change_days (unweighted)
    strict_verdict: str | None = None  # D-045: crisp_decision(strict_share); None = no verdict


# ---------------------------------------------------------------------------- constants

WEEKEND_DAYS = (5, 6)  # date.weekday() of Saturday, Sunday
ON_TIME_BELOW = 1.0  # what-if row "on time": feeder under 1 min late (UC-094)
STEPS_BELOW = 3  # change-time card: 1-minute rows below the official minimum (UC-094)
WHAT_IF_STEPS = (0.0, 1.0, 2.0, 4.0, 6.0)  # feeder delay = spare + step (and 0), minutes
LONG_DISTANCE = ("IC", "ICN", "IR", "EC", "ICE", "EN", "NJ", "TGV", "RJ", "RJX", "PE", "EXT")
LAST_DEPARTURE = "23:59"  # the search window ends at the end of the operating day
TRACK_NOTE = "Tracks are planned tracks from the timetable; the actual platform may differ."
TRACK_NOTE_VARIES = (
    "Tracks are planned tracks from the timetable (the most frequent one; it varied between "
    "days); the actual platform may differ."
)
FOOTER = (
    "Verdict from past runs of the same trains at the same planned times (Ist-Daten, {month}). "
    "Official minimum transfer time and planned tracks from the HRDF timetable {year}. "
    "A student seminar prototype, not an official service."
)
NO_VERDICT_HEADLINE = "No verdict for this connection yet."
DIRECT_REASON = "direct train, no change to check"


# ---------------------------------------------------------------------------- day types


def day_type_of(travel_date: date) -> DayType:
    """Mon-Fri -> "weekday", Sat/Sun -> "weekend" (contract.WeekdayGroup values).

    Input: the travel date. Output: the day type whose past runs are the evidence."""
    return "weekend" if travel_date.weekday() in WEEKEND_DAYS else "weekday"


def _day_unit(days: list[date], day_type: DayType, n: int) -> str:
    """'weekdays' / 'weekday'; for the weekend 'Saturdays' or 'Sundays' if all `days` are
    that day, else 'weekend days' (singular for n == 1)."""
    if day_type == "weekday":
        one, many = "weekday", "weekdays"
    else:
        kinds = {d.weekday() for d in days}
        one, many = (
            ("Saturday", "Saturdays") if kinds == {5}
            else ("Sunday", "Sundays") if kinds == {6}
            else ("weekend day", "weekend days")
        )  # fmt: skip
    return one if n == 1 else many


# ---------------------------------------------------------------------------- search


def _pattern_key(it: Itinerary) -> tuple:
    """The change as identified at the hub (D-036 (3)): feeder line + train number + planned
    hub arrival, connecting line + train number + planned hub departure. A direct trip:
    line + train number + planned origin departure."""
    first = it.legs[0]
    if len(it.legs) == 1:
        return (first.line, first.train_no, first.planned_dep)
    second = it.legs[1]
    return (first.line, first.train_no, first.planned_arr,
            second.line, second.train_no, second.planned_dep)  # fmt: skip


def _patterns(itineraries: list[Itinerary]) -> list[list[Itinerary]]:
    """Itineraries grouped by `_pattern_key`, each group with the shown variant first (most
    days, ties: the finder's order, i.e. earlier departure / arrival)."""
    groups: dict[tuple, list[tuple[int, Itinerary]]] = {}
    for i, it in enumerate(itineraries):
        groups.setdefault(_pattern_key(it), []).append((i, it))
    return [
        [it for _, it in sorted(members, key=lambda m: (-m[1].n_days, m[0]))]
        for members in groups.values()
    ]


def _order(it: Itinerary) -> tuple:
    return (minutes_of(it.legs[0].planned_dep), minutes_of(it.planned_arrival), it.key)


def _merge_days(replays: list[list[DayReplay]]) -> list[DayReplay]:
    """One DayReplay per operating day over the variants of a pattern (shown variant
    first): the first counted replay of that day, else the shown variant's status."""
    by_day: dict[date, DayReplay] = {}
    for days in replays:
        for d in days:
            current = by_day.get(d.operating_day)
            if current is None or (d.counted and not current.counted):
                by_day[d.operating_day] = d
    return [by_day[k] for k in sorted(by_day)]


def search(
    query: PlannerQuery,
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
    hub_trips: pd.DataFrame | None = None,
    tracks: pd.DataFrame | None = None,
) -> list[ConnectionCheck]:
    """Offered connections from origin to destination departing at or after
    query.depart_after on query's day type: direct, and with one change at each study hub
    (config connections.hubs) other than origin / destination. Not-offered pairs are never
    returned. Sorted by planned departure, then arrival; at most query.max_results.
    `connections` must be annotated by `transfer.with_official` (t_pair, offered).
    Raises ValueError for unknown stops (find_stop).

    Built on `itinerary.find_itineraries` / `replay` / `plan_b` / `planned_tracks` and
    `trip_answer.trip_answer` (rules: module docstring, docs/methods.md §5.5). The tables
    are narrowed before the calls (arrivals at origin, destination and hubs; connection rows
    at the hubs whose departing run reaches the destination); every row those functions use
    for this trip is kept, so results equal the calls on the full tables.

    Inputs: query, ARRIVALS, annotated CONNECTIONS, vocabulary, study config, optional HRDF
    hub trips and HUB_TRACKS. Output: list of ConnectionCheck (times in minutes)."""
    origin = itin.find_stop(query.origin, arrivals)
    destination = itin.find_stop(query.destination, arrivals)
    if origin == destination:
        raise ValueError(f"origin and destination are the same stop ({origin!r})")
    day_type = day_type_of(query.travel_date)
    hubs = [h for h in config["connections"]["hubs"] if h not in (origin, destination)]
    a = arrivals.loc[arrivals["stop_name"].isin([origin, destination, *hubs])]
    reach = set(a.loc[a["stop_name"] == destination, "journey_id"].astype(str))
    c = connections.loc[
        connections["hub"].isin(hubs) & connections["dep_journey_id"].astype(str).isin(reach)
    ]
    runs = set(a["journey_id"].astype(str))
    if hub_trips is not None:
        hub_trips = hub_trips.loc[hub_trips["sjyid"].astype(str).isin(runs)]
    if tracks is not None:
        numbers = {itin.train_number(j).lstrip("0") for j in runs}
        tracks = tracks.loc[
            tracks["hub"].isin(hubs)
            & (
                tracks["journey_id"].astype(str).isin(runs)
                | tracks["trip_no"].astype(str).str.lstrip("0").isin(numbers)
            )
        ]
    found: list[tuple[TripQuestion, list[Itinerary]]] = []
    for hub in [None, *hubs]:
        q = TripQuestion(origin=origin, destination=destination, change_at=hub,
                         weekday_group=day_type, depart_from=query.depart_after,
                         depart_to=LAST_DEPARTURE)  # fmt: skip
        offered = [it for it in itin.find_itineraries(q, a, c, config) if it.offered]
        found += [(q, variants) for variants in _patterns(offered)]
    found.sort(key=lambda f: _order(f[1][0]))
    return [
        _check(q, variants, a, c, vocab, config, hub_trips, tracks)
        for q, variants in found[: query.max_results]
    ]


NEW_TIMETABLE_REASON = "new in the {year} timetable, no history yet"
FIRST_STOP_REASON = "the {line} starts at {stop}, where the measured data has no times"  # D-042
DAY_MINUTES = 24 * 60
MAX_SHIFT_MIN = 15  # D-042: largest planned-time move of the same trains (14 Dec 2026: 1-10 min)


def _hhmm(minutes: float) -> str:
    m = int(minutes) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def _match_key(it: Itinerary) -> tuple:
    """History match (UC-101): train numbers and planned times at the change (direct: train
    number and planned origin departure); lines are not compared (naming may differ)."""
    first = it.legs[0]
    if len(it.legs) == 1:
        return (first.train_no.lstrip("0"), first.planned_dep)
    second = it.legs[1]
    return (first.train_no.lstrip("0"), first.planned_arr, it.change_at,
            second.train_no.lstrip("0"), second.planned_dep)  # fmt: skip


def _trains_key(it: Itinerary) -> tuple:
    """D-042: the itinerary's train numbers and change station, without times."""
    return tuple(leg.train_no.lstrip("0") for leg in it.legs), it.change_at


def _times(it: Itinerary) -> list[int]:
    """Planned minutes at origin departure and destination arrival (and the hub arrival and
    departure of a change)."""
    first, last = it.legs[0], it.legs[-1]
    hhmm = [first.planned_dep, last.planned_arr]
    if len(it.legs) == 2:
        hhmm += [first.planned_arr, last.planned_dep]
    return [minutes_of(t) for t in hhmm]


def _shift_min(old: Itinerary, new: Itinerary) -> int:
    """D-042: the largest planned-time difference between two itineraries of the same trains
    (`_trains_key`), minutes."""
    return max(abs(a - b) for a, b in zip(_times(old), _times(new), strict=True))


def _moved(
    found: ConnectionCheck,
    it: Itinerary,
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
) -> ConnectionCheck:
    """D-042: the check of the same trains in the data window (`found`), moved to the planned
    itinerary `it` whose times differ by at most MAX_SHIFT_MIN minutes.

    Each history day keeps its delays (feeder arrival, connecting departure, destination
    arrival), so its real change time moves with the planned change time: actual_change_min
    + (it.planned_change_min - old planned change). Status and slack_min against the day's
    official minimum stay as measured. The answer, the late-feeder evidence and the what-if
    are computed again on `it`; plan B and planned tracks belong to the old timetable and
    are left out. The verdict rules (min_days, D-037) are unchanged: without a verdict in
    `found` there is none here."""
    old = found.itinerary
    two = len(it.legs) == 2
    shift = float(it.planned_change_min - old.planned_change_min) if two else 0.0  # type: ignore[operator]

    def move(d: DayReplay) -> DayReplay:
        update: dict = {}
        if d.actual_change_min is not None:
            update["actual_change_min"] = d.actual_change_min + shift
        if d.status == "made":
            update["caught"] = it.legs[-1]
        return d.model_copy(update=update)

    base = {"itinerary": it, "plan_b": None, "tracks": None, "feeder": None, "what_if": [],
            "cancelled_days": [move(d) for d in found.cancelled_days]}  # fmt: skip
    if found.answer is None:
        return found.model_copy(update={**base, "answer": None, "verdict": None,
                                        "p_miss": None})  # fmt: skip
    days = [move(d) for d in found.answer.days]
    q = found.answer.question.model_copy(update={"depart_from": it.legs[0].planned_dep})
    try:
        answer = trip_answer(q, it, days, vocab, config)
    except NoDataError:
        return found.model_copy(update={**base, "answer": None, "verdict": None, "p_miss": None})
    verdict = None if found.verdict is None else answer.decision
    if two:
        missed = vocab.summarizers[slack_words(config)]["missed"]
        counted = [d for d in days if d.counted]
        stick = yardstick(config)
        base["feeder"], base["what_if"] = _late_feeder(
            it,
            counted,
            arrivals,
            connections,
            missed,
            stick == "planned",
            trains=old,
            change=vocab.change_missed if stick == "change" else None,
        )
        if found.strict_verdict is not None:  # D-045: the strict count on the moved times
            k, share, word = strict_view(counted, it, config)
            base.update(strict_missed=k, strict_share=share, strict_verdict=word)
    return found.model_copy(update={
        **base, "verdict": verdict, "p_miss": answer.p_miss if two else None,
        "answer": answer if not two or verdict is not None else None,
    })  # fmt: skip


def planned_itineraries(
    query: PlannerQuery, timetable, origin: str, destination: str, names: dict[str, str],
    config: dict,
) -> list[Itinerary]:  # fmt: skip
    """UC-101: itineraries of the planned timetable on query.travel_date from origin to
    destination (stop names; `names`: stop number -> name): direct trains, and one change at
    a study hub with a planned gap in `connections.planned_gap_minutes` that the timetable
    offers (gap >= the official minimum of `timetable.minimum`). Departing at or after
    query.depart_after; sorted by departure, then arrival. Trips with a time after
    midnight are left out."""
    numbers = {v: k for k, v in names.items()}
    o, d = numbers.get(origin), numbers.get(destination)
    if o is None or d is None:
        return []
    day = timetable.on(query.travel_date)
    # times after midnight (>= 24:00) are left out: "HH:MM" legs cannot hold them, like the
    # history replay (trip_contract.Leg)
    late = (day["arr_min"].fillna(0) >= DAY_MINUTES) | (day["dep_min"].fillna(0) >= DAY_MINUTES)
    day = day.loc[~late]
    after = minutes_of(query.depart_after)
    at_o = day.loc[(day["stop"] == o) & day["dep_min"].notna() & (day["dep_min"] >= after)]
    at_d = day.loc[(day["stop"] == d) & day["arr_min"].notna()]
    out: list[Itinerary] = []

    def leg(row_from, row_to) -> Leg:
        return Leg(line=row_from.line, train_no=row_from.trip_no, from_stop=names[row_from.stop],
                   to_stop=names[row_to.stop], planned_dep=_hhmm(row_from.dep_min),
                   planned_arr=_hhmm(row_to.arr_min))  # fmt: skip

    direct = at_o.merge(at_d, on="trip_key", suffixes=("_o", "_d"))
    direct = direct.loc[direct["route_index_o"] < direct["route_index_d"]]
    for r in direct.itertuples(index=False):
        a = pd.Series({"line": r.line_o, "trip_no": r.trip_no_o, "stop": r.stop_o,
                       "dep_min": r.dep_min_o})  # fmt: skip
        b = pd.Series({"stop": r.stop_d, "arr_min": r.arr_min_d})
        legs = [leg(a, b)]
        out.append(Itinerary(key=itinerary_key(legs), legs=legs,
                             planned_arrival=legs[0].planned_arr, n_days=0))  # fmt: skip
    lo, hi = (float(x) for x in config["connections"]["planned_gap_minutes"])
    hub_numbers = timetable.transfer.get("hub_numbers", {})
    for hub in config["connections"]["hubs"]:
        h = hub_numbers.get(hub)
        if h is None or h in (o, d):
            continue
        at_h = day.loc[day["stop"] == h]
        first = at_o.merge(at_h.loc[at_h["arr_min"].notna()], on="trip_key", suffixes=("_o", "_h"))
        first = first.loc[first["route_index_o"] < first["route_index_h"]]
        second = at_h.loc[at_h["dep_min"].notna()].merge(at_d, on="trip_key", suffixes=("_h", "_d"))
        second = second.loc[second["route_index_h"] < second["route_index_d"]]
        if first.empty or second.empty:
            continue
        pairs = first.merge(second, how="cross", suffixes=("_1", "_2"))
        gap = pairs["dep_min_h_2"] - pairs["arr_min_h_1"]
        pairs = pairs.loc[(gap >= lo) & (gap <= hi) & (pairs["trip_key_1"] != pairs["trip_key_2"])]
        for r in pairs.itertuples(index=False):
            planned_gap = float(r.dep_min_h_2 - r.arr_min_h_1)
            required = timetable.minimum(hub, r.trip_no_o, r.admin_o, r.category_o,
                                         r.trip_no_h_2, r.admin_h_2, r.category_h_2)  # fmt: skip
            if required is None or required > planned_gap:
                continue  # not offered by the timetable
            legs = [
                Leg(line=r.line_o, train_no=r.trip_no_o, from_stop=origin, to_stop=hub,
                    planned_dep=_hhmm(r.dep_min_o), planned_arr=_hhmm(r.arr_min_h_1)),
                Leg(line=r.line_h_2, train_no=r.trip_no_h_2, from_stop=hub, to_stop=destination,
                    planned_dep=_hhmm(r.dep_min_h_2), planned_arr=_hhmm(r.arr_min_d)),
            ]  # fmt: skip
            out.append(Itinerary(key=itinerary_key(legs), legs=legs, change_at=hub,
                                 planned_change_min=planned_gap, required_min=required,
                                 offered=True, planned_arrival=legs[1].planned_arr,
                                 n_days=0))  # fmt: skip
    seen, unique = set(), []
    for it in sorted(out, key=_order):
        if it.key not in seen:
            seen.add(it.key)
            unique.append(it)
    return unique


def search_planned(
    query: PlannerQuery,
    timetable,
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
    hub_trips: pd.DataFrame | None = None,
    tracks: pd.DataFrame | None = None,
) -> list[ConnectionCheck]:
    """UC-101 (D-040): the connections of the planned timetable on query.travel_date, each
    matched to its history (`search` on the data window from MAX_SHIFT_MIN before "depart
    at"). Same trains and planned change times (`_match_key`): the history's check (verdict,
    evidence) is kept with the timetable's itinerary. Else the same trains and change station
    with planned times at most MAX_SHIFT_MIN minutes apart (D-042, the closest): the check
    is moved to the new times (`_moved`). A connection without either gets no verdict, with the
    reason: DIRECT_REASON for a direct train (never a verdict, D-037), FIRST_STOP_REASON if
    its first train starts at the origin (ARRIVALS hold no times at a train's first stop, so
    the history search cannot list it), else NEW_TIMETABLE_REASON. Inputs as `search` plus
    the `planned_trips.Timetable`."""
    origin = itin.find_stop(query.origin, arrivals)
    destination = itin.find_stop(query.destination, arrivals)
    pairs = arrivals[["stop_id", "stop_name"]].drop_duplicates()
    names = dict(zip(pairs["stop_id"].astype(str), pairs["stop_name"].astype(str), strict=True))
    planned = planned_itineraries(query, timetable, origin, destination, names, config)
    earlier = max(0, minutes_of(query.depart_after) - MAX_SHIFT_MIN)  # D-042: moved trains
    wide = query.model_copy(update={"max_results": 2 * query.max_results + 4,
                                    "depart_after": _hhmm(earlier)})  # fmt: skip
    found_all = search(wide, arrivals, connections, vocab, config, hub_trips, tracks)
    history = {_match_key(c.itinerary): c for c in found_all}
    by_trains: dict[tuple, list[ConnectionCheck]] = {}
    for c in found_all:
        by_trains.setdefault(_trains_key(c.itinerary), []).append(c)
    year = str(timetable.start.year + (1 if timetable.start.month == 12 else 0))
    at_origin = set(arrivals.loc[arrivals["stop_name"] == origin, "journey_id"].astype(str)
                    .map(itin.train_number).str.lstrip("0"))  # fmt: skip
    label = f"timetable {year}"
    stick = yardstick(config)
    out = []
    for it in planned[: query.max_results]:
        found = history.get(_match_key(it))
        if found is not None:
            out.append(found.model_copy(update={"itinerary": it, "timetable": label}))
            continue
        near = [c for c in by_trains.get(_trains_key(it), [])
                if _shift_min(c.itinerary, it) <= MAX_SHIFT_MIN]  # fmt: skip
        if near:
            best = min(near, key=lambda c: (_shift_min(c.itinerary, it), c.itinerary.key))
            moved = _moved(best, it, arrivals, connections, vocab, config)
            out.append(moved.model_copy(update={"timetable": label}))
            continue
        first = it.legs[0]
        reason = (
            DIRECT_REASON if len(it.legs) == 1
            else FIRST_STOP_REASON.format(line=first.line, stop=first.from_stop)
            if first.train_no.lstrip("0") not in at_origin
            else NEW_TIMETABLE_REASON.format(year=year)
        )  # fmt: skip
        out.append(ConnectionCheck(
            itinerary=it, day_type=day_type_of(query.travel_date), change_days=0,
            change_made=0, change_missed=0, no_verdict_reason=reason, yardstick=stick,
            timetable=label,
        ))  # fmt: skip
    return out


def strict_view(counted: list[DayReplay], it: Itinerary, config: dict
                ) -> tuple[int, float | None, str | None]:  # fmt: skip
    """D-045, the strict side of "Strict vs fuzzy connection": the crisp official rule on
    the counted days (cancelled days are already left out, D-037). A day is missed iff its
    actual change time is below the day's official minimum T (`fuzzy.change.crisp_missed`;
    a day without a change time counts by its replay status). Returns (k missed, k / n,
    `crisp.crisp_decision(k / n)` with the crisp baseline's thresholds); share and word are
    None without a counted day. Unweighted: every day counts once, as an official count."""
    n = len(counted)
    if not n:
        return 0, None, None
    k = 0
    for d in counted:
        req = d.required_min if d.required_min is not None else it.required_min
        if d.actual_change_min is not None and req is not None:
            k += int(d.actual_change_min < req)
        else:
            k += int(d.cancelled or d.status in MISSED_STATUSES)
    share = k / n
    return k, share, crisp_decision(share, config)


def _check(
    q: TripQuestion,
    variants: list[Itinerary],
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
    hub_trips: pd.DataFrame | None,
    tracks: pd.DataFrame | None,
) -> ConnectionCheck:
    """The ConnectionCheck of one change pattern (shown variant first)."""
    shown = variants[0]
    all_days = _merge_days([itin.replay(v, q, arrivals, connections, config, hub_trips)
                            for v in variants])  # fmt: skip
    cancelled = [d for d in all_days if d.counted and d.cancelled]  # D-037: not counted
    days = [d for d in all_days if not (d.counted and d.cancelled)]
    counted = [d for d in days if d.counted]
    n = len(counted)
    made = sum(d.status == "made" for d in counted)
    direct = len(shown.legs) == 1
    pb = None if direct else itin.plan_b(shown, q, arrivals, connections, config, tracks)
    tr = None if tracks is None else itin.planned_tracks(shown, all_days, tracks)
    answer: TripAnswer | None = None
    if n:
        try:
            answer = trip_answer(q, shown, days, vocab, config, pb, tr)
        except NoDataError:
            answer = None
    p_miss = None if direct or answer is None else answer.p_miss
    min_days = int((config.get("exact_trip") or {}).get("min_days", 10))
    unit = _day_unit([d.operating_day for d in counted], q.weekday_group, n)
    reason = None
    if direct:
        reason = DIRECT_REASON
    elif n < min_days:
        plural = _day_unit([d.operating_day for d in counted], q.weekday_group, 2)
        reason = (
            f"no {plural} of history (minimum {min_days})" if n == 0
            else f"only {n} {unit} of history (minimum {min_days})"
        )  # fmt: skip
    elif answer is None:
        reason = f"no measured arrival at {q.destination} on the {n} {unit} of history"
    missed = vocab.summarizers[slack_words(config)]["missed"]
    stick = yardstick(config)
    feeder, what_if = (
        (None, [])
        if direct
        else _late_feeder(shown, counted, arrivals, connections, missed, stick == "planned",
                          change=vocab.change_missed if stick == "change" else None)
    )  # fmt: skip
    k_strict, strict_share, strict_word = (
        (0, None, None) if direct or reason else strict_view(counted, shown, config)
    )
    return ConnectionCheck(
        itinerary=shown,
        day_type=q.weekday_group,
        change_days=n,
        change_made=made,
        change_missed=n - made,
        p_miss=p_miss,
        verdict=None if reason else answer.decision,  # type: ignore[union-attr]
        no_verdict_reason=reason,
        answer=answer if direct or not reason else None,
        plan_b=pb,
        tracks=tr,
        feeder=feeder,
        what_if=what_if,
        cancelled_days=cancelled,
        yardstick=stick,
        half_life_days=(config.get("exact_trip") or {}).get("half_life_days"),
        reference_day=ta.reference_day(config),
        strict_missed=k_strict,
        strict_share=strict_share,
        strict_verdict=strict_word,
    )


# ---------------------------------------------------------------------------- late feeder


def _hub_delays(
    it: Itinerary, days: list[date], arrivals: pd.DataFrame, connections: pd.DataFrame
) -> tuple[dict[date, float], dict[date, float]]:  # it: the trains looked up (lines, numbers)
    """Per counted day: the feeder's arrival delay at the hub (ARRIVALS `delay_min` of
    leg 1's train there) and the connecting train's departure delay at the hub
    (CONNECTIONS `dep_delay_min` of the leg 1 -> leg 2 row), minutes; days without a
    known value are left out."""
    first, second = it.legs
    hub = it.change_at
    wanted = set(days)
    rows = arrivals.loc[(arrivals["stop_name"] == hub) & (arrivals["line"] == first.line)]
    rows = rows.assign(_day=as_date(rows["operating_day"]))
    rows = rows.loc[rows["_day"].isin(wanted)]
    rows = rows.loc[rows["journey_id"].astype(str).map(itin.train_number) == first.train_no]
    feeder: dict[date, float] = {}
    for day, delay in zip(rows["_day"], rows["delay_min"].astype("float64"), strict=True):
        if day not in feeder and math.isfinite(delay):
            feeder[day] = float(delay)
    c = connections.loc[(connections["hub"] == hub) & (connections["arr_line"] == first.line)
                        & (connections["dep_line"] == second.line)]  # fmt: skip
    c = c.assign(_day=as_date(c["operating_day"]))
    c = c.loc[c["_day"].isin(wanted)]
    c = c.loc[
        (c["arr_journey_id"].astype(str).map(itin.train_number) == first.train_no)
        & (c["dep_journey_id"].astype(str).map(itin.train_number) == second.train_no)
    ]
    departure: dict[date, float] = {}
    for day, delay in zip(c["_day"], c["dep_delay_min"].astype("float64"), strict=True):
        if day not in departure and math.isfinite(delay):
            departure[day] = float(delay)
    return feeder, departure


def _tone(missed: Trapezoid | None, lo: float, hi: float, k: int) -> str:
    """Tone of the slack bucket [lo, hi) under the 'missed' word (UC-095): "good" if no
    slack in it is missed at all, "bad" if all of it is fully missed, else "warn". Without a
    word the UC-094 tones (1 min short warn, more bad)."""
    if missed is None:
        return "warn" if k == 1 else "bad"
    if float(np.asarray(missed(np.asarray(lo)))) == 0.0:
        return "good"
    if float(np.asarray(missed(np.asarray(hi)))) >= 1.0:
        return "bad"
    return "warn"


def _change_buckets(
    required: float,
    slacks: list[float],
    connecting: str,
    missed: Trapezoid | None = None,
    top: str = "official minimum",
) -> list[FeederBucket]:
    """Days by real change time (UC-094), bucketed on slack = real change - required so the
    top row equals the made days: '6 min or more (official minimum)' (slack >= 0), '5 to 6
    min', '4 to 5 min', '3 to 4 min' (STEPS_BELOW rows, none below 0 min), then 'under 3
    min' or, if the steps reach 0 min, 'the S52 had already left'. Tones follow the
    'missed' word if given (`_tone`; D-038: 5 to 6 min is good with 1 min grace)."""
    rows = [FeederBucket(label=f"{required:g} min or more ({top})",
                         days=sum(x >= 0 for x in slacks), tone="good")]  # fmt: skip
    k = 1
    while k <= STEPS_BELOW and required - k >= 0:
        lo, hi = required - k, required - k + 1
        rows.append(FeederBucket(label=f"{lo:g} to {hi:g} min",
                                 days=sum(-k <= x < -k + 1 for x in slacks),
                                 tone=_tone(missed, -k, -k + 1, k)))  # fmt: skip
        k += 1
    floor = required - k + 1
    label = f"under {floor:g} min" if floor > 0 else f"the {connecting} had already left"
    tone = "bad" if missed is None else _tone(missed, -math.inf, -k + 1, k)
    rows.append(FeederBucket(label=label, days=sum(x < -k + 1 for x in slacks), tone=tone))
    return rows


def _change_buckets_d045(
    planned: float, required: float, changes: list[float], connecting: str, change
) -> list[FeederBucket]:
    """D-045: days by real change time c around the official minimum T (soft edge w of the
    change membership): 'T + w min or more' (not missed), then 1-minute rows downwards
    (T to T + w: tight, partly missed; T - w to T: under the official minimum, mostly
    missed; below T - w: fully missed; at most STEPS_BELOW rows below T - w, none below
    0 min), then 'under x min' / 'the S52 had already left'. Tones from the membership at
    the bucket's ends: good if not missed at its lower end, bad if fully missed at its
    upper end, else warn. `planned` only labels the first row. changes: actual change
    times, minutes."""
    top = float(change.not_missed_from(required))
    full = float(change.fully_missed_below(required))

    def mu(x: float) -> float:
        return float(change(np.asarray(x), required))

    def tone(lo: float, hi: float) -> str:
        if mu(lo) == 0.0:
            return "good"
        return "bad" if mu(hi) >= 1.0 else "warn"

    first = f"{top:g} min or more"
    if planned >= top:
        first += f" (planned {planned:g})"
    rows = [FeederBucket(label=first, days=sum(x >= top for x in changes), tone="good")]
    hi = top
    while hi - 1.0 >= 0 and (hi - 1.0 >= full or full - (hi - 1.0) <= STEPS_BELOW):
        lo = hi - 1.0
        label = f"{lo:g} to {hi:g} min"
        if lo == required:
            label += " (official minimum or more)"
        rows.append(FeederBucket(label=label, days=sum(lo <= x < hi for x in changes),
                                 tone=tone(lo, hi)))  # fmt: skip
        hi = lo
    label = f"under {hi:g} min" if hi > 0 else f"the {connecting} had already left"
    rows.append(FeederBucket(label=label, days=sum(x < hi for x in changes),
                             tone=tone(-math.inf, hi)))  # fmt: skip
    return rows


def _late_feeder(
    it: Itinerary,
    counted: list[DayReplay],
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
    missed: Trapezoid | None = None,
    planned: bool = False,
    trains: Itinerary | None = None,
    change=None,
) -> tuple[FeederEvidence, list[WhatIfRow]]:
    """FeederEvidence (real change time) and the what-if rows of a two-leg pattern over
    its counted days.

    spare = planned change - official minimum (itinerary.required_min). Buckets: see
    `_change_buckets` (days with a known slack). late_days_made: made days with feeder
    delay > spare (one decimal) and a known departure delay.
    What-if (feeder delays 0, spare + 0/1/2/4/6, whole minutes, deduplicated): made iff
    planned change + departure delay - feeder delay >= the day's required minimum (the
    official T_pair of the day, else required_min), over the days with a known departure
    delay; next to it the days the feeder really was at least that late (row 0: under
    ON_TIME_BELOW min late), over the days with a known feeder delay. `trains`: the
    itinerary whose runs carry the delays, if not `it` (D-042: the same trains before their
    planned times moved). `change`: the D-045 membership (`Vocabulary.change_missed`): the
    buckets then follow it (`_change_buckets_d045`); the what-if stays on the official
    minimum."""
    first, second = it.legs
    assert it.planned_change_min is not None and it.required_min is not None
    required = float(it.required_min)
    spare = float(it.planned_change_min - it.required_min)
    feeder_d, dep_d = _hub_delays(trains or it, [d.operating_day for d in counted], arrivals,
                                  connections)  # fmt: skip
    slacks = [float(d.slack_min) for d in counted if d.slack_min is not None]
    grace = grace_of(missed)[0] if missed is not None else 0.0
    if planned:  # D-039: real change time against the planned change time
        p_min = float(it.planned_change_min)
        slacks = [float(d.actual_change_min) - p_min for d in counted
                  if d.actual_change_min is not None]  # fmt: skip
    late_made = [
        (d.operating_day, feeder_d[d.operating_day], dep_d[d.operating_day])
        for d in counted
        if d.status == "made"
        and d.operating_day in feeder_d
        and d.operating_day in dep_d
        and round(feeder_d[d.operating_day], 1) > spare
    ]
    feeder = FeederEvidence(
        feeder_line=first.line,
        connecting_line=second.line,
        hub=str(it.change_at),
        n_days=len(slacks),
        spare_min=spare,
        required_min=required,
        buckets=(
            _change_buckets(float(it.planned_change_min), slacks, second.line, missed, "as planned")
            if planned
            else _change_buckets_d045(
                float(it.planned_change_min),
                required,
                [
                    float(d.actual_change_min)
                    for d in counted
                    if d.actual_change_min is not None and not d.cancelled
                ],
                second.line,
                change,
            )
            if change is not None
            else _change_buckets(required, slacks, second.line, missed)
        ),  # fmt: skip
        feeder_delays=[feeder_d[d.operating_day] for d in counted if d.operating_day in feeder_d],
        departure_delays=[dep_d[d.operating_day] for d in counted if d.operating_day in dep_d],
        full_days=[
            (d.operating_day, feeder_d.get(d.operating_day)) for d in counted if d.status == "made"
        ],  # fmt: skip
        late_days_made=late_made,
    )
    known = [d for d in counted if d.operating_day in dep_d]
    delays = feeder.feeder_delays
    base = grace if planned else spare  # D-039: steps from the grace, else from the spare
    steps = sorted({max(0.0, _minutes(base + s)) for s in WHAT_IF_STEPS} | {0.0})
    rows = []
    for late in steps:
        made = sum(
            it.planned_change_min + dep_d[d.operating_day] - late
            >= (
                it.planned_change_min - grace
                if planned
                else (d.required_min if d.required_min is not None else it.required_min)
            )
            for d in known
        )
        often = sum(x >= late for x in delays) if late else sum(x < ON_TIME_BELOW for x in delays)
        rows.append(WhatIfRow(feeder_delay_min=late, made_days=made, n_days=len(known),
                              late_days=often, n_late_days=len(delays)))  # fmt: skip
    return feeder, rows


# ---------------------------------------------------------------------------- view models


@lru_cache(maxsize=1)
def _late_from() -> float:
    """Where `late` starts to rise (config/vocabulary.yaml arrival_delay_minutes), minutes."""
    late = load_vocabulary(VOCAB_PATH).summarizers["arrival_delay_minutes"]["late"]
    return float(late.a)  # type: ignore[arg-type]


def _period(checks: list[ConnectionCheck]) -> tuple[date, date]:
    """Data period of the evidence: the answers' provenance, else the study config's."""
    for c in checks:
        if c.answer is not None:
            lo, hi = c.answer.provenance.period.split("..")
            return date.fromisoformat(lo.strip()), date.fromisoformat(hi.strip())
    period = _default_study_config()["data"]["period"]
    return date.fromisoformat(str(period["start"])), date.fromisoformat(str(period["end"]))


def _month(checks: list[ConnectionCheck], fmt: str) -> str:
    """'October' / 'October 2026' / 'Oct 2026' (strftime `fmt`) of the data period; over
    several months of one year 'September to December 2026' / 'Sep to Dec 2026' /
    'September to December' (D-041), across years 'Dec 2026 to Jan 2027'."""
    lo, hi = _period(checks)
    if (lo.year, lo.month) == (hi.year, hi.month):
        return lo.strftime(fmt)
    if lo.year == hi.year:
        return f"{lo.strftime(fmt.replace(' %Y', ''))} to {hi.strftime(fmt)}"
    return f"{lo.strftime(fmt)} to {hi.strftime(fmt)}"


def _in_month(checks: list[ConnectionCheck], fmt: str) -> str:
    """'in October 2026', or 'from September to December 2026' over several months."""
    lo, hi = _period(checks)
    one = (lo.year, lo.month) == (hi.year, hi.month)
    return f"{'in' if one else 'from'} {_month(checks, fmt)}"


def _footer(checks: list[ConnectionCheck]) -> str:
    lo, _ = _period(checks)
    return FOOTER.format(month=_month(checks, "%b %Y"), year=lo.year)


def line_kind(line: str) -> str:
    """'long' for long-distance lines (IC, IR, EC, ICE, ... by the letters before the
    number), else 'regional' (S, R, RE, ...)."""
    m = re.match(r"[A-Za-z]+", line.strip())
    return "long" if m and m.group(0).upper() in LONG_DISTANCE else "regional"


def _line(leg) -> dict:
    return {"label": leg.line, "kind": line_kind(leg.line)}


def _duration(it: Itinerary) -> str:
    """Planned origin departure to destination arrival: '1 h 35', '48 min'."""
    total = minutes_of(it.planned_arrival) - minutes_of(it.legs[0].planned_dep)
    hours, minutes = divmod(total, 60)
    return f"{hours} h {minutes:02d}" if hours else f"{minutes} min"


def _changes(it: Itinerary) -> str:
    return "direct" if len(it.legs) == 1 else "1 change"


def _verdict(check: ConnectionCheck) -> dict | None:
    if check.verdict is None:
        return None
    return {"word": check.verdict, "label": DECISION_LABEL[check.verdict],
            "color": DECISION_COLOR[check.verdict]}  # fmt: skip


STRICT_RULE = "official minimum"  # D-045: the strict view's name (not a claim on SBB's method)


def _strict(check: ConnectionCheck) -> dict | None:
    """D-045, the strict side next to the fuzzy verdict: {word, label, color, caption, text}
    or None without a strict verdict. caption: 'strict (official minimum 6 min): under it on
    2 of 20 weekdays'; text: the sentence for the detail. Numbers are fields of the check:
    strict_missed of change_days, strict_share, strict_verdict."""
    if check.strict_verdict is None or check.strict_share is None:
        return None
    word, it, n = check.strict_verdict, check.itinerary, check.change_days
    unit = _counted_unit(check, n)
    req = f"official minimum {it.required_min:g} min" if it.required_min is not None else (
        STRICT_RULE
    )  # fmt: skip
    k = check.strict_missed
    caption = f"strict ({req}): under it on {k} of {n} {unit}"
    text = (
        f"Strict view ({req}): a day counts as missed if you had less than the official "
        f"minimum, else as made. Under it on {k} of {n} {unit} = {check.strict_share:.2f} → "
        f"{DECISION_LABEL[word]}."
    )
    if word != check.verdict:
        text += (
            f" The fuzzy verdict ({DECISION_LABEL[str(check.verdict)]}) differs: it gives the "
            "official minimum a soft edge of 1 min (1 min or more short counts as missed, "
            "exactly at the minimum as half missed, 1 min or more above as made), and recent "
            "days weigh more."
        )
    return {"word": word, "label": DECISION_LABEL[word], "color": DECISION_COLOR[word],
            "caption": caption, "text": text}  # fmt: skip


def _counted_unit(check: ConnectionCheck, n: int) -> str:
    days = [] if check.answer is None else [d.operating_day for d in check.answer.counted_days()]
    return _day_unit(days, check.day_type, n)


def _cancelled_train(check: ConnectionCheck) -> str:
    """'the IC81' if every cancelled day was a cancelled connecting train (a replay with a
    plan B: the feeder ran), 'the RE' for a direct trip, else 'a train'."""
    legs = check.itinerary.legs
    if len(legs) == 1:
        return f"the {legs[0].line}"
    if all(d.status == "missed_plan_b" for d in check.cancelled_days):
        return f"the {legs[1].line}"
    return "a train"


def _cancel_caption(check: ConnectionCheck) -> str:
    """'; IC81 cancelled on 1 more weekday (not counted)' or '' without a cancelled day
    (D-037)."""
    k = len(check.cancelled_days)
    if not k:
        return ""
    unit = _day_unit([d.operating_day for d in check.cancelled_days], check.day_type, k)
    train = _cancelled_train(check).removeprefix("the ")
    return f"; {train} cancelled on {k} more {unit} (not counted)"


def _cancel_sentence(check: ConnectionCheck) -> str:
    """' The IC81 was cancelled on 1 more weekday (13 Oct); cancelled days are not counted.'
    or '' (D-037). Up to three dates are named."""
    k = len(check.cancelled_days)
    if not k:
        return ""
    unit = _day_unit([d.operating_day for d in check.cancelled_days], check.day_type, k)
    train = _cancelled_train(check)
    days = [d.operating_day for d in check.cancelled_days]
    when = f" ({', '.join(f'{d.day} {d:%b}' for d in days)})" if k <= 3 else ""
    return (
        f" {train[0].upper()}{train[1:]} was cancelled on {k} more {unit}{when}; "
        "cancelled days are not counted."
    )


def _need(check: ConnectionCheck) -> str:
    """The change time the days are judged against (UC-094): 'the official 6 minutes', or
    'the official minimum change time' if it differed between the counted days
    (`trip_answer.time_needed`)."""
    it = check.itinerary
    if check.answer is not None:
        return time_needed(check.answer.question, it, check.answer.days)
    req = float(it.required_min or 0.0)
    return f"the official {req:g} minute" + ("" if req == 1 else "s")


def _need_short(check: ConnectionCheck) -> str:
    """'the official 6 min' (caption form of `_need`)."""
    return re.sub(r" minutes?$", " min", _need(check))


def _planned(check: ConnectionCheck) -> bool:
    return check.yardstick == "planned" and len(check.itinerary.legs) == 2


def _change(check: ConnectionCheck) -> bool:
    """D-045: the change membership, the official rule c < T with a soft edge around T."""
    return check.yardstick == "change" and len(check.itinerary.legs) == 2


def _anchored(check: ConnectionCheck) -> bool:
    """A verdict read against the planned change time (D-039 planned or D-045 change): the
    fuzzy headline, the cluster graph and the planned-time day table."""
    return _planned(check) or _change(check)


def _kept(check: ConnectionCheck) -> tuple[int, int]:
    """D-039: (counted, not cancelled days with at least planned - grace minutes, counted
    days); as `trip_answer.planned_count_sentence`."""
    ans = check.answer
    if ans is None:
        return 0, check.change_days
    counted = ans.counted_days()
    if _change(check):  # D-045: not missed from T + w
        cm = _vocabulary().change_missed
        req0 = check.itinerary.required_min
        kept = sum(1 for d in counted if not d.cancelled and d.actual_change_min is not None
                   and (d.required_min if d.required_min is not None else req0) is not None
                   and d.actual_change_min >= cm.not_missed_from(
                       d.required_min if d.required_min is not None else req0))  # fmt: skip
        return kept, len(counted)
    grace, _ = _grace(check)
    planned = float(check.itinerary.planned_change_min)  # type: ignore[arg-type]
    kept = sum(1 for d in counted if not d.cancelled and d.actual_change_min is not None
               and d.actual_change_min - planned >= -grace)  # fmt: skip
    return kept, len(counted)


def _change_sentences(check: ConnectionCheck) -> list:
    """The answer's change explanations (quantified first if it passed, then the count)."""
    if check.answer is None:
        return []
    return [e for e in check.answer.explanations
            if e.summarizer.startswith(("connection_slack", CHANGE_WORD))]  # fmt: skip


def _caption(check: ConnectionCheck) -> str:
    """UC-094: 'at least the official 6 min on 20 of 20 weekdays', 'under the official 6 min
    on 17 of 20 weekdays', plus '; IC81 cancelled on 1 more weekday (not counted)' (D-037);
    direct 'direct train, no change to check; ran on 20 weekdays'; or the no-verdict
    reason."""
    n = check.change_days
    unit = _counted_unit(check, n)
    if len(check.itinerary.legs) == 1:
        ran = f"; ran on {n} {unit}" if n else ""
        return f"{DIRECT_REASON}{ran}{_cancel_caption(check)}"
    if check.verdict is None:
        return check.no_verdict_reason or ""
    if _anchored(check):  # D-039 / D-045: 'planned 12 min on most weekdays' / '... 15 of 19'
        planned = f"planned {check.itinerary.planned_change_min:g} min"
        fuzzy = _fuzzy(check)
        if fuzzy is not None and _change(check):  # D-053: the plan does not vary by day
            return fuzzy["caption"]
        if fuzzy is not None:  # only fuzzy (Nikhil, 12 Dec 2026)
            sep = ", " if check.verdict == "risky" else " "
            return f"{planned}{sep}{fuzzy['caption']}"
        k, n = _kept(check)
        return f"{planned} on {k} of {n} {unit}"
    need = _need_short(check)
    if check.change_missed == 0:
        return f"at least {need} on {check.change_made} of {n} {unit}{_cancel_caption(check)}"
    return f"under {need} on {check.change_missed} of {n} {unit}{_cancel_caption(check)}"


RISK_WORD = {"at_risk": "sometimes", "risky": "often"}  # the verdict's own fuzzy set
RECENT_MIN_DAYS = 5  # D-040: days needed inside and before the "recently" span


def _check_config(check: ConnectionCheck) -> dict:
    """The study config with the check's own recency weights (D-040) and yardstick (D-039 /
    D-045), so the view recomputes exactly what the answer used."""
    config = _default_study_config()
    trip = {**(config.get("exact_trip") or {}), "half_life_days": check.half_life_days,
            "yardstick": check.yardstick}  # fmt: skip
    if check.reference_day is not None:
        trip["window"] = {**(trip.get("window") or {}), "end": check.reference_day}
    return {**config, "exact_trip": trip}


def _stats_of(check: ConnectionCheck):
    """(trip_answer._stats of the check's answer under its own config, that config)."""
    config = _check_config(check)
    assert check.answer is not None
    s = ta._stats(check.itinerary, check.answer.days, _vocabulary(), slack_words(config),
                  yardstick(config), config)  # fmt: skip
    return s, config


def _recent_note(check: ConnectionCheck) -> str | None:
    """D-040: 'Recently better: safe in the last 4 weeks.' / 'Recently worse: ...' when the
    verdict on only the last `exact_trip.recent_days` days (unweighted) differs from the
    weighted verdict; needs >= RECENT_MIN_DAYS counted days inside and before that span."""
    ans = check.answer
    if ans is None or check.verdict is None or check.reference_day is None:
        return None
    if len(check.itinerary.legs) == 1:
        return None
    recent = int((_default_study_config().get("exact_trip") or {}).get("recent_days") or 0)
    if not recent:
        return None
    s, config = _stats_of(check)
    ref = check.reference_day
    inside = np.array([(ref - d.operating_day).days < recent for d in ans.counted_days()])
    if inside.sum() < RECENT_MIN_DAYS or (~inside).sum() < RECENT_MIN_DAYS:
        return None
    word = decide(float(np.mean(s.mu_miss[inside])), decision_sets(config))
    if word == check.verdict:
        return None
    better = CAUTION.index(word) < CAUTION.index(check.verdict)
    span = f"the last {recent // 7} weeks" if recent % 7 == 0 else f"the last {recent} days"
    return f"Recently {'better' if better else 'worse'}: {DECISION_LABEL[word].lower()} in {span}."


def _fuzzy(check: ConnectionCheck) -> dict | None:
    """The fuzzy summary of a planned-yardstick change (Nikhil, 12 Dec 2026: headline and
    caption only fuzzy). Keys: headline, caption, thin.

    Safe: 'On most weekdays you get the planned 13 minutes to change at Bern.' (core
    quantifier of the highest truth on 1 - p_miss). At risk: '..., but sometimes you lose
    several minutes of it.' Risky: 'At Bern you often lose several of the planned 6 minutes
    to change.' 'sometimes' / 'often' are the verdict's decision sets read as words (the
    membership of p_miss in the chosen set is the highest; methods §5), so the sentence and
    the verdict come from the same fuzzy set. thin: the 'most weekdays' part does not pass
    truth >= beta and the evidence check (`trip_answer._quantified`, as the Why sentences).
    None without an answer."""
    ans, it = check.answer, check.itinerary
    if ans is None or check.p_miss is None or it.planned_change_min is None:
        return None
    hub, planned = str(it.change_at), float(it.planned_change_min)
    if _change(check):
        return _fuzzy_change(check)
    if check.verdict == "risky":
        return {
            "headline": f"At {hub} you often lose several of the planned "
            f"{ta._minute_text(planned)} to change.",
            "caption": "often several min less",
            "thin": False,
        }
    vocab = _vocabulary()
    s, config = _stats_of(check)
    q_keep, _ = _best_quantifier(1.0 - check.p_miss, vocab)
    kept = ta.planned_quantifier_sentence(ans.question, hub, q_keep, planned)
    thin = (
        ta._quantified(
            1.0 - check.p_miss,
            1.0 - s.mu_miss,
            s.miss_days,
            lambda q: q,
            "",
            "",
            vocab,
            config,
            s.w_miss,
        )
        is None
    )
    caption = _on_days(check, q_keep)
    word = RISK_WORD.get(str(check.verdict))
    if word is None:  # safe
        return {"headline": kept, "caption": caption, "thin": thin}
    return {
        "headline": f"{kept[:-1]}, but {word} you lose several minutes of it.",
        "caption": f"{caption}, {word} several min less",
        "thin": thin,
    }


def _fuzzy_change(check: ConnectionCheck) -> dict | None:
    """D-045: the fuzzy summary of a change-rule verdict. Safe: 'On most weekdays you have
    enough time to change at Bern.' (core quantifier of the highest truth on 1 - p_miss, the
    share of days with enough time under the change membership). At risk: '..., but
    sometimes too little.' Risky: 'At Bern you often have too little time to change.'
    ('sometimes' / 'often' read the verdict's decision set as a word, as `_fuzzy`). thin: the
    quantified part does not pass truth >= beta and the evidence check."""
    ans, it = check.answer, check.itinerary
    assert ans is not None and check.p_miss is not None
    hub = str(it.change_at)
    if check.verdict == "risky":
        return {"headline": f"At {hub} you often have too little time to change.",
                "caption": "often too little time", "thin": False}  # fmt: skip
    vocab = _vocabulary()
    s, config = _stats_of(check)
    q, _ = _best_quantifier(1.0 - check.p_miss, vocab)
    base = f"{ta._on(ans.question, q)} you have enough time to change at {hub}"
    thin = ta._quantified(1.0 - check.p_miss, 1.0 - s.mu_miss, s.miss_days, lambda x: x, "", "",
                          vocab, config, s.w_miss) is None  # fmt: skip
    caption = f"enough time {_on_days(check, q)}"
    word = RISK_WORD.get(str(check.verdict))
    if word is None:
        return {"headline": f"{base}.", "caption": caption, "thin": thin}
    return {"headline": f"{base}, but {word} too little.",
            "caption": f"{caption}, {word} too little", "thin": thin}  # fmt: skip


def _on_days(check: ConnectionCheck, q: str) -> str:
    """'on most weekdays', 'on about half of the weekdays' (as the Why sentences)."""
    counted = [] if check.answer is None else check.answer.counted_days()
    days = _day_unit([d.operating_day for d in counted], check.day_type, 2)
    if q == "about_half":
        return f"on about half of the {days}"
    return f"on {QUANTIFIER_TEXT.get(q, q.replace('_', ' ')).lower()} {days}"


def _track_pair(t: TrackInfo | None) -> str | None:
    """'planned track 13 → 12', one side only '... 13 (arrival)', None if unknown."""
    if t is None or not (t.arrival_track or t.departure_track):
        return None
    if t.arrival_track and t.departure_track:
        return f"planned track {t.arrival_track} → {t.departure_track}"
    if t.arrival_track:
        return f"planned track {t.arrival_track} (arrival)"
    return f"planned track {t.departure_track} (departure)"


def _change_text(check: ConnectionCheck) -> str | None:
    it = check.itinerary
    if len(it.legs) == 1:
        return None
    text = (
        f"Change at {it.change_at} · {it.planned_change_min:g} min "
        f"(official minimum {it.required_min:g})"
    )
    tracks = _track_pair(check.tracks)
    return text + (f" · {tracks}" if tracks else "")


def _change_times(it: Itinerary) -> dict:
    """UC-108: {change_at, change_arr, change_dep} of a one-change trip (planned times at the
    hub), all None for a direct trip."""
    if len(it.legs) == 1:
        return {"change_at": None, "change_arr": None, "change_dep": None}
    return {"change_at": it.legs[0].to_stop, "change_arr": it.legs[0].planned_arr,
            "change_dep": it.legs[1].planned_dep}  # fmt: skip


def _fuzzy_parts(check: ConnectionCheck) -> dict | None:
    """UC-108: the parts of "Q of the R days are S" behind a planned-yardstick verdict, for
    the detail's Q / R / verdict expanders. Keys: q {share (1 - p_miss, the weighted share
    of days that kept the planned time), word (core quantifier of the highest truth, as the
    headline), label, truth}, r {n (counted days), unit, period ('12 Sep – 6 Dec 2026'),
    cancelled (days left out, D-037), half_life_days (D-040; None = equal weights)},
    p_miss. None without a planned-yardstick verdict."""
    if not _anchored(check) or check.answer is None or check.p_miss is None:
        return None
    if check.verdict is None:
        return None
    share = 1.0 - float(check.p_miss)
    word, truth = _best_quantifier(share, _vocabulary())
    lo, hi = _period([check])
    n = check.change_days
    return {
        "q": {
            "share": share,
            "word": word,
            "label": QUANTIFIER_TEXT.get(word, word),
            "truth": float(truth),
            "what": "had enough time to change"
            if _change(check)
            else "kept the planned change time",
        },  # fmt: skip
        "r": {
            "n": n,
            "unit": _counted_unit(check, n),
            "period": f"{lo.day} {lo:%b} – {hi.day} {hi:%b %Y}",
            "cancelled": len(check.cancelled_days),
            "half_life_days": check.half_life_days,
        },  # fmt: skip
        "p_miss": float(check.p_miss),
    }


def _stops(query: PlannerQuery, checks: list[ConnectionCheck]) -> tuple[str, str]:
    """Resolved origin / destination names (from the itineraries), else as typed."""
    if checks:
        legs = checks[0].itinerary.legs
        return legs[0].from_stop, legs[-1].to_stop
    return query.origin, query.destination


def _day_words(day_type: DayType) -> str:
    return "weekdays" if day_type == "weekday" else "weekend days"


def list_view_model(query: PlannerQuery, checks: list[ConnectionCheck]) -> dict:
    """The connection list. Keys:
    header (str), day_note (str), empty_note (str | None), footer (str),
    cards: list of {key, dep, arr, duration, changes, lines: [{label, kind}],
    change_text (str | None), change_at / change_arr / change_dep (hub, planned arrival and
    departure there, HH:MM; None for a direct trip; UC-108: places the change on the card's
    time line), verdict: {word, label, color} | None, verdict_caption (str), strict:
    {word, label, color, caption, text} | None (D-045: the crisp official-minimum view)}.
    kind: "regional" (S, R, RE, ...) | "long" (IC, IR, EC, ICE, ...). Every number shown is a
    field of the ConnectionCheck (faithfulness test as render.answer_view_model)."""
    origin, destination = _stops(query, checks)
    day_type = day_type_of(query.travel_date)
    month = _month(checks, "%B %Y")
    travel = f"{query.travel_date:%a} {query.travel_date.day} {query.travel_date:%b %Y}"
    hubs = list(_default_study_config()["connections"]["hubs"])
    hub_text = ", ".join(hubs[:-1]) + f" or {hubs[-1]}" if len(hubs) > 1 else "".join(hubs)
    cards = [
        {
            "key": c.itinerary.key,
            "dep": c.itinerary.legs[0].planned_dep,
            "arr": c.itinerary.planned_arrival,
            "duration": _duration(c.itinerary),
            "changes": _changes(c.itinerary),
            "lines": [_line(leg) for leg in c.itinerary.legs],
            "change_text": _change_text(c),
            **_change_times(c.itinerary),
            "verdict": _verdict(c),
            "verdict_caption": _caption(c),
            "strict": _strict(c),
        }
        for c in checks
    ]
    return {
        "header": (
            f"{origin} → {destination} · {query.travel_date:%A} ({day_type}) · "
            f"from {query.depart_after}"
        ),
        "day_note": (
            f"Connections of the {label} on {travel}; verdicts from past runs of the same "
            f"trains on {month} {_day_words(day_type)}."
            if (label := next((c.timetable for c in checks if c.timetable), None))
            else f"Connections as they ran on {month} {_day_words(day_type)}, not yet from the "
            f"timetable of {travel}."
        ),
        "empty_note": None
        if checks
        else (
            f"No offered connection from {origin} to {destination} from {query.depart_after} "
            f"on {month} {_day_words(day_type)}, direct or with one change at {hub_text}."
        ),  # fmt: skip
        "footer": _footer(checks),
        "cards": cards,
    }


def _to_change(need: str, hub: str) -> str:
    """'the official 6 minutes to change at Bern'; without a number '... at Bern'."""
    return f"{need} to change at {hub}" if any(c.isdigit() for c in need) else f"{need} at {hub}"


def _headline(check: ConnectionCheck) -> str:
    """UC-094: 'On all 20 weekdays in October you had at least the official 6 minutes to
    change at Bern.' / 'On 17 of 20 weekdays in October you had less than the official 6
    minutes to change at Bern.', plus the cancelled days (D-037); direct 'No change on this
    trip. The RE ran on 11 weekdays in October.'"""
    n, it = check.change_days, check.itinerary
    unit = _counted_unit(check, n)
    month = _in_month([check], "%B")
    cancelled = _cancel_sentence(check)
    if len(it.legs) == 1:
        ran = f" The {it.legs[0].line} ran on {n} {unit} {month}." if n else ""
        return f"No change on this trip.{ran}{cancelled}"
    if check.verdict is None:
        return NO_VERDICT_HEADLINE
    if _anchored(check) and _fuzzy(check) is not None:  # D-039 / D-045: only fuzzy
        return _fuzzy(check)["headline"]
    need = _to_change(_need(check), str(it.change_at))
    if check.change_missed == 0:
        span = f"all {n} {unit}" if n > 1 else f"1 of 1 {unit}"
        return f"On {span} {month} you had at least {need}.{cancelled}"
    return f"On {check.change_missed} of {n} {unit} {month} you had less than {need}.{cancelled}"


VERDICT_NOTE = "Judged by {rule}. The data shows how much time you had, not whether you made it."


@lru_cache(maxsize=1)
def _vocabulary() -> Vocabulary:
    return load_vocabulary(VOCAB_PATH)


def _grace(check: ConnectionCheck) -> tuple[float, float]:
    """(grace, full) of the 'missed' word the check's answer was computed with (its change
    sentences name it, e.g. 'connection_slack_grace_minutes:missed'), else of the study
    config's `exact_trip.slack_words` (D-038)."""
    attr = None
    if check.answer is not None:
        attr = next((e.summarizer.split(":")[0] for e in check.answer.explanations
                     if e.summarizer.endswith(":missed")), None)  # fmt: skip
    attr = attr or slack_words(_default_study_config())
    if attr == CHANGE_WORD or (check.answer is None and _change(check)):  # D-045
        w = float(_vocabulary().change_missed.width_min)  # relative to T: not missed from +w
        return -w, w
    return grace_of(_vocabulary().summarizers[attr]["missed"])


def _verdict_note(check: ConnectionCheck) -> str | None:
    """'Judged by the official minimum change time with 1 min grace: up to 1 min short
    counts as made, 3 or more min short as missed, in between partly. The data shows how
    much time you had, not whether you made it.' under a change verdict (UC-094, D-038;
    without grace only 'Judged by the official minimum change time. ...'), else None."""
    if _anchored(check) and check.verdict is not None:  # D-039 / D-045: rule in the expander
        notes = [_recent_note(check)]  # D-040
        fuzzy = _fuzzy(check)
        if fuzzy is not None and fuzzy["thin"]:
            n = check.change_days
            notes.append(
                f"Based on only {n} {_counted_unit(check, n)} of history, so this is a rough guide."
            )
        return " ".join(x for x in notes if x) or None
    if check.verdict is None or len(check.itinerary.legs) == 1:
        return None
    own = _need(check).startswith("your ")
    rule = "your change time" if own else "the official minimum change time"
    grace, full = _grace(check)
    if grace > 0:
        rule += (
            f" with {grace:g} min grace: up to {grace:g} min short counts as made, {full:g} "
            "or more min short as missed, in between partly"
        )
    return VERDICT_NOTE.format(rule=rule)


def _plan_b_line(check: ConnectionCheck) -> str | None:
    """'Missed the IR16? Next train to Zürich HB: 07:38 (IR35, planned track 50), arrives
    09:06 (+12 min).' or '..., arrives 15:58, 8 min earlier.' (UC-097: the next train to the
    destination, whatever its line)."""
    pb = check.plan_b
    if pb is None or len(check.itinerary.legs) < 2:
        return None
    missed = check.itinerary.legs[1].line
    track = f", planned track {pb.planned_track}" if pb.planned_track else ""
    if pb.extra_min < 0:
        timing = f", {-pb.extra_min:g} min earlier"
    elif pb.extra_min == 0:
        timing = ", on time"
    else:
        timing = f" ({pb.extra_min:+g} min)"
    return (
        f"Missed the {missed}? Next train to {pb.leg.to_stop}: {pb.leg.planned_dep} "
        f"({pb.leg.line}{track}), arrives {pb.leg.planned_arr}{timing}."
    )


def _timeline(check: ConnectionCheck) -> list[dict]:
    it, t = check.itinerary, check.tracks
    first, last = it.legs[0], it.legs[-1]
    rows = [{"time": first.planned_dep, "stop": first.from_stop, "line": _line(first),
             "detail": f"to {first.to_stop}", "kind": "start"}]  # fmt: skip
    if len(it.legs) == 2:
        second = it.legs[1]
        arr_track = t.arrival_track if t is not None else None
        dep_track = t.departure_track if t is not None else None
        rows.append({"time": first.planned_arr, "stop": first.to_stop, "line": None,
                     "detail": f"arrive on planned track {arr_track}" if arr_track else "",
                     "kind": "arrive"})  # fmt: skip
        detail = f"to {second.to_stop}"
        if dep_track:
            detail = f"from planned track {dep_track}, {detail}"
        rows.append({"time": second.planned_dep, "stop": second.from_stop,
                     "line": _line(second), "detail": detail, "kind": "depart"})  # fmt: skip
    rows.append({"time": last.planned_arr, "stop": last.to_stop, "line": None, "detail": "",
                 "kind": "end"})  # fmt: skip
    return rows


def _change_box(check: ConnectionCheck) -> dict | None:
    it = check.itinerary
    if len(it.legs) == 1:
        return None
    if _anchored(check):  # D-039 / D-045
        text = (
            f"{it.planned_change_min:g} min planned (official minimum {it.required_min:g}). "
            f"Any delay of the {it.legs[0].line} cuts into it."
        )
        pair = _track_pair(check.tracks)
        if pair:
            text += f" {pair[0].upper()}{pair[1:]}."
        return {"title": f"Change at {it.change_at} · {it.planned_change_min:g} min", "text": text}
    spare = float(it.planned_change_min - it.required_min)  # type: ignore[operator]
    to_spare = (
        "so no minute to spare" if spare <= 0
        else f"so {spare:g} min to spare"
    )  # fmt: skip
    text = f"Official minimum {it.required_min:g} min, {to_spare}."
    feeder, connecting = it.legs[0].line, it.legs[1].line
    if spare <= 0:
        text += f" Any delay of the {feeder} cuts into these {it.planned_change_min:g} minutes."
    else:
        text += (
            f" If the {feeder} arrives more than {spare:g} min late and the {connecting} leaves "
            f"on time, you have less than the official {it.required_min:g} minutes."
        )
    pair = _track_pair(check.tracks)
    if pair:
        text += f" {pair[0].upper()}{pair[1:]}."
    return {"title": f"Change at {it.change_at} · {it.planned_change_min:g} min", "text": text}


def _track_note(check: ConnectionCheck) -> str | None:
    t, pb = check.tracks, check.plan_b
    shown = (t is not None and bool(t.arrival_track or t.departure_track)) or (
        pb is not None and bool(pb.planned_track)
    )
    if not shown:
        return None
    return TRACK_NOTE_VARIES if t is not None and t.varies else TRACK_NOTE


def _days_text(k: int) -> str:
    return f"{k} day" if k == 1 else f"{k} days"


def _delay_word(x: float) -> str:
    """'2.1 min late', '1.0 min early', 'on time' (one decimal)."""
    r = round(x, 1)
    if r == 0:
        return "on time"
    return f"{abs(r):.1f} min {'late' if r > 0 else 'early'}"


def _delay_span(values: list[float]) -> str:
    """'0.0 to 4.6 min late', '1.0 min early to 4.6 min late', '1.4 min late' (one
    decimal)."""
    lo, hi = round(min(values), 1), round(max(values), 1)
    if lo == hi:
        return _delay_word(lo)
    if lo >= 0:
        return f"{lo:.1f} to {hi:.1f} min late"
    if hi <= 0:
        return f"{abs(hi):.1f} to {abs(lo):.1f} min early"
    return f"{_delay_word(lo)} to {_delay_word(hi)}"


def _day_list(days: list[date]) -> str:
    """'7 Oct', '7 and 9 Oct', '7, 9 and 26 Oct' (months named once if all equal)."""
    if len({d.month for d in days}) == 1:
        nums = [str(d.day) for d in days]
        tail = f" {days[0]:%b}"
    else:
        nums = [f"{d.day} {d:%b}" for d in days]
        tail = ""
    text = nums[0] if len(nums) == 1 else ", ".join(nums[:-1]) + f" and {nums[-1]}"
    return text + tail


def _change_time_block(check: ConnectionCheck) -> dict | None:
    """'How much time did you really have at Bern?' (UC-094): counted days by real change
    time, the feeder's and the connecting train's delays, the few days with the full
    official time, and made days with a late feeder."""
    f = check.feeder
    if f is None:
        return None
    need = _need(check)
    rows = [
        {"label": b.label, "count_text": _days_text(b.days),
         "share": b.days / f.n_days if f.n_days else 0.0, "tone": b.tone}
        for b in f.buckets
    ]  # fmt: skip
    notes = []
    if f.feeder_delays and f.departure_delays:
        med = float(np.median(f.feeder_delays))
        notes.append(
            f"Your {f.feeder_line} arrived {_delay_span(f.feeder_delays)} (median "
            f"{_delay_word(med)}); the {f.connecting_line} left {_delay_span(f.departure_delays)}."
        )
    full = f.full_days
    few_full = bool(full) and 0 < check.change_missed and len(full) <= 3
    if _anchored(check):  # D-039 / D-045: the official minimum as context only
        short = check.change_missed
        if short:
            notes.append(
                f"Less than the official minimum ({f.required_min:g} min) on {_days_text(short)}."
            )
        few_full, full = True, []  # no official-minimum notes below
    elif few_full:
        known = [x for _, x in full if x is not None]
        when = (
            f", when the {f.feeder_line} was at most {_delay_word(max(known))}"
            if known and len(known) == len(full) and max(known) > 0
            else ""
        )
        has = need.replace("the official", "the full") if "official " in need else need
        notes.append(f"You had {has} only on {_day_list([d for d, _ in full])}{when}.")
    elif not full and check.change_missed:
        notes.append(f"You never had {need}.")
    if _anchored(check):
        few_full = True
    for day, late, dep in [] if few_full else f.late_days_made:  # named above already
        notes.append(
            f"On {day.day} {day:%b} your {f.feeder_line} was {round(late, 1):g} min late, but you "
            f"still had {need}: the {f.connecting_line} left {f.hub} {_minutes(dep):g} min late."
        )
    n = f.n_days
    return {
        "title": f"How much time did you really have at {f.hub}?",
        "subtitle": (
            f"{f.feeder_line} actual arrival → {f.connecting_line} actual departure, {n} "
            f"{_counted_unit(check, n)} {_in_month([check], '%B %Y')}"
        ),
        "rows": rows,
        "note": " ".join(notes) if notes else None,
    }


def _minutes(x: float) -> float:
    """Whole minutes, half up (18.9 -> 19)."""
    return float(math.floor(x + 0.5))


def _what_if_block(check: ConnectionCheck) -> dict | None:
    """'How late can your IC1 be?' (UC-094): per feeder delay, how often the feeder really
    was that late (often_text) next to the days the passenger would still have had the
    required change time (count_text, share)."""
    rows, f = check.what_if, check.feeder
    if f is None or not rows:
        return None
    it = check.itinerary
    second = it.legs[1]
    if _planned(check):  # D-039: still at least planned - grace minutes
        grace, _ = _grace(check)
        req = f"{it.planned_change_min - grace:g}+ min"  # type: ignore[operator]
    else:
        req = f"{it.required_min:g} min"
    return {
        "title": f"How late can your {f.feeder_line} be?",
        "subtitle": f"{f.hub}, {rows[0].n_days} {_counted_unit(check, rows[0].n_days)} "
        f"{_in_month([check], '%B %Y')}",
        "columns": [f"{f.feeder_line}", "How often it was", f"You'd still have {req}"],
        "rows": [
            {
                "label": f"{r.feeder_delay_min:g} min late" if r.feeder_delay_min else "on time",
                "often_text": f"{r.late_days} of {r.n_late_days} days",
                "count_text": f"{r.made_days} of {r.n_days} days",
                "share": r.made_days / r.n_days if r.n_days else 0.0,
            }
            for r in rows
        ],  # fmt: skip
        "note": (
            f'How often it was: "on time" = under {ON_TIME_BELOW:g} min late, the other rows '
            f"= at least that late. You'd still have {req}: uses how late the {second.line} "
            f"really left {f.hub} on each day."
        ),
    }


def _late_phrase(delay: float) -> str:
    """'8 min late', 'almost 5 min late' (4.87: rounded up)."""
    whole = _minutes(delay)
    return f"{'almost ' if delay < whole else ''}{whole:g} min late"


def _arrival_block(check: ConnectionCheck) -> dict | None:
    """Destination arrival on the made days of the shown timetable (caught train = leg 2
    with the shown planned arrival), as information next to the verdict."""
    ans, it = check.answer, check.itinerary
    if ans is None:
        return None
    last = it.legs[-1]
    days = [
        d for d in ans.counted_days()
        if d.status == "made" and d.caught is not None and d.arrival_delay_min is not None
        and d.caught.train_no == last.train_no and d.caught.planned_arr == it.planned_arrival
    ]  # fmt: skip
    if not days:
        return None
    lo = _late_from()
    n = len(days)
    unit = _counted_unit(check, n)
    delays = [float(d.arrival_delay_min) for d in days if d.arrival_delay_min is not None]
    late = sorted(x for x in delays if x > lo)
    ok = n - len(late)
    two = len(it.legs) == 2
    # which days: "15 weekdays with this timetable" / "the 11 weekdays you made this change
    # with this timetable," (some missed) / "the 11 weekdays the RE ran," (direct)
    if two and check.change_missed == 0:
        tail, clause = "with this timetable", False
    elif two:
        tail, clause = f"with {_need(check)} at {it.change_at} and this timetable", True
    else:
        tail, clause = f"the {last.line} ran", True
    comma = "," if clause else ""
    if not late:
        span = f"all {n} {unit}" if n > 1 else f"the 1 {unit}"
        text = f"On {span} {tail}{comma} you arrived at most {lo:g} min late."
    else:
        counts: dict[str, int] = {}
        for x in late:
            counts[_late_phrase(x)] = counts.get(_late_phrase(x), 0) + 1
        rest = ", ".join(f"{p} on {_days_text(k)}" for p, k in counts.items())
        of = f"the {n}" if clause else f"{n}"
        text = f"On {ok} of {of} {unit} {tail}{comma} you arrived at most {lo:g} min late; {rest}."
    rule_change = bool(ans.explanations) and ans.explanations[0].summarizer != LATE
    note = (
        "Shown for information; a direct trip gets no verdict." if not two
        else "Shown for information; the verdict is about the change." if rule_change
        else "The verdict is about this arrival."
    )  # fmt: skip
    return {"title": f"Arrival in {last.to_stop}", "text": text, "note": note}


VERDICT_RULE_TEXT = (
    "Each verdict word is a fuzzy set over this share. The verdict is the word with the "
    "highest membership; a tie goes to the more cautious word."
)
TONE_OF = {"safe": "good", "at_risk": "warn", "risky": "bad"}


ZONE_LABEL = {"kept": "kept the planned time", "partly": "partly lost", "lost": "lost"}
CLUSTER_MARGIN = 8.0  # minutes around the planned time for the membership curve


def _cluster(check: ConnectionCheck) -> dict | None:
    """UC-098: the counted days of a planned-yardstick change for the cluster graph. Keys:
    planned, official (minutes), grace, full (minutes less than planned where 'missed'
    starts / is fully true), value (p_miss), word (verdict label), points: [{day ('Mon 5
    Oct'), change (real change time, minutes), mu (membership in 'missed' of change -
    planned), zone ('kept' | 'partly' | 'lost')}] by date, n_unmeasured (counted days
    without a change time: membership 1), curve {slack, mu} (the word on change - planned
    from -8 to +8 min), each point's recency weight and half_life_days (D-040; None = equal
    weights). p_miss = the weighted mean of the mu with the unmeasured days as 1.
    None without a planned yardstick or an answer."""
    ans, it = check.answer, check.itinerary
    if not _anchored(check) or ans is None or check.p_miss is None or check.verdict is None:
        return None
    config = _check_config(check)
    planned = float(it.planned_change_min)  # type: ignore[arg-type]
    if _change(check):
        return _cluster_change(check, config)
    missed = _vocabulary().summarizers[slack_words(config)]["missed"]
    grace, full = grace_of(missed)
    points = []
    for d in ans.counted_days():
        if d.actual_change_min is None or d.cancelled:
            continue
        slack = float(d.actual_change_min) - planned
        zone = "kept" if slack >= -grace else "lost" if slack <= -full else "partly"
        points.append({
            "day": f"{d.operating_day:%a} {d.operating_day.day} {d.operating_day:%b}",
            "change": float(d.actual_change_min),
            "mu": float(np.asarray(missed(np.asarray(slack)))),
            "zone": zone,
            "weight": float(ta.day_weights([d.operating_day], config)[0]),  # D-040
        })  # fmt: skip
    unmeasured = sum(1 for d in ans.counted_days()
                     if d.actual_change_min is None and not d.cancelled)  # fmt: skip
    slack_axis = np.round(np.arange(-CLUSTER_MARGIN, CLUSTER_MARGIN + 0.05, 0.1), 1)
    return {
        "n_unmeasured": unmeasured,
        "curve": {
            "slack": [float(x) for x in slack_axis],
            "mu": [float(m) for m in np.asarray(missed(slack_axis))],
        },  # fmt: skip
        "planned": planned,
        "official": float(it.required_min),  # type: ignore[arg-type]
        "grace": grace,
        "full": full,
        "value": float(check.p_miss),
        "half_life_days": check.half_life_days,
        "word": DECISION_LABEL[check.verdict],
        "points": points,
    }


CHANGE_ZONE_LABEL = {"kept": "enough time", "partly": "partly missed", "lost": "missed"}


def _cluster_change(check: ConnectionCheck, config: dict) -> dict:
    """D-045: `_cluster` under the change membership. The same keys, so the graph draws it
    unchanged: points' mu = change_missed(c, T of the day); zones kept (c >= T + w, not
    missed), lost (c <= T - w, fully missed), partly in between. The graph places its
    edges at planned - grace and planned - full, so grace = P - (T + w) and full = P - (T -
    w); curve = the membership over c = planned + slack with the itinerary's T. Extra keys:
    rule ("change"), zone_labels, title."""
    ans, it = check.answer, check.itinerary
    assert ans is not None and check.p_miss is not None and check.verdict is not None
    cm = _vocabulary().change_missed
    planned, official = float(it.planned_change_min), float(it.required_min)  # type: ignore[arg-type]
    points = []
    for d in ans.counted_days():
        if d.actual_change_min is None or d.cancelled:
            continue
        c = float(d.actual_change_min)
        req = float(d.required_min) if d.required_min is not None else official
        zone = ("kept" if c >= cm.not_missed_from(req)
                else "lost" if c <= cm.fully_missed_below(req) else "partly")  # fmt: skip
        points.append({
            "day": f"{d.operating_day:%a} {d.operating_day.day} {d.operating_day:%b}",
            "change": c,
            "mu": float(cm(np.asarray(c), req)),
            "zone": zone,
            "weight": float(ta.day_weights([d.operating_day], config)[0]),
        })  # fmt: skip
    unmeasured = sum(1 for d in ans.counted_days()
                     if d.actual_change_min is None and not d.cancelled)  # fmt: skip
    full = planned - cm.fully_missed_below(official)
    left = max(CLUSTER_MARGIN, full + 1.0)  # the whole 'missed' range
    slack_axis = np.round(np.arange(-left, CLUSTER_MARGIN + 0.05, 0.1), 1)
    return {
        "n_unmeasured": unmeasured,
        "curve": {
            "slack": [float(x) for x in slack_axis],
            "mu": [float(m) for m in np.asarray(cm(planned + slack_axis, official))],
        },  # fmt: skip
        "planned": planned,
        "official": official,
        "grace": planned - cm.not_missed_from(official),
        "full": full,
        "value": float(check.p_miss),
        "half_life_days": check.half_life_days,
        "word": DECISION_LABEL[check.verdict],
        "points": points,
        "rule": "change",
        "zone_labels": dict(CHANGE_ZONE_LABEL),
        "title": "S · Each day at the change: enough time, partly or missed",
    }


def _verdict_math(check: ConnectionCheck) -> dict | None:
    """How the verdict word follows from the share (docs/methods.md §5, §5.5): the share
    the rule decides on (p_miss under the change rule, p_late under the arrival rule), and
    the membership of that share in each decision set (config/vocabulary.yaml
    decision_sets). None without a verdict. Keys: title, share_text, rows [{label,
    count_text, share, tone, chosen}] (share = membership in [0, 1]), note, input, value."""
    ans = check.answer
    if check.verdict is None or ans is None:
        return None
    arrival = bool(ans.explanations) and ans.explanations[0].summarizer == LATE
    value = ans.p_late if arrival else check.p_miss
    if value is None:
        return None
    sets = decision_sets(_default_study_config())
    n = check.change_days
    unit = _counted_unit(check, n)
    if arrival:
        share_text = (
            f"Share of the {n} counted {unit} on which you reached "
            f"{check.itinerary.legs[-1].to_stop} late: p_late = {value:.2f}."
        )
    elif _change(check):  # D-045
        w = float(_vocabulary().change_missed.width_min)
        it = check.itinerary
        share_text = (
            f"Share of the {n} counted {unit} on which you had too little time to change at "
            f"{it.change_at}: p_miss = {value:.2f}. The official rule: missed with less than "
            f"the official minimum of {it.required_min:g} min. Here with a soft edge of {w:g} min: "
            f"a day counts fully as missed with {it.required_min - w:g} min or less, half at "
            f"exactly {it.required_min:g} min, not at all from {it.required_min + w:g} min, partly "
            f"in between. The planned {it.planned_change_min:g} min is not part of the rule."
        )
        if check.half_life_days and ans is not None:  # D-040
            n_eff = ta.effective_days(_stats_of(check)[0].w_miss)
            share_text += (
                f" Recent days count more: weights halve every {check.half_life_days:g} days "
                f"(about {n_eff:.0f} effective days)."
            )
        if check.cancelled_days:
            share_text += _cancel_sentence(check)
    elif _planned(check):  # D-039
        grace, full = _grace(check)
        planned = check.itinerary.planned_change_min
        share_text = (
            f"Share of the {n} counted {unit} on which you lost the planned {planned:g} minutes "
            f"at {check.itinerary.change_at}: p_miss = {value:.2f}. Up to {grace:g} min less "
            f"counts as kept, {full:g} or more min less as lost, in between partly."
        )
        if check.half_life_days and ans is not None:  # D-040
            n_eff = ta.effective_days(_stats_of(check)[0].w_miss)
            share_text += (
                f" Recent days count more: weights halve every {check.half_life_days:g} days "
                f"(about {n_eff:.0f} effective days)."
            )
        if check.cancelled_days:
            share_text += _cancel_sentence(check)
    elif _grace(check)[0] > 0:  # D-038
        grace, full = _grace(check)
        share_text = (
            f"Share of the {n} counted {unit} counted as missed at {check.itinerary.change_at}: "
            f"p_miss = {value:.2f}. A day up to {grace:g} min short of {_need(check)} counts as "
            f"made, from {full:g} min short as missed, in between partly."
        )
    else:
        share_text = (
            f"Share of the {n} counted {unit} with less than {_need(check)} at "
            f"{check.itinerary.change_at}: p_miss = {value:.2f} ({check.change_missed} of {n}; "
            "a day only a few seconds short counts partly)."
        )
    rows = []
    for w in CAUTION:
        mu = float(np.asarray(sets[w](np.asarray(value, dtype=np.float64))))
        rows.append({"label": DECISION_LABEL[w], "count_text": f"membership {mu:.2f}",
                     "share": mu, "tone": TONE_OF[w], "chosen": w == check.verdict})  # fmt: skip
    return {
        "title": "How is this verdict computed?",
        "share_text": share_text,
        "rows": rows,
        "note": VERDICT_RULE_TEXT,
        "input": "p_late" if arrival else "p_miss",
        "value": float(value),
        "cluster": None if arrival else _cluster(check),
    }


def _day_rows(check: ConnectionCheck, trip_days: list[dict]) -> list[dict]:
    """Day table: the answer's days plus the cancelled days marked 'cancelled (not
    counted)' (D-037), by date. Keys day, status, slack, delay, caught."""
    keys = ("day", "status", "slack", "delay", "caught")
    rows = [{k: d[k] for k in keys} for d in trip_days]
    if _anchored(check) and check.answer is not None:  # D-039 / D-045: vs the planned time
        grace, full = _grace(check)
        planned = float(check.itinerary.planned_change_min)  # type: ignore[arg-type]
        for row, d in zip(rows, check.answer.days, strict=True):
            if d.actual_change_min is None:
                continue
            lost = planned - d.actual_change_min
            row["slack"] = f"{round(-lost, 1):+g} min"
            if d.status == "made" and _change(check):
                req = d.required_min if d.required_min is not None else check.itinerary.required_min
                cm = _vocabulary().change_missed
                row["status"] = (
                    "official minimum kept" if req is None
                    else "enough time" if d.actual_change_min >= cm.not_missed_from(req)
                    else "official minimum kept, tight" if d.actual_change_min >= req
                    else "under the official minimum"
                )  # fmt: skip
            elif d.status == "made":
                row["status"] = (
                    "kept the planned time" if lost <= grace
                    else f"lost {grace:g}–{full:g} min" if lost < full
                    else f"lost {full:g}+ min"
                )  # fmt: skip
    train = _cancelled_train(check)
    for d in check.cancelled_days:
        delay = d.arrival_delay_min
        rows.append({
            "day": d.operating_day.strftime("%a ") + d.operating_day.isoformat(),
            "status": f"{train.removeprefix('the ')} cancelled (not counted)",
            "slack": None,
            "delay": None if delay is None else f"{round(delay, 1):+g} min",
            "caught": None if d.caught is None else f"{d.caught.line} #{d.caught.train_no}",
        })  # fmt: skip
    return sorted(rows, key=lambda r: r["day"][4:])


def detail_view_model(query: PlannerQuery, check: ConnectionCheck) -> dict:
    """The "Will I make this connection?" page. Keys:
    title, subtitle, verdict ({word, label, color} | None), strict (D-045: the crisp
    official-minimum view, see `_strict`, or None), verdict_headline,
    no_verdict_reason (str | None), plan_b_line (str | None),
    timeline: list of {time, stop, line: {label, kind} | None, detail, kind}
      (kind "start" | "arrive" | "depart" | "end"),
    verdict_note (str | None; what the verdict is judged by, UC-094),
    change_box: {title, text} | None, track_note (str | None),
    change_time: {title, subtitle, rows: [{label, count_text, share, tone}], note} | None
      (UC-094: real change time at the hub),
    what_if: {title, subtitle, columns: [3 str], rows: [{label, often_text, count_text,
      share}], note} | None,
    arrival: {title, text, note} | None,
    why: list of explanation entries (render.answer_view_model style),
    days: list of {day, status, slack, delay, caught}, footer,
    verdict_math: {title, share_text, rows: [{label, count_text, share, tone, chosen}],
      note, input, value} | None (UC-093: memberships of the share in the decision sets),
    fuzzy_parts: see `_fuzzy_parts` | None (UC-108: Q, R and p_miss for the expanders).
    share is in [0, 1]. Every number shown is a field of the ConnectionCheck (or the
    membership of one in a decision set)."""
    it = check.itinerary
    first, last = it.legs[0], it.legs[-1]
    question = (
        f"will I make the change at {it.change_at}?" if len(it.legs) == 2
        else f"direct {first.line}, no change"
    )  # fmt: skip
    travel = f"{query.travel_date:%a} {query.travel_date.day} {query.travel_date:%b %Y}"
    trip = trip_view_model(check.answer) if check.answer is not None else None
    return {
        "title": f"{first.planned_dep} → {it.planned_arrival} · {question}",
        "subtitle": (
            f"{first.from_stop} → {last.to_stop} · {travel} · {_duration(it)} · {_changes(it)}"
        ),
        "verdict": _verdict(check),
        "strict": _strict(check),
        "verdict_headline": _headline(check),
        "verdict_note": _verdict_note(check),
        "no_verdict_reason": check.no_verdict_reason if check.verdict is None else None,
        "plan_b_line": _plan_b_line(check),
        "timeline": _timeline(check),
        "change_box": _change_box(check),
        "track_note": _track_note(check),
        "change_time": _change_time_block(check),
        "what_if": _what_if_block(check),
        "arrival": _arrival_block(check),
        "why": [] if trip is None else trip["explanations"],
        "days": [] if trip is None else _day_rows(check, trip["days"]),
        "footer": _footer([check]),
        "verdict_math": _verdict_math(check),
        "fuzzy_parts": _fuzzy_parts(check),
    }

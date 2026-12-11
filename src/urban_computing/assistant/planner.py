"""Journey-planner layer of the exact-trip feature (UC-090 backend, UC-091 view; D-036).

The passenger searches like in a journey planner: From, To, travel date, depart at. The
app lists the connections the timetable offers (never a not-offered pair), finds the change
station itself (direct, or one change at a study hub), and for a picked connection answers
"will I make this change?" from past runs of the same trains at the same planned times on
the same kind of day (weekday / weekend).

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
from urban_computing.assistant.contract import _default_study_config
from urban_computing.assistant.engine import CAUTION, VOCAB_PATH, NoDataError, decision_sets
from urban_computing.assistant.render import DECISION_COLOR, DECISION_LABEL
from urban_computing.assistant.trip_answer import LATE, trip_answer, trip_view_model
from urban_computing.assistant.trip_contract import (
    DayReplay,
    Itinerary,
    PlanB,
    TrackInfo,
    TripAnswer,
    TripQuestion,
    minutes_of,
)
from urban_computing.data.transfer_times import as_date
from urban_computing.fuzzy.vocabulary import Vocabulary, load_vocabulary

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
    """One row of "How late was your <feeder> at <hub>?": label (e.g. "on time or up to
    2 min late"), days in it, tone "good" | "warn" | "bad"."""

    label: str
    days: int = Field(ge=0)
    tone: str


class FeederEvidence(BaseModel):
    """Arrival delay of the feeder (leg 1) at the hub on the counted change days.
    spare_min = planned change time - official minimum (minutes). buckets: <= 2 min,
    2..spare, > spare. late_days_made: days the feeder was later than spare_min and the
    change was still made (connecting train left late), as (day, feeder delay, departure
    delay) in minutes."""

    feeder_line: str
    hub: str
    n_days: int = Field(ge=0)
    spare_min: float
    buckets: list[FeederBucket]
    late_days_made: list[tuple[date, float, float]] = Field(default_factory=list)


class WhatIfRow(BaseModel):
    """If the feeder were `feeder_delay_min` late, on how many of the counted days would the
    passenger still have caught the connecting train, given its REAL departure delay that
    day: made iff planned_change + dep_delay - feeder_delay >= required change time."""

    feeder_delay_min: float
    made_days: int = Field(ge=0)
    n_days: int = Field(ge=0)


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


# ---------------------------------------------------------------------------- constants

WEEKEND_DAYS = (5, 6)  # date.weekday() of Saturday, Sunday
ON_TIME_MIN = 2.0  # feeder bucket "on time or up to 2 min late" (D-036 design board)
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

    Input: the travel date. Output: the day type whose October runs are the evidence."""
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
    feeder, what_if = (None, []) if direct else _late_feeder(shown, counted, arrivals, connections)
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
    )


# ---------------------------------------------------------------------------- late feeder


def _hub_delays(
    it: Itinerary, days: list[date], arrivals: pd.DataFrame, connections: pd.DataFrame
) -> tuple[dict[date, float], dict[date, float]]:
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


def _late_feeder(
    it: Itinerary,
    counted: list[DayReplay],
    arrivals: pd.DataFrame,
    connections: pd.DataFrame,
) -> tuple[FeederEvidence, list[WhatIfRow]]:
    """FeederEvidence and the what-if rows of a two-leg pattern over its counted days.

    spare = planned change - official minimum (itinerary.required_min). Buckets: delay <=
    min(2, spare) "good", up to spare "warn" (only if spare > 2), > spare "bad".
    late_days_made: made days with feeder delay > spare and a known departure delay.
    What-if (feeder delays 0, spare + 0/1/2/4/6, whole minutes, deduplicated): made iff
    planned change + departure delay - feeder delay >= the day's required minimum (the
    official T_pair of the day, else required_min), over the days with a known departure
    delay."""
    first, second = it.legs
    assert it.planned_change_min is not None and it.required_min is not None
    spare = float(it.planned_change_min - it.required_min)
    feeder_d, dep_d = _hub_delays(it, [d.operating_day for d in counted], arrivals, connections)
    delays = [feeder_d[d.operating_day] for d in counted if d.operating_day in feeder_d]
    low = min(ON_TIME_MIN, spare)
    good_label = f"on time or up to {low:g} min late" if low > 0 else "on time or early"
    buckets = [FeederBucket(label=good_label, days=sum(x <= low for x in delays), tone="good")]
    if spare > ON_TIME_MIN:
        buckets.append(FeederBucket(label=f"{ON_TIME_MIN:g} to {spare:g} min late",
                                    days=sum(low < x <= spare for x in delays),
                                    tone="warn"))  # fmt: skip
    bad_label = f"more than your {spare:g} spare min" if spare > 0 else "late (no spare minutes)"
    buckets.append(FeederBucket(label=bad_label, days=sum(x > spare for x in delays), tone="bad"))
    late_made = [
        (d.operating_day, feeder_d[d.operating_day], dep_d[d.operating_day])
        for d in counted
        if d.status == "made"
        and d.operating_day in feeder_d
        and d.operating_day in dep_d
        and feeder_d[d.operating_day] > spare
    ]
    feeder = FeederEvidence(feeder_line=first.line, hub=str(it.change_at), n_days=len(delays),
                            spare_min=spare, buckets=buckets,
                            late_days_made=late_made)  # fmt: skip
    known = [d for d in counted if d.operating_day in dep_d]
    steps = sorted({max(0.0, _minutes(spare + s)) for s in WHAT_IF_STEPS} | {0.0})
    rows = []
    for late in steps:
        made = sum(
            it.planned_change_min + dep_d[d.operating_day] - late
            >= (d.required_min if d.required_min is not None else it.required_min)
            for d in known
        )
        rows.append(WhatIfRow(feeder_delay_min=late, made_days=made, n_days=len(known)))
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
    """'October' / 'October 2026' / 'Oct 2026' (strftime `fmt`) of the data period;
    'Oct 2026 to Nov 2026' style if it spans months."""
    lo, hi = _period(checks)
    if (lo.year, lo.month) == (hi.year, hi.month):
        return lo.strftime(fmt)
    return f"{lo.strftime(fmt)} to {hi.strftime(fmt)}"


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


def _caption(check: ConnectionCheck) -> str:
    """'made the change on 20 of 20 weekdays', 'missed on 1 of 12 weekdays', plus
    '; IC81 cancelled on 1 more weekday (not counted)' (D-037); direct 'direct train, no
    change to check; ran on 20 weekdays'; or the no-verdict reason."""
    n = check.change_days
    unit = _counted_unit(check, n)
    if len(check.itinerary.legs) == 1:
        ran = f"; ran on {n} {unit}" if n else ""
        return f"{DIRECT_REASON}{ran}{_cancel_caption(check)}"
    if check.verdict is None:
        return check.no_verdict_reason or ""
    if check.change_missed == 0:
        return f"made the change on {check.change_made} of {n} {unit}{_cancel_caption(check)}"
    return f"missed on {check.change_missed} of {n} {unit}{_cancel_caption(check)}"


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
    change_text (str | None), verdict: {word, label, color} | None, verdict_caption (str)}.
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
            "verdict": _verdict(c),
            "verdict_caption": _caption(c),
        }
        for c in checks
    ]
    return {
        "header": (
            f"{origin} → {destination} · {query.travel_date:%A} ({day_type}) · "
            f"from {query.depart_after}"
        ),
        "day_note": (
            f"Connections as they ran on {month} {_day_words(day_type)}, not yet from the "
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


def _headline(check: ConnectionCheck) -> str:
    """'You made this change on 20 of 20 weekdays in October.' (missed: 'You missed this
    change on 1 of 12 weekdays in October.'), plus the cancelled days (D-037); direct 'No
    change on this trip. The RE ran on 11 weekdays in October.'"""
    n, it = check.change_days, check.itinerary
    unit = _counted_unit(check, n)
    month = _month([check], "%B")
    cancelled = _cancel_sentence(check)
    if len(it.legs) == 1:
        ran = f" The {it.legs[0].line} ran on {n} {unit} in {month}." if n else ""
        return f"No change on this trip.{ran}{cancelled}"
    if check.verdict is None:
        return NO_VERDICT_HEADLINE
    if check.change_missed == 0:
        return f"You made this change on {check.change_made} of {n} {unit} in {month}.{cancelled}"
    return f"You missed this change on {check.change_missed} of {n} {unit} in {month}.{cancelled}"


def _plan_b_line(check: ConnectionCheck) -> str | None:
    """'If you do miss it: the IR35 leaves 2 min later from planned track 50 and reaches
    Zürich HB at 09:06 (+12 min).'"""
    pb = check.plan_b
    if pb is None or len(check.itinerary.legs) < 2:
        return None
    track = f" from planned track {pb.planned_track}" if pb.planned_track else ""
    return (
        f"If you do miss it: the {pb.leg.line} leaves {pb.wait_min:g} min later{track} and "
        f"reaches {pb.leg.to_stop} at {pb.leg.planned_arr} ({pb.extra_min:+g} min)."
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
    spare = float(it.planned_change_min - it.required_min)  # type: ignore[operator]
    to_spare = (
        "so no minute to spare" if spare <= 0
        else f"so {spare:g} min to spare"
    )  # fmt: skip
    text = f"Official minimum {it.required_min:g} min, {to_spare}."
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


def _feeder_block(check: ConnectionCheck) -> dict | None:
    f = check.feeder
    if f is None:
        return None
    second = check.itinerary.legs[1]
    rows = [
        {"label": b.label, "count_text": _days_text(b.days),
         "share": b.days / f.n_days if f.n_days else 0.0, "tone": b.tone}
        for b in f.buckets
    ]  # fmt: skip
    notes = [
        f"On {day.day} {day:%b} your {f.feeder_line} was {round(late, 1):g} min late, and you "
        f"still made the change: the {second.line} left {f.hub} {_minutes(dep):g} min late."
        for day, late, dep in f.late_days_made
    ]
    return {
        "title": f"How late was your {f.feeder_line} at {f.hub}?",
        "subtitle": f"{f.n_days} {_counted_unit(check, f.n_days)}, {_month([check], '%B %Y')}",
        "rows": rows,
        "note": " ".join(notes) if notes else None,
    }


def _minutes(x: float) -> float:
    """Whole minutes, half up (18.9 -> 19)."""
    return float(math.floor(x + 0.5))


def _what_if_block(check: ConnectionCheck) -> dict | None:
    rows, f = check.what_if, check.feeder
    if f is None or not rows:
        return None
    it = check.itinerary
    second = it.legs[1]
    n = rows[0].n_days
    full = [r for r in rows if n and r.made_days == n]
    shown = []
    if full:
        last = full[-1]
        label = f"up to {last.feeder_delay_min:g} min late" if last.feeder_delay_min else "on time"
        shown.append((label, last))
    for r in rows[len(full) :]:
        shown.append((f"{r.feeder_delay_min:g} min late" if r.feeder_delay_min else "on time", r))
    spare = f.spare_min
    have = (
        "You have no spare minute" if spare <= 0
        else f"You have {spare:g} spare minute" + ("" if spare == 1 else "s")
    )  # fmt: skip
    return {
        "title": f"What if your {f.feeder_line} is late?",
        "subtitle": (
            f"Would you still have caught the {second.line}, given how late it really left "
            f"{f.hub} on the same {n} {_counted_unit(check, n)}?"
        ),
        "rows": [
            {
                "label": label,
                "count_text": f"{r.made_days} of {r.n_days} days",
                "share": r.made_days / r.n_days if r.n_days else 0.0,
            }
            for label, r in shown
        ],  # fmt: skip
        "note": f"{have}; beyond that, it depends on how late the {second.line} itself leaves "
        f"{f.hub}.",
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
        tail, clause = "you made this change with this timetable", True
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
    else:
        share_text = (
            f"Share of the {n} counted {unit} on which you missed the change: p_miss = "
            f"{value:.2f} (missed on {check.change_missed} of {n}; a change missed by only "
            "a few seconds counts partly)."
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
    }


def _day_rows(check: ConnectionCheck, trip_days: list[dict]) -> list[dict]:
    """Day table: the answer's days plus the cancelled days marked 'cancelled (not
    counted)' (D-037), by date. Keys day, status, slack, delay, caught."""
    keys = ("day", "status", "slack", "delay", "caught")
    rows = [{k: d[k] for k in keys} for d in trip_days]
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
    title, subtitle, verdict ({word, label, color} | None), verdict_headline,
    no_verdict_reason (str | None), plan_b_line (str | None),
    timeline: list of {time, stop, line: {label, kind} | None, detail, kind}
      (kind "start" | "arrive" | "depart" | "end"),
    change_box: {title, text} | None, track_note (str | None),
    feeder: {title, subtitle, rows: [{label, count_text, share, tone}], note} | None,
    what_if: {title, subtitle, rows: [{label, count_text, share}], note} | None,
    arrival: {title, text, note} | None,
    why: list of explanation entries (render.answer_view_model style),
    days: list of {day, status, slack, delay, caught}, footer,
    verdict_math: {title, share_text, rows: [{label, count_text, share, tone, chosen}],
      note, input, value} | None (UC-093: memberships of the share in the decision sets).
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
        "verdict_headline": _headline(check),
        "no_verdict_reason": check.no_verdict_reason if check.verdict is None else None,
        "plan_b_line": _plan_b_line(check),
        "timeline": _timeline(check),
        "change_box": _change_box(check),
        "track_note": _track_note(check),
        "feeder": _feeder_block(check),
        "what_if": _what_if_block(check),
        "arrival": _arrival_block(check),
        "why": [] if trip is None else trip["explanations"],
        "days": [] if trip is None else _day_rows(check, trip["days"]),
        "footer": _footer([check]),
        "verdict_math": _verdict_math(check),
    }

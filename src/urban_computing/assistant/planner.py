"""Journey-planner layer of the exact-trip feature (UC-090 backend, UC-091 view; D-036).

The passenger searches like in a journey planner: From, To, travel date, depart at. The
app lists the connections the timetable offers (never a not-offered pair), finds the change
station itself (direct, or one change at a study hub), and for a picked connection answers
"will I make this change?" from past runs of the same trains at the same planned times on
the same kind of day (weekday / weekend).

Rules (D-036, design board accepted by Nikhil on 11 Dec 2026):
- verdict = decide(p_miss) on the CHANGE (`exact_trip.verdict: change`; `arrival` keeps the
  UC-088 rule); a direct trip is judged on cancellations;
- no verdict below `exact_trip.min_days` (10) counted days of history;
- the change is identified at the hub (feeder train + planned hub arrival, connecting train
  + planned hub departure): days on which only the destination arrival time differed
  (timetable variants) count for the change verdict;
- plan B, the late-feeder evidence and the what-if are shown next to the verdict, never
  mixed into it; the destination arrival is information only.

Interface (UC-090): models below are fixed; functions raise NotImplementedError("UC-090")
until implemented. The two view-model dicts are the contract with the Streamlit view
(UC-091); their exact keys are documented on `list_view_model` / `detail_view_model` and
sample values live in tests/planner_samples.py.
"""

from __future__ import annotations

import re
from datetime import date

import pandas as pd
from pydantic import BaseModel, Field, field_validator

from urban_computing.assistant.trip_contract import Itinerary, PlanB, TrackInfo, TripAnswer
from urban_computing.fuzzy.vocabulary import Vocabulary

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
    change_made / change_missed: counted days of the change pattern over all its variants.
    verdict: None = no verdict (fewer than min_days counted days); no_verdict_reason then
    says why ("only 3 Saturdays of history (minimum 10)"). answer: the UC-088 answer of the
    shown variant (Why sentences, plan B, tracks), None without a verdict. feeder / what_if:
    None for a direct trip."""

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


def day_type_of(travel_date: date) -> DayType:
    """Mon-Fri -> "weekday", Sat/Sun -> "weekend" (contract.WeekdayGroup values)."""
    raise NotImplementedError("UC-090")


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
    Raises ValueError for unknown stops (find_stop)."""
    raise NotImplementedError("UC-090")


def list_view_model(query: PlannerQuery, checks: list[ConnectionCheck]) -> dict:
    """The connection list. Keys:
    header (str), day_note (str), empty_note (str | None), footer (str),
    cards: list of {key, dep, arr, duration, changes, lines: [{label, kind}],
    change_text (str | None), verdict: {word, label, color} | None, verdict_caption (str)}.
    kind: "regional" (S, R, RE, ...) | "long" (IC, IR, EC, ICE, ...). Every number shown is a
    field of the ConnectionCheck (faithfulness test as render.answer_view_model)."""
    raise NotImplementedError("UC-090")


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
    days: list of {day, status, slack, delay, caught}, footer.
    share is in [0, 1]. Every number shown is a field of the ConnectionCheck."""
    raise NotImplementedError("UC-090")

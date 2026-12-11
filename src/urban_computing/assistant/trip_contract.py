"""Exact-trip contract (D-035, UC-085): app-only models for one concrete trip with at most
one change at a study hub, e.g. Bern Bümpliz Nord -> (S52) Bern -> (IC1) Zürich HB on
weekdays, leaving 07:00-08:00.

These models are a NEW interface next to the frozen `Question` / `Answer` contract
(`assistant/contract.py`), which they reuse but never change. They are guarded by
tests/test_exact_trip_interfaces.py. The exact-trip feature is not part of the paper, the
hypotheses or results/ (D-035).

Times of day are "HH:MM" strings in local Europe/Zurich wall-clock time of the operating
day. Leg times may exceed 23:59 (e.g. "24:10") for trains running past midnight, like
HRDF; the question's departure window stays within 00:00-23:59. Durations are minutes.

Planned tracks come from the HRDF timetable (GLEISE_LV95, UC-086). They are always the
*planned* track: Ist-Daten has no platform-level identifiers for trains, so the app never
claims the actual platform (D-035).
"""

from __future__ import annotations

import math
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator, model_validator

from urban_computing.assistant.contract import (
    Decision,
    Explanation,
    Provenance,
    WeekdayGroup,
    _study_config,
)

NOT_OFFERED_MIN = 999.0  # UMSTEIGZ "not offered" marker (D-033), as in data/transfer_times.py
MAX_PLANNED_CHANGE_MIN = 15.0  # connection window of connections.parquet (D-009, D-033)

_HHMM_DAY = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")  # 00:00-23:59
_HHMM_LEG = re.compile(r"^([0-3]\d|4[0-7]):[0-5]\d$")  # 00:00-47:59 (past midnight, HRDF style)

DayStatus = Literal[
    "made",  # change made (or the direct train ran); counted
    "missed_plan_b",  # change missed, a later train to the destination was caught; counted
    "missed_no_plan_b",  # change missed (or a leg cancelled), no later train found; counted
    "not_planned",  # the timetable did not run a train of the itinerary that day; not counted
    "timetable_changed",  # the trains ran with other planned times than the itinerary's
    "no_data",  # planned, but an actual time needed for the replay is missing; not counted
]
COUNTED_STATUSES: tuple[str, ...] = ("made", "missed_plan_b", "missed_no_plan_b")
PlanBSource = Literal["connections", "arrivals_fallback"]


def minutes_of(hhmm: str) -> int:
    """'HH:MM' -> minutes after midnight of the operating day ('24:10' -> 1450)."""
    hour, minute = hhmm.split(":")
    return int(hour) * 60 + int(minute)


def _check_leg_time(v: str) -> str:
    if not _HHMM_LEG.match(v):
        raise ValueError(f"time {v!r} must be 'HH:MM' (00:00-47:59)")
    return v


class TripQuestion(BaseModel):
    """A passenger's exact-trip question.

    origin / destination: stop names as typed or picked (resolved against
    `arrivals.stop_name` by `itinerary.find_stop`). change_at: a study hub
    (`config/study.yaml connections.hubs`) or None for a direct train; the user names the
    change station, there is no routing (D-035). weekday_group: which operating days count.
    depart_from / depart_to: window for the planned departure at the origin, "HH:MM",
    inclusive. my_change_min: the passenger's own change time in minutes; None = judge
    every change against the official minimum transfer time T_pair (D-033).
    """

    origin: str
    destination: str
    change_at: str | None = None
    weekday_group: WeekdayGroup = "weekday"
    depart_from: str
    depart_to: str
    my_change_min: float | None = Field(
        default=None, description="passenger's own change time, minutes; None = official T_pair"
    )
    question_id: str | None = None

    @field_validator("origin", "destination")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("stop name must not be empty")
        return v.strip()

    @field_validator("depart_from", "depart_to")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        if not _HHMM_DAY.match(v):
            raise ValueError(f"time {v!r} must be 'HH:MM' (00:00-23:59)")
        return v

    @field_validator("my_change_min")
    @classmethod
    def _change_positive(cls, v: float | None) -> float | None:
        if v is not None and (not math.isfinite(v) or v <= 0):
            raise ValueError("my_change_min must be a finite number of minutes > 0")
        return v

    @field_validator("change_at")
    @classmethod
    def _known_hub(cls, v: str | None, info: ValidationInfo) -> str | None:
        if v is None:
            return v
        hubs = (_study_config(info).get("connections") or {}).get("hubs") or []
        if v not in hubs:
            raise ValueError(f"change_at {v!r} is not a study hub {hubs} (D-035)")
        return v

    @model_validator(mode="after")
    def _consistent(self) -> TripQuestion:
        if self.origin == self.destination:
            raise ValueError("origin and destination must differ")
        if self.change_at is not None and self.change_at in (self.origin, self.destination):
            raise ValueError("change_at must differ from origin and destination")
        if minutes_of(self.depart_from) > minutes_of(self.depart_to):
            raise ValueError("depart_from must not be later than depart_to")
        return self


class Leg(BaseModel):
    """One train ride. line: LINIEN_TEXT ('S52', 'IC1'). train_no: the train number taken
    from the journey id (`ch:1:sjyid:100015:16223-002` -> '16223', `itinerary.train_number`).
    from_stop / to_stop: stop names as in `arrivals.stop_name`. planned_dep: planned
    departure at from_stop, "HH:MM"; at the trip's origin this is the planned ARRIVAL time
    there (processed arrivals have no departure rows; D-035). planned_arr: planned arrival
    at to_stop. A train number alone is not stable across days (construction timetables),
    so a leg is identified by train_no AND its planned times."""

    line: str
    train_no: str
    from_stop: str
    to_stop: str
    planned_dep: str
    planned_arr: str

    @field_validator("planned_dep", "planned_arr")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        return _check_leg_time(v)

    @model_validator(mode="after")
    def _order(self) -> Leg:
        if minutes_of(self.planned_arr) < minutes_of(self.planned_dep):
            raise ValueError("planned_arr must not be earlier than planned_dep")
        return self


def itinerary_key(legs: list[Leg]) -> str:
    """Deterministic identity of an itinerary from its legs' lines, train numbers and
    planned times (origin departure, hub arrival / departure, destination arrival):
    'S52#15201 07:20>07:29 | IC1#701 07:34>08:28'. Same trains with other planned times on
    some days (timetable change) give another key."""
    return " | ".join(f"{g.line}#{g.train_no} {g.planned_dep}>{g.planned_arr}" for g in legs)


class Itinerary(BaseModel):
    """One concrete train combination for a TripQuestion.

    legs: 1 (direct) or 2 (one change at `change_at`). key: `itinerary_key(legs)`.
    planned_change_min: planned gap at the hub (leg 2 planned departure - leg 1 planned
    arrival, minutes), None for a direct trip. required_min: the official minimum transfer
    time T_pair of this pair (D-033; 999 = not offered), None for a direct trip. offered:
    the timetable offers the change (T_pair != 999 and T_pair <= planned gap); not-offered
    combinations are still returned, flagged (D-035), and judged against the passenger's
    own change time. planned_arrival: planned arrival at the destination (= last leg).
    n_days: operating days of the question's weekday group on which exactly this
    combination (same trains, same planned times) appears in the data.
    """

    key: str
    legs: list[Leg] = Field(min_length=1, max_length=2)
    change_at: str | None = None
    planned_change_min: float | None = None
    required_min: float | None = None
    offered: bool = True
    planned_arrival: str
    n_days: int = Field(ge=0)

    @field_validator("planned_arrival")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        return _check_leg_time(v)

    @model_validator(mode="after")
    def _consistent(self) -> Itinerary:
        if self.key != itinerary_key(self.legs):
            raise ValueError("key must equal itinerary_key(legs)")
        if self.planned_arrival != self.legs[-1].planned_arr:
            raise ValueError("planned_arrival must be the last leg's planned arrival")
        if len(self.legs) == 1:
            if self.change_at is not None or self.planned_change_min is not None:
                raise ValueError("a direct trip has no change_at / planned_change_min")
            if self.required_min is not None or not self.offered:
                raise ValueError("a direct trip has no required_min and is offered")
            return self
        if self.change_at is None or self.planned_change_min is None or self.required_min is None:
            raise ValueError("two legs need change_at, planned_change_min and required_min")
        first, second = self.legs
        if first.to_stop != second.from_stop:
            raise ValueError("leg 1 must end where leg 2 starts")
        gap = minutes_of(second.planned_dep) - minutes_of(first.planned_arr)
        if not math.isclose(gap, self.planned_change_min, abs_tol=1e-9):
            raise ValueError("planned_change_min must equal leg 2 departure - leg 1 arrival")
        offered = self.required_min < NOT_OFFERED_MIN and self.planned_change_min >= (
            self.required_min
        )
        if self.offered != offered:
            raise ValueError("offered must be (required_min != 999 and required <= planned gap)")
        return self


class DayReplay(BaseModel):
    """The itinerary replayed on one operating day.

    status: see `DayStatus`; only `COUNTED_STATUSES` enter the verdict, the others are
    counted and reported. cancelled: a leg was cancelled (Ist-Daten FAELLT_AUS) on a planned
    day; the change counts as missed. required_min: the change time judged against this day
    (the question's my_change_min, else T_pair of this pair on this day), minutes.
    actual_change_min: actual leg 2 departure - actual leg 1 arrival at the hub, minutes.
    slack_min: actual_change_min - required_min (negative = change missed). caught: the
    train actually taken to the destination (leg 2 if made, the plan-B train if missed,
    the leg itself for a direct trip), None if none. arrival_delay_min: actual arrival of
    `caught` at the destination - the ITINERARY's planned arrival, minutes, so a plan-B day
    shows the real cost (e.g. +26 min). Large recoveries before the destination are real
    (e.g. +16 min at Baden, +1.3 min at Zürich HB, all REAL status), so this is measured
    at the destination, never extrapolated. plan_b_source: where the plan-B train was
    found (the same feeder's connection rows in the 15-min window first, else arrivals).
    """

    operating_day: date
    status: DayStatus
    cancelled: bool = False
    required_min: float | None = None
    actual_change_min: float | None = None
    slack_min: float | None = None
    caught: Leg | None = None
    arrival_delay_min: float | None = None
    plan_b_source: PlanBSource | None = None

    @property
    def counted(self) -> bool:
        """True if this day enters the verdict (status in COUNTED_STATUSES)."""
        return self.status in COUNTED_STATUSES

    @model_validator(mode="after")
    def _consistent(self) -> DayReplay:
        if not self.counted:
            if self.slack_min is not None or self.caught is not None:
                raise ValueError(f"status {self.status!r} has no slack_min / caught")
            if self.arrival_delay_min is not None or self.plan_b_source is not None:
                raise ValueError(f"status {self.status!r} has no arrival delay / plan B")
            return self
        if self.status == "made" and self.caught is None:
            raise ValueError("status 'made' needs the caught train")
        if self.status == "missed_plan_b" and (self.caught is None or self.plan_b_source is None):
            raise ValueError("status 'missed_plan_b' needs caught and plan_b_source")
        if self.status == "missed_no_plan_b" and self.caught is not None:
            raise ValueError("status 'missed_no_plan_b' has no caught train")
        if self.status != "missed_plan_b" and self.plan_b_source is not None:
            raise ValueError("plan_b_source only for status 'missed_plan_b'")
        return self


class PlanB(BaseModel):
    """The next train from the hub to the destination after leg 2, if the change is missed.

    leg: that train (from the hub to the destination). wait_min: its planned departure -
    leg 2's planned departure, minutes ("leaves 5 min later"). extra_min: its planned
    arrival at the destination - the itinerary's planned arrival, minutes ("+26 min").
    planned_track: its planned departure track at the hub (HRDF, UC-086), None if unknown.
    source: found among the feeder's connection rows or in the arrivals fallback. n_days:
    days of the question's weekday group on which this plan B was planned.
    """

    leg: Leg
    wait_min: float
    extra_min: float
    planned_track: str | None = None
    source: PlanBSource = "connections"
    n_days: int = Field(default=0, ge=0)


class TrackInfo(BaseModel):
    """Planned tracks at the hub for the itinerary (HRDF GLEISE_LV95, UC-086). Always worded
    "planned track": Ist-Daten has no platform-level ids for trains (D-035).

    arrival_track: leg 1's planned track at the hub. departure_track: leg 2's planned track.
    Either is None if unknown. varies: the planned track differs between the counted days
    (the most frequent one is shown). n_days: days with a known planned track.
    """

    hub: str
    arrival_track: str | None = None
    departure_track: str | None = None
    varies: bool = False
    n_days: int = Field(default=0, ge=0)


class TripAnswer(BaseModel):
    """Verdict and explanation for one itinerary (UC-088).

    decision: safe / at_risk / risky from the fuzzy decision sets (D-035 (7): arrival-based,
    decide(p_late); p_miss is explained in "Why" but does not set the verdict). p_miss: fuzzy share
    of counted days on which the change is missed, mu_missed(slack_min) (cancelled = 1).
    p_late: fuzzy share of counted days arriving late at the destination
    (arrival_delay_min). explanations: "Why" sentences (reusing contract.Explanation, with
    evidence). days: the full replay including not-counted days. plan_b, tracks: optional.
    judged_against: "official" (T_pair) or "own" (the question's my_change_min).
    """

    question: TripQuestion
    itinerary: Itinerary
    decision: Decision
    p_miss: float | None = None
    p_late: float | None = None
    explanations: list[Explanation] = Field(default_factory=list)
    days: list[DayReplay] = Field(default_factory=list)
    plan_b: PlanB | None = None
    tracks: TrackInfo | None = None
    judged_against: Literal["official", "own"] = "official"
    provenance: Provenance

    def counted_days(self) -> list[DayReplay]:
        """Days that enter the verdict (status in COUNTED_STATUSES)."""
        return [d for d in self.days if d.counted]

    def status_counts(self) -> dict[str, int]:
        """Number of days per DayStatus (statuses without days are omitted)."""
        out: dict[str, int] = {}
        for d in self.days:
            out[d.status] = out.get(d.status, 0) + 1
        return out

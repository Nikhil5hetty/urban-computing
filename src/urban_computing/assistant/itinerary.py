"""Exact trip: trip finder, per-day replay and plan B (UC-087, D-035). App only.

Interfaces frozen by UC-085 (tests/test_exact_trip_interfaces.py); bodies are UC-087.

Inputs (all October 2026, rail only, D-035):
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
"""

from __future__ import annotations

import pandas as pd

from urban_computing.assistant.trip_contract import (
    DayReplay,
    Itinerary,
    PlanB,
    TrackInfo,
    TripQuestion,
)


def train_number(journey_id: str) -> str:
    """Train number inside a Swiss journey id: the part after the last ':' up to the
    variant suffix ('ch:1:sjyid:100015:16223-002' -> '16223'). Ids without that shape are
    returned unchanged (stripped).

    Input: journey id string. Output: train number string.
    """
    raise NotImplementedError("UC-087")


def find_stop(name: str, arrivals: pd.DataFrame) -> str:
    """Resolve a typed stop name to exactly one `arrivals.stop_name`: exact match first,
    then case- and accent-insensitive match, then a unique prefix.

    Inputs: the name, the ARRIVALS frame. Output: the canonical stop name. Raises
    ValueError if no stop or more than one stop matches (the message lists candidates).
    """
    raise NotImplementedError("UC-087")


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
    with n_days = days it occurs. `required_min` = T_pair (`t_pair`), `offered` from
    D-033; not-offered combinations are returned too, flagged.

    Inputs: question, ARRIVALS, annotated CONNECTIONS, study config. Output: itineraries
    sorted by (origin departure, destination arrival, key); empty list if none. Raises
    ValueError if `connections` lacks `t_pair` for a question with a change.
    """
    raise NotImplementedError("UC-087")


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

    Inputs: itinerary, question, ARRIVALS, annotated CONNECTIONS, study config, optional
    HRDF hub trips. Output: list of DayReplay (minutes).
    """
    raise NotImplementedError("UC-087")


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

    Inputs: a two-leg itinerary, question, ARRIVALS, annotated CONNECTIONS, study config,
    optional HUB_TRACKS. Output: PlanB, or None for a direct trip / no later train.
    """
    raise NotImplementedError("UC-087")


def planned_tracks(
    itinerary: Itinerary, days: list[DayReplay], tracks: pd.DataFrame
) -> TrackInfo | None:
    """Planned arrival track of leg 1 and departure track of leg 2 at the hub over the
    counted days (HUB_TRACKS joined on hub, operating_day and train number / journey id);
    the most frequent track each, varies=True if it differs between days.

    Inputs: two-leg itinerary, its replay, HUB_TRACKS frame. Output: TrackInfo, or None
    for a direct trip or when no track is known.
    """
    raise NotImplementedError("UC-087")

"""Invariant providers loaded by the evaluation runner (I4, I5; I1–I3 live in `run`).

- I4 (faithful answers): for every change pattern of SRQ2, the app's answer code
  (`trip_answer`) built from the pattern's counted days states the same share of missed
  days and the same verdict as the study, and the verifier (`verify_trip_answer`)
  recomputes the answer without a difference.
- I5 (sanity): the share of punctual REAL train arrivals lies in the configured band.
"""

from __future__ import annotations

import math
from pathlib import Path

import duckdb

from urban_computing.data.ingest import ingest_all
from urban_computing.data.quality import _open_events, _punctuality
from urban_computing.evaluation import registry

I4_TOLERANCE = 1e-9
_ORIGIN, _DESTINATION = "Origin", "Destination"


@registry.invariant("I5")
def punctual_arrival_sanity(ctx: registry.Context) -> registry.InvariantResult:
    """Check the configured band for the share of punctual REAL train arrivals."""
    interim = Path(ctx.paths["interim_dir"])
    if ctx.sample:
        ingest_all(Path(ctx.paths["raw_dir"]), interim / "ist")
    with duckdb.connect() as connection:
        try:
            _open_events(connection, interim)
        except FileNotFoundError as error:
            return registry.InvariantResult(False, {"reason": str(error)})
        i5, _ = _punctuality(connection, ctx.config)
    return registry.InvariantResult(i5["pass"], i5)


def _hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _pattern_parts(pattern: str) -> tuple[str, str, str, str]:
    """'IR35#2165>IR26#2571@6' -> ('IR35', '2165', 'IR26', '2571')."""
    trains = pattern.rsplit("@", 1)[0]
    arriving, departing = trains.split(">", 1)
    arr_line, arr_no = arriving.rsplit("#", 1)
    dep_line, dep_no = departing.rsplit("#", 1)
    return arr_line, arr_no, dep_line, dep_no


def pattern_answer(row: dict, days, vocab, config: dict):
    """The app's TripAnswer for one study change pattern.

    Inputs: a row of `srq2.verdicts` (hub, pattern, planned, t_mode), the pattern's counted
    days from `srq2.pattern_days` (change and required minutes), the vocabulary and a config
    whose exact trip uses the change rule with equal day weights. The legs get placeholder
    stops and clock times with the pattern's planned change time; only the change enters
    the verdict. Output: TripAnswer."""
    from urban_computing.assistant.trip_answer import trip_answer
    from urban_computing.assistant.trip_contract import (
        DayReplay,
        Itinerary,
        Leg,
        TripQuestion,
        itinerary_key,
    )

    arr_line, arr_no, dep_line, dep_no = _pattern_parts(str(row["pattern"]))
    hub, planned = str(row["hub"]), float(row["planned"])
    arrive = 8 * 60
    depart = arrive + int(round(planned))
    legs = [
        Leg(line=arr_line, train_no=arr_no, from_stop=_ORIGIN, to_stop=hub,
            planned_dep=_hhmm(arrive - 30), planned_arr=_hhmm(arrive)),
        Leg(line=dep_line, train_no=dep_no, from_stop=hub, to_stop=_DESTINATION,
            planned_dep=_hhmm(depart), planned_arr=_hhmm(depart + 30)),
    ]  # fmt: skip
    required = float(row["t_mode"])
    itinerary = Itinerary(
        key=itinerary_key(legs), legs=legs, change_at=hub, planned_change_min=planned,
        required_min=required, offered=required <= planned, planned_arrival=legs[1].planned_arr,
        n_days=len(days),
    )  # fmt: skip
    replays = []
    for d in days.itertuples(index=False):
        c, t = float(d.change), float(d.required)
        made = c >= t
        replays.append(DayReplay(
            operating_day=d.operating_day, status="made" if made else "missed_no_plan_b",
            required_min=t, actual_change_min=c, slack_min=c - t,
            caught=legs[1] if made else None, arrival_delay_min=0.0,
        ))  # fmt: skip
    group = "weekend" if row["day_type"] == "weekend" else "weekday"
    question = TripQuestion.model_validate(
        {"origin": _ORIGIN, "destination": _DESTINATION, "change_at": hub,
         "weekday_group": group, "depart_from": legs[0].planned_dep,
         "depart_to": legs[0].planned_dep},
        context={"study_config": config},
    )  # fmt: skip
    return trip_answer(question, itinerary, replays, vocab, config)


def _equal_weights(config: dict) -> dict:
    """The study config with the app's change rule and equal day weights (the study's)."""
    trip = {**(config.get("exact_trip") or {}), "verdict": "change", "yardstick": "change",
            "half_life_days": None, "min_days": 1}  # fmt: skip
    return {**config, "exact_trip": trip}


@registry.invariant("I4")
def faithful_answers(ctx: registry.Context) -> registry.InvariantResult:
    """I4: every change pattern's app answer matches the study and passes the verifier."""
    from urban_computing.assistant.trip_answer import verify_trip_answer
    from urban_computing.evaluation.srq2 import KEYS, _study
    from urban_computing.fuzzy.vocabulary import load_vocabulary

    try:
        study = _study(ctx)
    except FileNotFoundError as error:
        return registry.InvariantResult(False, {"reason": str(error)})
    config = _equal_weights(ctx.config)
    vocab = load_vocabulary(Path(ctx.paths.get("vocabulary", "config/vocabulary.yaml")))
    counted = study.days.loc[~study.days["cancelled"]]
    by_pattern = dict(iter(counted.groupby(KEYS, sort=True)))
    checked, failed = 0, []
    for row in study.verdicts.to_dict(orient="records"):
        days = by_pattern[tuple(row[k] for k in KEYS)]
        ans = pattern_answer(row, days, vocab, config)
        problems = verify_trip_answer(ans, vocab, config, I4_TOLERANCE)
        if ans.p_miss is None or not math.isclose(ans.p_miss, row["p_miss"],
                                                  abs_tol=I4_TOLERANCE):  # fmt: skip
            problems.append(f"p_miss: app {ans.p_miss}, study {row['p_miss']}")
        if ans.decision != row["fuzzy"]:
            problems.append(f"verdict: app {ans.decision}, study {row['fuzzy']}")
        checked += 1
        if problems:
            failed.append({"pattern": row["pattern"], "hub": row["hub"], "problems": problems})
    details = {"patterns_checked": checked, "n_failed": len(failed), "failed": failed[:20]}
    return registry.InvariantResult(checked > 0 and not failed, details)

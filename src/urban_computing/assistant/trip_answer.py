"""Exact trip: fuzzy verdict, "Why" sentences and view model (UC-088, D-035). App only.

Interfaces frozen by UC-085 (tests/test_exact_trip_interfaces.py); bodies are UC-088.
Pure: works on the replayed days (`itinerary.replay`), no data access.

Engine pieces reused (docs/methods.md §5, §5.4): mu_missed of the change-slack words named by
`exact_trip.slack_words` (D-038: `connection_slack_grace_minutes`, "missed" with 1 min grace;
the pre-registered `connection_slack_minutes` without the key) on slack_min (cancelled leg =
1), late / very_late of
`arrival_delay_minutes` on arrival_delay_min, the fuzzy proportion (fuzzy/truth.py), the
decision sets and `engine.decide`, the core quantifiers, and the H1.1 evidence check
(`fuzzy/evidence.py`, clusters = operating days).

Yardstick `exact_trip.yardstick` (what a change day is judged against): "official" (D-038:
the slack words on actual change - official minimum), "planned" (D-039: the slack words on
actual change - planned change time) or "change" (D-045, the app's setting): the membership
`Vocabulary.change_missed` (fuzzy/change.py) on the actual change time c around the official
minimum T of the day: the official rule "missed iff c < T" with a soft edge of w = 1 min,
fully missed at c <= T - 1, half missed at c = T, not missed from c >= T + 1. The planned
change time P only appears in the text (timetable information), not in "missed".

Verdict rule from `config["exact_trip"]["verdict"]` (UC-090):
- `change` (D-036, the app's rule): decision = decide(p_miss), the verdict is about the
  change; a direct trip is judged on the share of cancelled days. "Why" puts the change
  first, the arrival follows as information.
- `arrival` (D-035 (7)): decision = decide(p_late). p_miss never sets the verdict but is
  always explained, so a change that is often missed but cheap to miss (the next train
  arrives only a few minutes later) can be safe.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from dataclasses import field as dc_field
from datetime import date

import numpy as np

from urban_computing.assistant.contract import Evidence, Explanation, Provenance
from urban_computing.assistant.engine import (
    COUNT,
    NoDataError,
    _best_quantifier,
    _config_hash,
    decide,
    decision_sets,
)
from urban_computing.assistant.render import (
    DECISION_COLOR,
    DECISION_LABEL,
    EVIDENCE_NOTE,
    evidence_text,
    footer_text,
    truth_badge,
    truth_bar_html,
)
from urban_computing.assistant.trip_contract import (
    NOT_OFFERED_MIN,
    DayReplay,
    Itinerary,
    PlanB,
    TrackInfo,
    TripAnswer,
    TripQuestion,
)
from urban_computing.fuzzy.evidence import (
    DEFAULT_INTERVAL,
    evidence_interval,
    interval_from_sums,
    lowest_truth,
    passes_evidence,
)
from urban_computing.fuzzy.miner import QUANTIFIER_TEXT
from urban_computing.fuzzy.truth import fuzzy_proportion
from urban_computing.fuzzy.vocabulary import Vocabulary

# Explanation.summarizer / .restriction markers of the exact-trip sentences.
OFFICIAL_SLACK = "connection_slack_minutes"  # pre-registered words (methods §1)
GRACE_SLACK = "connection_slack_grace_minutes"  # 1 min grace (D-038, UC-095)
MISSED = f"{GRACE_SLACK}:missed"  # marker under the app's configured words (study.yaml)
MISSED_OFFICIAL = f"{OFFICIAL_SLACK}:missed"
CHANGE_WORD = "change_missed"  # D-045: Vocabulary.change_missed (config/vocabulary.yaml)
MISSED_CHANGE = f"{CHANGE_WORD}:missed"  # count sentence marker under the change yardstick
ENOUGH_CHANGE = f"{CHANGE_WORD}:enough_time"  # quantified sentence on 1 - p_miss (D-045)
LATE = "arrival_delay_minutes:late|very_late"  # max(mu_late, mu_very_late)
CANCELLED = "leg_cancelled"  # count sentence of a direct trip with cancelled days
TRIP_ARRIVAL = "trip_arrival"  # restriction: the counted days with a measured arrival
TRIP_CHANGE = "trip_change"  # restriction: the counted days (change at the hub)
MISSED_STATUSES = ("missed_plan_b", "missed_no_plan_b")
SKIPPED_STATUSES = ("not_planned", "timetable_changed", "no_data")
VERDICT_RULES = ("change", "arrival")  # config exact_trip.verdict (D-036 / D-035 (7))
DEFAULT_VERDICT = "change"  # D-036: the app's rule when the config names none

_DAYS = {"weekday": "weekdays", "monday": "Mondays", "friday": "Fridays",
         "weekend": "weekend days", "all": "days"}  # fmt: skip
_DAY = {"weekday": "weekday", "monday": "Monday", "friday": "Friday",
        "weekend": "weekend day", "all": "day"}  # fmt: skip
STATUS_LABEL = {  # UC-094: what the data shows (time to change), not "made / missed"
    "made": "enough time to change",
    "missed_plan_b": "too little time, next train",
    "missed_no_plan_b": "too little time, no later train found",
    "not_planned": "not planned (skipped)",
    "timetable_changed": "timetable changed (skipped)",
    "no_data": "no data (skipped)",
}


# ---------------------------------------------------------------------------- statistics


@dataclass(frozen=True)
class _Stats:
    """Everything the verdict and the sentences use, recomputed from the days."""

    direct: bool
    n: int  # counted days
    mu_miss: np.ndarray  # one membership per counted day (empty for a direct trip)
    miss_days: np.ndarray  # cluster ids (day ordinals) of mu_miss
    p_miss: float | None
    k_miss: int  # counted days with status missed_*
    k_cancelled: int  # counted days with a cancelled leg
    k_no_plan_b: int  # counted days with status missed_no_plan_b
    miss_costs: tuple[float, ...]  # arrival delays on missed days that have one
    mu_late: np.ndarray  # one membership per counted day with an arrival delay
    late_days: np.ndarray
    p_late: float
    n_late: int
    k_late_full: int  # arrival delay >= full lateness (late fully true)
    k_late_part: int  # arrival delay strictly between the late rise's ends
    words: str = OFFICIAL_SLACK  # change-slack words (`slack_words`)
    grace: float = 0.0  # minutes short that still count as not missed (`grace_of`)
    k_beyond_grace: int = 0  # counted, not cancelled days more than `grace` short
    yardstick: str = "official"  # `yardstick`: the slack is against official or planned
    planned_min: float | None = None  # planned change time (yardstick planned)
    full: float = 0.5  # minutes short from which "missed" is fully true (`grace_of`)
    k_kept: int = 0  # planned: counted days at most `grace` short of the planned time
    k_lost_full: int = 0  # planned: counted, not cancelled days `full` or more short
    w_miss: np.ndarray = dc_field(default_factory=lambda: np.zeros(0))  # D-040: day weights
    w_late: np.ndarray = dc_field(default_factory=lambda: np.zeros(0))
    k_official: int = 0  # change: counted, not cancelled days with c >= T (crisp made)
    k_short_full: int = 0  # change: counted, not cancelled days with c <= T - full
    required: float | None = None  # change: T if the same on every counted day, else None


def verdict_rule(config: dict) -> str:
    """The exact-trip verdict rule of the study config: `exact_trip.verdict`, "change"
    (D-036) or "arrival" (D-035 (7)); "change" if the config names none. Raises ValueError
    for another value."""
    rule = str(((config or {}).get("exact_trip") or {}).get("verdict") or DEFAULT_VERDICT)
    if rule not in VERDICT_RULES:
        raise ValueError(f"exact_trip.verdict must be one of {VERDICT_RULES}, got {rule!r}")
    return rule


YARDSTICKS = ("official", "planned", "change")  # D-039, D-045: exact_trip.yardstick


def yardstick(config: dict) -> str:
    """What the exact-trip change is judged against: "change" (D-045, the app's setting) =
    the change membership, the official rule c < T with a soft edge of 1 min around T,
    "planned" (D-039) = the planned change time of the connection, "official" = the official
    minimum transfer time (D-033; default without the key). Raises ValueError for another
    value."""
    value = str(((config or {}).get("exact_trip") or {}).get("yardstick") or "official")
    if value not in YARDSTICKS:
        raise ValueError(f"exact_trip.yardstick must be one of {YARDSTICKS}, got {value!r}")
    return value


def reference_day(config: dict) -> date:
    """D-040: the day the recency weights count back from: `exact_trip.window.end` (the
    app's data window, UC-099), else the end of `data.period`."""
    trip = (config or {}).get("exact_trip") or {}
    end = (trip.get("window") or {}).get("end") or (config or {})["data"]["period"]["end"]
    return end if isinstance(end, date) else date.fromisoformat(str(end))


def day_weights(days: list[date], config: dict) -> np.ndarray:
    """D-040: recency weight of each day, 2^(-age / exact_trip.half_life_days) with age in
    days before `reference_day`; all 1 without a half-life (the unweighted mean)."""
    half_life = ((config or {}).get("exact_trip") or {}).get("half_life_days")
    if not half_life or not days:
        return np.ones(len(days), dtype=np.float64)
    ref = reference_day(config)
    ages = np.array([max(0, (ref - d).days) for d in days], dtype=np.float64)
    return np.power(2.0, -ages / float(half_life))


def weighted_share(mu: np.ndarray, w: np.ndarray) -> float:
    """D-040: Σ w μ / Σ w, the fuzzy proportion with day weights (= the mean if all w = 1)."""
    mu, w = np.asarray(mu, dtype=np.float64), np.asarray(w, dtype=np.float64)
    if not mu.size:
        return fuzzy_proportion(mu)
    return float((w * mu).sum() / w.sum())


def effective_days(w: np.ndarray) -> float:
    """Kish's effective number of days, (Σw)² / Σw² (= the number of days if all w = 1)."""
    w = np.asarray(w, dtype=np.float64)
    return float(w.sum() ** 2 / (w * w).sum()) if w.size else 0.0


def weighted_evidence(mu: np.ndarray, w: np.ndarray, Q, level: float, method: str) -> dict:
    """D-040: the evidence check of `evidence_interval` (one cluster per day) with day
    weights: every day is a cluster of size w, and the number of clusters is the effective
    number of days, so `interval_from_sums` gives the weighted CR1 interval (t on n_eff - 1
    df) unchanged. Equal to `evidence_interval` if all w = 1. Keys as there.

    The weights are first rescaled to sum to n_eff (then Σw² = n_eff too), so the result does
    not depend on their scale: the CR1 part never did, but its zero-variation guard
    (Clopper-Pearson on Σw rows) did, and the weights' scale moves with the window's end."""
    mu, w = np.asarray(mu, dtype=np.float64), np.asarray(w, dtype=np.float64)
    if w.size and w.sum() > 0:
        w = w * (effective_days(w) / w.sum())
    s = w * mu
    ci = interval_from_sums(
        w.sum(), s.sum(), effective_days(w), (s * s).sum(), (w * s).sum(), (w * w).sum(),
        level=level, method=method,
    )  # fmt: skip
    out = {"n": float(mu.size), "n_clusters": effective_days(w)}
    for k, v in ci.items():
        out[k] = bool(v) if k == "zero_variation" else float(v)
    out["v_low"] = float(lowest_truth(Q, ci["lo"], ci["hi"]))
    return out


def slack_words(config: dict) -> str:
    """The change-slack words the exact trip judges with: `exact_trip.slack_words` (D-038),
    else the pre-registered `connection_slack_minutes`."""
    return str(((config or {}).get("exact_trip") or {}).get("slack_words") or OFFICIAL_SLACK)


def grace_of(missed) -> tuple[float, float]:
    """(grace, full) of a 'missed' trapezoid with an open left shoulder, minutes short of the
    required change time: not missed up to `grace` short, fully missed from `full` short
    (official words: 0 and 0.5; D-038 grace words: 1 and 3)."""
    return max(0.0, -float(missed.d)), -float(missed.c)


def _minute_text(x: float) -> str:
    return f"{x:g} minute" if x == 1 else f"{x:g} minutes"


def cancelled_share(s: _Stats) -> float:
    """Direct trip: share of counted days with a cancelled train, in [0, 1] (the fuzzy
    proportion of a crisp 0/1 membership)."""
    return s.k_cancelled / s.n if s.n else 0.0


def _decision_input(s: _Stats, rule: str) -> tuple[float, str]:
    """(share the decision is taken on, its name): p_miss (change rule, two legs), the
    cancelled share (change rule, direct trip) or p_late (arrival rule)."""
    if rule == "arrival":
        return s.p_late, "p_late"
    if s.direct:
        return cancelled_share(s), "the cancelled share"
    assert s.p_miss is not None
    return s.p_miss, "p_miss"


def _late_bounds(vocab: Vocabulary) -> tuple[float, float]:
    """(from, full): `late` rises from `from` minutes and is fully true from `full`."""
    late = vocab.summarizers["arrival_delay_minutes"]["late"]
    return float(late.a), float(late.b)  # type: ignore[arg-type]


def _stats(
    itinerary: Itinerary,
    days: list[DayReplay],
    vocab: Vocabulary,
    words: str = OFFICIAL_SLACK,
    stick: str = "official",
    config: dict | None = None,
) -> _Stats:
    """Memberships and counts of the counted days; `words` = change-slack words
    (`slack_words`); `stick` = `yardstick`: with "planned" the slack is actual change time -
    planned change time (D-039), else the replay's slack against the required minimum.
    Raises NoDataError if no day counts or no counted day has an arrival delay at the
    destination."""
    counted = [d for d in days if d.counted]
    if not counted:
        statuses = sorted({d.status for d in days})
        raise NoDataError(
            f"no counted day for itinerary {itinerary.key!r} (day statuses: {statuses})"
        )
    direct = len(itinerary.legs) == 1
    change = stick == "change" and not direct  # D-045
    if change:
        cm = vocab.change_missed
        words = CHANGE_WORD
        # slack = c - T: not missed from +w (grace = -w), fully missed from w short of T
        grace, miss_full = -float(cm.width_min), float(cm.width_min)
    else:
        missed_fn = vocab.summarizers[words]["missed"]
        grace, miss_full = grace_of(missed_fn)
    planned = (
        None if direct or stick not in ("planned", "change") else itinerary.planned_change_min
    )  # fmt: skip

    def required_of(d: DayReplay) -> float | None:
        return d.required_min if d.required_min is not None else itinerary.required_min

    def slack_of(d: DayReplay) -> float | None:
        if change:  # D-045: c - T of the day (the official rule's slack)
            req = required_of(d)
            if d.actual_change_min is None or req is None:
                return None
            return d.actual_change_min - req
        if planned is None:
            return d.slack_min
        return None if d.actual_change_min is None else d.actual_change_min - planned

    def mu_of(d: DayReplay, slack: float) -> float:
        if change:
            assert d.actual_change_min is not None
            req = required_of(d)
            if req is None:
                raise NoDataError(f"no official minimum for {d.operating_day} of {itinerary.key!r}")
            return float(cm(np.asarray(d.actual_change_min), req))
        return float(np.asarray(missed_fn(np.asarray(slack))))

    mu_miss: list[float] = []
    if not direct:
        for d in counted:
            slack = slack_of(d)
            if d.cancelled or (slack is None and d.status in MISSED_STATUSES):
                mu_miss.append(1.0)
            elif slack is None:  # change made, slack unknown
                mu_miss.append(0.0)
            else:
                mu_miss.append(mu_of(d, slack))
    known = [slack_of(d) for d in counted if not d.cancelled and slack_of(d) is not None]
    timed_change = [d for d in counted if not d.cancelled and d.actual_change_min is not None
                    and required_of(d) is not None]  # fmt: skip
    k_official = sum(1 for d in timed_change if d.actual_change_min >= required_of(d))  # type: ignore[operator]
    k_short_full = sum(1 for d in timed_change if d.actual_change_min <= required_of(d) - miss_full)  # type: ignore[operator]
    reqs = {required_of(d) for d in counted if not d.cancelled}
    required = next(iter(reqs)) if len(reqs) == 1 else None
    timed = [d for d in counted if d.arrival_delay_min is not None]
    if not timed:
        raise NoDataError(
            f"no counted day of itinerary {itinerary.key!r} has an arrival delay at the destination"
        )
    arr = vocab.summarizers["arrival_delay_minutes"]
    delays = np.array([d.arrival_delay_min for d in timed], dtype=np.float64)
    mu_late = np.maximum(arr["late"](delays), arr["very_late"](delays))
    lo, full = _late_bounds(vocab)
    missed = [d for d in counted if d.status in MISSED_STATUSES]
    mu_m = np.array(mu_miss, dtype=np.float64)
    w_miss = day_weights([d.operating_day for d in counted], config or {}) if not direct else (
        np.zeros(0)
    )  # fmt: skip
    w_late = day_weights([d.operating_day for d in timed], config or {})
    return _Stats(
        direct=direct,
        n=len(counted),
        mu_miss=mu_m,
        miss_days=np.array([d.operating_day.toordinal() for d in counted]),
        p_miss=None if direct else weighted_share(mu_m, w_miss),
        k_miss=len(missed),
        k_cancelled=sum(d.cancelled for d in counted),
        k_no_plan_b=sum(d.status == "missed_no_plan_b" for d in counted),
        miss_costs=tuple(
            float(d.arrival_delay_min) for d in missed if d.arrival_delay_min is not None
        ),
        mu_late=mu_late,
        late_days=np.array([d.operating_day.toordinal() for d in timed]),
        p_late=weighted_share(mu_late, w_late),
        n_late=len(timed),
        k_late_full=int((delays >= full).sum()),
        k_late_part=int(((delays > lo) & (delays < full)).sum()),
        words=words,
        grace=grace,
        k_beyond_grace=sum(
            1
            for d in missed
            if not d.cancelled and d.slack_min is not None and d.slack_min < -grace
        ),  # fmt: skip
        yardstick=stick,
        planned_min=planned,
        full=miss_full,
        k_kept=sum(1 for x in known if x >= -grace),  # type: ignore[operator]
        k_lost_full=sum(1 for x in known if x <= -miss_full),  # type: ignore[operator]
        w_miss=w_miss,
        w_late=w_late,
        k_official=k_official if change else 0,
        k_short_full=k_short_full if change else 0,
        required=required if change else None,
    )


# ---------------------------------------------------------------------------- sentences


def _days_word(question: TripQuestion, n: int) -> str:
    return (_DAY if n == 1 else _DAYS)[question.weekday_group]


def _on(question: TripQuestion, q: str) -> str:
    """'On few weekdays', 'On about half of the weekdays', 'On most weekdays'."""
    days = _DAYS[question.weekday_group]
    if q == "about_half":
        return f"On about half of the {days}"
    return f"On {QUANTIFIER_TEXT.get(q, q.replace('_', ' ')).lower()} {days}"


def _minutes(x: float) -> int:
    """Whole minutes, half up (2.5 -> 3)."""
    return int(math.floor(x + 0.5))


def time_needed(question: TripQuestion, itinerary: Itinerary, days: list[DayReplay]) -> str:
    """The change time the days are judged against, as words (UC-094): 'your 4 minutes'
    (my_change_min), 'the official 6 minutes' (T_pair, the same on every counted day), or
    'the official minimum change time' (T_pair differed between the counted days)."""
    if question.my_change_min is not None:
        return f"your {_minutes_word(float(question.my_change_min))}"
    req = itinerary.required_min
    found = {d.required_min for d in days if d.counted and d.required_min is not None}
    if req is None or found - {req}:
        return "the official minimum change time"
    return f"the official {_minutes_word(float(req))}"


def _minutes_word(x: float) -> str:
    return f"{x:g} minute" if x == 1 else f"{x:g} minutes"


def _base_need(need: str) -> str:
    """'the official 6 minutes' -> 'the official change time', 'your 4 minutes' -> 'your
    change time' (for the quantified sentence, which states no number)."""
    return "your change time" if need.startswith("your ") else "the official change time"


def change_quantifier_sentence(
    question: TripQuestion, hub: str, q: str, need: str, grace: float = 0.0
) -> str:
    """'On few weekdays you have less than the official change time at Bern.' (UC-094:
    the data shows the time to change, not whether the passenger caught the train); with
    grace (D-038) 'On few weekdays you are more than 1 minute short of the official change
    time at Bern.'"""
    if grace > 0:
        return (
            f"{_on(question, q)} you are more than {_minute_text(grace)} short of "
            f"{_base_need(need)} at {hub}."
        )
    return f"{_on(question, q)} you have less than {_base_need(need)} at {hub}."


def arrival_quantifier_sentence(
    question: TripQuestion, destination: str, q: str, vocab: Vocabulary
) -> str:
    """'On few weekdays you reach Zürich HB 5 or more minutes late.' (5 = where `late` is
    fully true in config/vocabulary.yaml)."""
    _, full = _late_bounds(vocab)
    return f"{_on(question, q)} you reach {destination} {full:g} or more minutes late."


def arrival_count_sentence(
    question: TripQuestion, destination: str, s: _Stats, vocab: Vocabulary
) -> str:
    """Crisp counts behind p_late, e.g. 'You reached Zürich HB 5 or more minutes late on 2
    of 6 weekdays.' (+ '(3 to 5 minutes late on 1 more)' for partly late days, + '; 1
    weekday with no measured arrival is left out' for counted days without arrival delay),
    or 'You reached Zürich HB at most 3 minutes late on all 4 weekdays.'"""
    lo, full = _late_bounds(vocab)
    n, unit = s.n_late, _days_word(question, s.n_late)
    if s.k_late_full == 0 and s.k_late_part == 0:
        span = f"all {n} {unit}" if n > 1 else f"1 of 1 {unit}"
        text = f"You reached {destination} at most {lo:g} minutes late on {span}"
    else:
        text = (
            f"You reached {destination} {full:g} or more minutes late on {s.k_late_full} "
            f"of {n} {unit}"
        )
        if s.k_late_part:
            text += f" ({lo:g} to {full:g} minutes late on {s.k_late_part} more)"
    left_out = s.n - s.n_late
    if left_out:
        verb = "is" if left_out == 1 else "are"
        text += (
            f"; {left_out} {_days_word(question, left_out)} with no measured arrival {verb} "
            "left out"
        )
    return text + "."


def planned_quantifier_sentence(question: TripQuestion, hub: str, q: str, planned: float) -> str:
    """D-039: 'On most weekdays you get the planned 12 minutes to change at Bern.' (the
    quantifier is on the share of days that keep the planned time, 1 - p_miss)."""
    return f"{_on(question, q)} you get the planned {_minute_text(planned)} to change at {hub}."


def change_enough_sentence(
    question: TripQuestion, hub: str, q: str, planned: float, required: float | None
) -> str:
    """D-045: 'On most weekdays you have enough time to change at Bern (planned 12 min,
    official minimum 6 min).' The quantifier is on 1 - p_miss, the share of days with enough
    time under the change membership; without one official minimum for all counted days
    '(planned 12 min)'."""
    anchors = f"planned {planned:g} min"
    if required is not None and required != planned:
        anchors += f", official minimum {required:g} min"
    elif required is not None:
        anchors += " = official minimum"
    return f"{_on(question, q)} you have enough time to change at {hub} ({anchors})."


def _miss_cost(text: str, connecting: str, destination: str, s: _Stats, vocab: Vocabulary) -> str:
    """Append what a missed connecting train cost (as `planned_count_sentence`)."""
    if not s.miss_costs:
        return text
    _, late_full = _late_bounds(vocab)
    worst = max(s.miss_costs)
    cost, many = _minutes(worst), len(s.miss_costs) > 1
    then = f" If you miss the {connecting}, the next train"
    if cost <= 0:
        return text + f"{then} still gets you to {destination} on time."
    if worst < late_full:
        bound = "at most" if many else "only"
        return text + f"{then} gets you there {bound} about {cost} min later."
    return text + f"{then} gets you there {'up to ' if many else ''}{cost} min later."


def change_count_sentence_d045(
    question: TripQuestion, hub: str, connecting: str, destination: str, s: _Stats,
    vocab: Vocabulary,
) -> str:  # fmt: skip
    """D-045, the crisp counts at the edges of the change membership (official minimum T,
    soft edge w): 'At Olten (planned 6 min, official minimum 5 min) you had 6 or more
    minutes on 30 of 65 weekdays, at least the official 5 minutes on 47, and 4 minutes or
    less on 15.' (6 = T + w: not missed, 5 = T: the official rule, 4 = T - w: fully
    missed), plus cancelled days and what a missed connecting train cost. Without one
    official minimum for all counted days the edges are named relative to it."""
    assert s.planned_min is not None
    n, unit = s.n, _days_word(question, s.n)
    w = s.full  # the soft edge's half-width (change: full = w, grace = -w)
    span = (f"all {n} {unit}" if n > 1 else f"1 of 1 {unit}") if s.k_kept == n else (
        f"{s.k_kept} of {n} {unit}"
    )  # fmt: skip
    if s.required is None:
        text = (f"At {hub} (planned {_minute_text(s.planned_min)}) you had at least "
                f"{_minute_text(w)} more than the official minimum on {span}, at least the "
                f"official minimum on {s.k_official}")  # fmt: skip
        short = f"{_minute_text(w)} or more less than it"
    else:
        anchors = (f"planned {s.planned_min:g} min, official minimum {s.required:g} min"
                   if s.required != s.planned_min
                   else f"planned {s.planned_min:g} min = official minimum")  # fmt: skip
        text = (
            f"At {hub} ({anchors}) you had {s.required + w:g} or more minutes on {span}, "
            f"at least the official {_minute_text(s.required)} on {s.k_official}"
        )
        short = f"{_minute_text(s.required - w)} or less" if s.required - w > 0 else (
            "no time at all"
        )  # fmt: skip
    text += f", and {short} on {s.k_short_full}"
    if s.k_cancelled:
        text += f"; on {s.k_cancelled} more a train was cancelled"
    return _miss_cost(text + ".", connecting, destination, s, vocab)


def planned_count_sentence(
    question: TripQuestion, hub: str, connecting: str, destination: str, s: _Stats,
    vocab: Vocabulary,
) -> str:  # fmt: skip
    """D-039, the crisp count behind p_miss: 'You had at least 11 of the planned 12 minutes
    at Bern on 15 of 19 weekdays, and 3 or more minutes less on 2.' (11 = planned - grace),
    plus what a missed connecting train cost, as `change_count_sentence`."""
    assert s.planned_min is not None
    n, unit = s.n, _days_word(question, s.n)
    keep = s.planned_min - s.grace
    span = (f"all {n} {unit}" if n > 1 else f"1 of 1 {unit}") if s.k_kept == n else (
        f"{s.k_kept} of {n} {unit}"
    )  # fmt: skip
    text = (
        f"You had at least {keep:g} of the planned {_minute_text(s.planned_min)} at {hub} on {span}"
    )
    if s.k_lost_full:
        text += f", and {s.full:g} or more minutes less on {s.k_lost_full}"
    if s.k_cancelled:
        text += f"; on {s.k_cancelled} more a train was cancelled"
    text += "."
    if s.miss_costs:
        _, late_full = _late_bounds(vocab)
        worst = max(s.miss_costs)
        cost, many = _minutes(worst), len(s.miss_costs) > 1
        then = f" If you miss the {connecting}, the next train"
        if cost <= 0:
            text += f"{then} still gets you to {destination} on time."
        elif worst < late_full:
            text += f"{then} gets you there {'at most' if many else 'only'} about {cost} min later."
        else:
            text += f"{then} gets you there {'up to ' if many else ''}{cost} min later."
    return text


def change_count_sentence(
    question: TripQuestion,
    hub: str,
    connecting: str,
    destination: str,
    s: _Stats,
    vocab: Vocabulary,
    need: str,
) -> str:
    """Crisp count behind p_miss with what a miss would cost (UC-094 wording), e.g. 'On 1
    of 6 weekdays you had less than the official 6 minutes at Bern. If you then miss the
    IR16, the next train gets you there 29 min later.' or, when every such day still
    arrived less than 5 minutes late (cheap to miss, D-035 (7)), '... If you then miss the
    IR16, the next train gets you there at most about 4 min later.' With grace (D-038) the
    days beyond it are named ('..., 13 of them by more than 1 minute.'). Days with a cancelled
    train are named apart ('..., and on 1 more a train was cancelled.'). The cost is the
    largest arrival delay at the destination on a missed day (whole minutes, half up); 5 =
    where `late` is fully true (config/vocabulary.yaml). need: `time_needed`."""
    n, unit = s.n, _days_word(question, s.n)
    if s.k_miss == 0:
        span = f"all {n} {unit}" if n > 1 else f"1 of 1 {unit}"
        return f"On {span} you had at least {need} at {hub}."
    short, c = s.k_miss - s.k_cancelled, s.k_cancelled
    if short:
        text = f"On {short} of {n} {unit} you had less than {need} at {hub}"
        if s.grace > 0:  # D-038: how many of them count towards "missed"
            text += f", {s.k_beyond_grace} of them by more than {_minute_text(s.grace)}"
        text += f", and on {c} more a train was cancelled." if c else "."
    elif c < n:
        text = (
            f"A train was cancelled on {c} of {n} {unit}; on the other {n - c} you had at "
            f"least {need} at {hub}."
        )
    else:
        text = f"A train was cancelled on all {n} {unit}." if n > 1 else (
            f"A train was cancelled on 1 of 1 {unit}."
        )  # fmt: skip
    if s.miss_costs:
        _, full = _late_bounds(vocab)
        worst = max(s.miss_costs)
        cost, many = _minutes(worst), len(s.miss_costs) > 1
        then = f" If you then miss the {connecting}, the next train"
        if cost <= 0:
            text += f"{then} still gets you to {destination} on time"
        elif worst < full:
            text += f"{then} gets you there {'at most' if many else 'only'} about {cost} min later"
        else:
            text += f"{then} gets you there {'up to ' if many else ''}{cost} min later"
        if s.k_no_plan_b:
            text += f"; no later train was found on {s.k_no_plan_b} of those days"
        text += "."
    elif s.k_no_plan_b:
        text += " No later train was found " + (
            "that day." if s.k_no_plan_b == 1 else "on those days."
        )
    return text


def cancelled_count_sentence(question: TripQuestion, line: str, s: _Stats) -> str:
    """Direct trip: 'The IC1 was cancelled on 1 of 6 weekdays.', or without a cancelled
    day (shown only under the change rule) 'The IC1 ran on all 6 weekdays.'"""
    if s.k_cancelled == 0:
        span = (
            f"all {s.n} {_days_word(question, s.n)}"
            if s.n > 1
            else (f"1 of 1 {_days_word(question, 1)}")
        )
        return f"The {line} ran on {span}."
    return f"The {line} was cancelled on {s.k_cancelled} of {s.n} {_days_word(question, s.n)}."


def _count(sentence: str, summarizer: str, restriction: str, n: int) -> Explanation:
    """A crisp count sentence (no truth badge; truth 1 like the engine's measured share)."""
    return Explanation(
        sentence=sentence,
        quantifier=COUNT,
        summarizer=summarizer,
        restriction=restriction,
        truth=1.0,
        coverage=1.0,
        quality=None,
        n=n,
    )


def _quantified(
    p: float,
    mu: np.ndarray,
    clusters: np.ndarray,
    sentence_of,
    summarizer: str,
    restriction: str,
    vocab: Vocabulary,
    config: dict,
    weights: np.ndarray | None = None,
) -> Explanation | None:
    """Best core-quantifier sentence on share p, kept only if truth >= beta and it passes
    the H1.1 evidence check (clusters = operating days, `mining.evidence_ci_level`,
    `mining.evidence_interval`); with day weights (D-040) the weighted check
    (`weighted_evidence`); else None."""
    mining = config["mining"]
    beta = float(mining["beta"])
    q, truth = _best_quantifier(p, vocab)
    if math.isnan(truth) or truth < beta:
        return None
    level = float(mining.get("evidence_ci_level", 0.95))
    method = str(mining.get("evidence_interval", DEFAULT_INTERVAL))
    w = None if weights is None else np.asarray(weights, dtype=np.float64)
    if w is not None and w.size and not np.allclose(w, 1.0):
        ev = weighted_evidence(mu, w, vocab.quantifiers["core"][q], level, method)
    else:
        ev = evidence_interval(mu, clusters, vocab.quantifiers["core"][q], level, method)
    if not passes_evidence(ev["n_clusters"], ev["v_low"], beta):
        return None
    return Explanation(
        sentence=sentence_of(q),
        quantifier=q,
        summarizer=summarizer,
        restriction=restriction,
        truth=truth,
        coverage=1.0,
        quality=truth,
        n=int(ev["n"]),
        evidence=Evidence(
            interval=method,
            level=level,
            lo=ev["lo"],
            hi=ev["hi"],
            v_low=ev["v_low"],
            n_clusters=int(round(ev["n_clusters"])),
            zero_variation=bool(ev["zero_variation"]),
        ),
    )


def _explanations(
    question: TripQuestion,
    itinerary: Itinerary,
    s: _Stats,
    vocab: Vocabulary,
    config: dict,
    days: list[DayReplay],
) -> list[Explanation]:
    """'Why': the verdict's input first. Arrival rule: arrival, then the change. Change
    rule: the change (direct trip: the cancelled count, always), then the arrival as
    information. Per input the best core-quantifier sentence if it passes the evidence
    check, then the count sentence (always). Under the arrival rule a direct trip has no
    change sentences, only a count of cancelled days if one was cancelled."""
    arrival = _arrival_explanations(question, itinerary, s, vocab, config)
    change = _change_explanations(question, itinerary, s, vocab, config, days)
    if verdict_rule(config) == "change":
        if s.direct:
            line = itinerary.legs[0].line
            cancelled = _count(cancelled_count_sentence(question, line, s), CANCELLED,
                               TRIP_CHANGE, s.n)  # fmt: skip
            return [cancelled, *arrival]
        return [*change, *arrival]
    return [*arrival, *change]


def _arrival_explanations(
    question: TripQuestion,
    itinerary: Itinerary,
    s: _Stats,
    vocab: Vocabulary,
    config: dict,
) -> list[Explanation]:
    """Arrival sentences: the quantified one if it passes, then the count (always)."""
    dest = itinerary.legs[-1].to_stop
    out: list[Explanation] = []
    q_late = _quantified(
        s.p_late,
        s.mu_late,
        s.late_days,
        lambda q: arrival_quantifier_sentence(question, dest, q, vocab),
        LATE,
        TRIP_ARRIVAL,
        vocab,
        config,
        s.w_late,
    )
    if q_late is not None:
        out.append(q_late)
    out.append(_count(arrival_count_sentence(question, dest, s, vocab), LATE, TRIP_ARRIVAL,
                      s.n_late))  # fmt: skip
    return out


def _change_explanations(
    question: TripQuestion,
    itinerary: Itinerary,
    s: _Stats,
    vocab: Vocabulary,
    config: dict,
    days: list[DayReplay],
) -> list[Explanation]:
    """Change sentences (quantified if it passes, then the count); a direct trip: the
    cancelled count if a counted day was cancelled, else nothing."""
    dest = itinerary.legs[-1].to_stop
    out: list[Explanation] = []
    if s.direct:
        if s.k_cancelled:
            line = itinerary.legs[0].line
            out.append(_count(cancelled_count_sentence(question, line, s), CANCELLED,
                              TRIP_CHANGE, s.n))  # fmt: skip
        return out
    hub = itinerary.change_at or itinerary.legs[0].to_stop
    connecting = itinerary.legs[1].line
    need = time_needed(question, itinerary, days)
    marker = f"{s.words}:missed"
    assert s.p_miss is not None
    if s.words == CHANGE_WORD:  # D-045: the official rule with a soft edge around T
        assert s.planned_min is not None
        planned_c, required = s.planned_min, s.required
        q_enough = _quantified(
            1.0 - s.p_miss,
            1.0 - s.mu_miss,
            s.miss_days,
            lambda q: change_enough_sentence(question, hub, q, planned_c, required),
            ENOUGH_CHANGE,
            TRIP_CHANGE,
            vocab,
            config,
            s.w_miss,
        )
        if q_enough is not None:
            out.append(q_enough)
        sentence = change_count_sentence_d045(question, hub, connecting, dest, s, vocab)
        out.append(_count(sentence, MISSED_CHANGE, TRIP_CHANGE, s.n))
        return out
    if s.planned_min is not None:  # D-039: judged against the planned change time
        planned = s.planned_min
        q_keep = _quantified(
            1.0 - s.p_miss,
            1.0 - s.mu_miss,
            s.miss_days,
            lambda q: planned_quantifier_sentence(question, hub, q, planned),
            f"{s.words}:kept_planned",
            TRIP_CHANGE,
            vocab,
            config,
            s.w_miss,
        )
        if q_keep is not None:
            out.append(q_keep)
        sentence = planned_count_sentence(question, hub, connecting, dest, s, vocab)
        out.append(_count(sentence, marker, TRIP_CHANGE, s.n))
        return out
    q_miss = _quantified(
        s.p_miss,
        s.mu_miss,
        s.miss_days,
        lambda q: change_quantifier_sentence(question, hub, q, need, s.grace),
        marker,
        TRIP_CHANGE,
        vocab,
        config,
        s.w_miss,
    )
    if q_miss is not None:
        out.append(q_miss)
    sentence = change_count_sentence(question, hub, connecting, dest, s, vocab, need)
    out.append(_count(sentence, marker, TRIP_CHANGE, s.n))
    return out


# ---------------------------------------------------------------------------- public


def trip_answer(
    question: TripQuestion,
    itinerary: Itinerary,
    days: list[DayReplay],
    vocab: Vocabulary,
    config: dict,
    plan_b: PlanB | None = None,
    tracks: TrackInfo | None = None,
) -> TripAnswer:
    """Verdict and explanation for one itinerary from its counted days.

    p_miss = fuzzy proportion of mu_missed(slack_min) (cancelled = 1); p_late = fuzzy
    proportion of max(mu_late, mu_very_late)(arrival_delay_min). Decision by the config's
    `exact_trip.verdict` (`verdict_rule`): "change" (D-036) = decide(p_miss), a direct trip
    decide(share of cancelled days); "arrival" (D-035 (7)) = decide(p_late), p_miss is
    explained, not decisive.
    Explanations: the best core-quantifier sentence on each input with its truth and n,
    kept only if it passes the evidence check (clusters = days); a count sentence
    ("On 1 of 5 weekdays you had less than the official 6 minutes at Bern.", UC-094).

    Inputs: question, itinerary, replayed days, vocabulary, study config, optional plan B
    and planned tracks. Output: TripAnswer. Raises `engine.NoDataError` if no day counts.

    Details (docs/methods.md §5.4): only `COUNTED_STATUSES` days enter; a slack of None on
    a missed day counts as missed (1), on a made day as made (0); days without an arrival
    delay (no later train found) are left out of p_late and named in the arrival count
    sentence; NoDataError also if no counted day has an arrival delay. p_miss is None for a
    direct trip (no change). Shares are in [0, 1], times in minutes.
    """
    if itinerary.change_at != question.change_at:
        raise ValueError(
            f"itinerary changes at {itinerary.change_at!r}, the question at {question.change_at!r}"
        )
    s = _stats(itinerary, days, vocab, slack_words(config), yardstick(config), config)
    decision = decide(_decision_input(s, verdict_rule(config))[0], decision_sets(config))
    period = config["data"]["period"]
    return TripAnswer(
        question=question,
        itinerary=itinerary,
        decision=decision,
        p_miss=s.p_miss,
        p_late=s.p_late,
        explanations=_explanations(question, itinerary, s, vocab, config, days),
        days=list(days),
        plan_b=plan_b,
        tracks=tracks,
        judged_against="official" if question.my_change_min is None else "own",
        provenance=Provenance(
            period=f"{period['start']}..{period['end']}",
            config_hash=_config_hash(config),
        ),
    )


def _close(a: float | None, b: float | None, tol: float) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def verify_trip_answer(
    ans: TripAnswer, vocab: Vocabulary, config: dict, tol: float = 1e-9
) -> list[str]:
    """Recompute p_miss, p_late, the decision (with the config's verdict rule, as
    `trip_answer`) and every explanation truth / n from `ans.days` (faithfulness check,
    like invariant I4 for connections).

    Inputs: a TripAnswer, vocabulary, study config, absolute tolerance. Output: list of
    mismatch messages, empty if the answer is faithful.

    Also rebuilds every sentence (quantifier and count sentences, in order), its evidence
    interval and pass status, and checks `judged_against` against the question.
    """
    try:
        s = _stats(ans.itinerary, ans.days, vocab, slack_words(config), yardstick(config), config)
    except NoDataError as err:
        return [f"days: {err}"]
    out: list[str] = []
    if not _close(ans.p_miss, s.p_miss, tol):
        out.append(f"p_miss: stated {ans.p_miss}, recomputed {s.p_miss}")
    if not _close(ans.p_late, s.p_late, tol):
        out.append(f"p_late: stated {ans.p_late}, recomputed {s.p_late}")
    share, name = _decision_input(s, verdict_rule(config))
    decision = decide(share, decision_sets(config))
    if decision != ans.decision:
        out.append(f"decision: stated {ans.decision}, recomputed {decision} from {name}")
    judged = "official" if ans.question.my_change_min is None else "own"
    if ans.judged_against != judged:
        out.append(f"judged_against: stated {ans.judged_against}, expected {judged}")
    expected = _explanations(ans.question, ans.itinerary, s, vocab, config, ans.days)
    if len(expected) != len(ans.explanations):
        out.append(
            f"explanations: {len(ans.explanations)} stated, {len(expected)} recomputed "
            f"({[e.sentence for e in expected]})"
        )
    beta = float(config["mining"]["beta"])
    for i, (got, exp) in enumerate(zip(ans.explanations, expected, strict=False)):
        if got.sentence != exp.sentence:
            out.append(f"explanation {i} sentence: {got.sentence!r} != {exp.sentence!r}")
        for field in ("quantifier", "summarizer", "restriction", "n"):
            if getattr(got, field) != getattr(exp, field):
                out.append(
                    f"explanation {i} {field}: stated {getattr(got, field)!r}, recomputed "
                    f"{getattr(exp, field)!r}"
                )
        if not _close(got.truth, exp.truth, tol):
            out.append(f"explanation {i} truth: stated {got.truth}, recomputed {exp.truth}")
        if got.quantifier != COUNT and got.truth < beta:
            out.append(f"explanation {i} truth: {got.truth} below beta {beta}")
        if (got.evidence is None) != (exp.evidence is None):
            out.append(f"explanation {i} evidence: present / absent mismatch")
        elif got.evidence is not None and exp.evidence is not None:
            g, e = got.evidence, exp.evidence
            if (g.interval, g.level, g.n_clusters, g.zero_variation) != (
                e.interval, e.level, e.n_clusters, e.zero_variation
            ):  # fmt: skip
                out.append(f"explanation {i} evidence: settings or cluster count differ")
            for k in ("lo", "hi", "v_low"):
                if not _close(getattr(g, k), getattr(e, k), tol):
                    out.append(
                        f"explanation {i} evidence {k}: stated {getattr(g, k)}, recomputed "
                        f"{getattr(e, k)}"
                    )
            if not passes_evidence(g.n_clusters, g.v_low, beta):
                out.append(f"explanation {i} evidence: does not pass the evidence check")
    return out


# ---------------------------------------------------------------------------- view model


def _signed(x: float | None) -> str | None:
    """Minutes with sign, one decimal at most: 26.0 -> '+26 min', -3.0 -> '-3 min', 0 ->
    '0 min'."""
    if x is None:
        return None
    r = round(x, 1)
    return "0 min" if r == 0 else f"{r:+g} min"


def _question_line(ans: TripAnswer) -> str:
    q = ans.question
    stops = [q.origin, *([q.change_at] if q.change_at else []), q.destination]
    change = (
        f"your change time {q.my_change_min:g} min"
        if q.my_change_min is not None
        else "official change time"
    )
    days = _DAYS[q.weekday_group]
    return f"{' → '.join(stops)} · {days} · leaving {q.depart_from}–{q.depart_to} · {change}"


def _offered_note(ans: TripAnswer) -> str | None:
    it, q = ans.itinerary, ans.question
    if it.offered or it.required_min is None:
        return None
    hub = it.change_at
    if it.required_min >= NOT_OFFERED_MIN:
        head = (
            f"The timetable does not offer this change at {hub} (no transfer between these trains)."
        )
        official = "the timetable's rule"
    else:
        head = (
            f"The timetable does not offer this change at {hub}: the official minimum transfer "
            f"time is {it.required_min:g} min, the plan leaves {it.planned_change_min:g} min."
        )
        official = f"the official {it.required_min:g} min"
    if ans.judged_against == "own" and q.my_change_min is not None:
        tail = f" The answer is judged against your own change time of {q.my_change_min:g} min."
    else:
        tail = (
            f" The answer is judged against {official}; give your own change time to judge it "
            "against yours."
        )
    return head + tail


def _plan_b_text(ans: TripAnswer) -> str | None:
    pb, legs = ans.plan_b, ans.itinerary.legs
    if pb is None or len(legs) < 2:
        return None
    return (
        f"If you miss the {legs[1].line}, the {pb.leg.line} leaves {pb.wait_min:g} min later, "
        f"arrives {pb.leg.planned_arr}, {pb.extra_min:+g} min."
    )


def _tracks_text(ans: TripAnswer) -> str | None:
    """Always 'Planned track' (HRDF): Ist-Daten has no platform ids for trains (D-035)."""
    t, pb = ans.tracks, ans.plan_b
    parts = []
    if t is not None and t.arrival_track:
        parts.append(f"arrive on {t.arrival_track}")
    if t is not None and t.departure_track:
        parts.append(f"depart from {t.departure_track}")
    varies = bool(parts) and t is not None and t.varies
    text = ", ".join(parts) + (" on most days" if varies else "")
    if pb is not None and pb.planned_track and len(ans.itinerary.legs) == 2:
        text += ("; " if text else "") + f"plan B {pb.leg.line} from {pb.planned_track}"
    if not text:
        return None
    note = (
        "planned; it varies between days, and the actual platform may differ"
        if varies
        else "planned; the actual platform may differ"
    )
    return f"Planned track: {text} ({note})."


def _skipped_note(ans: TripAnswer) -> str | None:
    """Not-counted days by status, e.g. '1 day skipped: the timetable did not run the S52 →
    IR16 that day (planned).'"""
    counts = ans.status_counts()
    skipped = [(st, counts[st]) for st in SKIPPED_STATUSES if counts.get(st)]
    if not skipped:
        return None
    trip = " → ".join(leg.line for leg in ans.itinerary.legs)
    reason = {
        "not_planned": f"the timetable did not run the {trip}",
        "timetable_changed": "the trains ran with other planned times",
        "no_data": "an actual time needed for the replay was missing",
    }
    tag = {"not_planned": "planned", "timetable_changed": "timetable change",
           "no_data": "no data"}  # fmt: skip
    total = sum(k for _, k in skipped)
    head = f"{total} {'day' if total == 1 else 'days'} skipped: "
    if len(skipped) == 1:
        st, k = skipped[0]
        when = "that day" if k == 1 else "on those days"
        return f"{head}{reason[st]} {when} ({tag[st]})."
    return head + "; ".join(f"on {k} {reason[st]} ({tag[st]})" for st, k in skipped) + "."


def _explanation_entry(e: Explanation) -> dict:
    """Same entry shape as `render.answer_view_model`, n worded in days."""
    is_count = e.quantifier == COUNT
    n_text = f"based on {e.n} {'day' if e.n == 1 else 'days'}"
    ev_text = evidence_text(e.evidence)
    return {
        "sentence": e.sentence,
        "truth": None if is_count else f"{e.truth:.2f}",
        "truth_value": None if is_count else e.truth,
        "badge": None if is_count else truth_badge(e.truth),
        "bar": None if is_count else max(0.0, min(1.0, e.truth)),
        "bar_html": None if is_count else truth_bar_html(e.truth, truth_badge(e.truth)),
        "coverage": None if e.coverage is None or is_count else f"{e.coverage:.2f}",
        "n": e.n,
        "n_text": n_text,
        "evidence_text": ev_text,
        "evidence_caption": None if e.evidence is None else f"{n_text}, {ev_text}",
    }


def trip_view_model(ans: TripAnswer) -> dict:
    """Everything the "Exact trip" view displays, derived only from the TripAnswer.

    Keys: question (one line), itinerary (one line per leg), offered_note (sentence if the
    timetable does not offer the change, else None), decision {word, label, color},
    explanations (same entry shape as `render.answer_view_model`), plan_b_text ("If you
    miss the IC1, the IR16 leaves 5 min later, arrives 08:54, +26 min." or None),
    tracks_text ("Planned track: arrive on 4, depart from 7 (planned; the actual platform
    may differ)." or None), days [{day, status, slack, delay, caught}], skipped_note
    (not-counted days by status, or None), period, footer.

    Also: evidence_note (the one-line label for "Why", as in the answer view); every day
    entry has `counted` (bool). Day: 'Mon 2026-10-05'; slack / delay: signed minutes
    ('-3 min', '+29 min') or None; caught: 'IR16 #2001' or None.
    """
    days = [
        {
            "day": d.operating_day.strftime("%a ") + d.operating_day.isoformat(),
            "status": (
                "cancelled"
                if d.cancelled and d.status == "missed_no_plan_b"
                else "train cancelled, next train"
                if d.cancelled
                else "ran"
                if d.status == "made" and len(ans.itinerary.legs) == 1
                else STATUS_LABEL[d.status]
            ),  # fmt: skip
            "counted": d.counted,
            "slack": _signed(d.slack_min),
            "delay": _signed(d.arrival_delay_min),
            "caught": None if d.caught is None else f"{d.caught.line} #{d.caught.train_no}",
        }
        for d in ans.days
    ]
    return {
        "question": _question_line(ans),
        "itinerary": [
            f"{g.line} #{g.train_no} {g.from_stop} {g.planned_dep} → {g.to_stop} {g.planned_arr}"
            for g in ans.itinerary.legs
        ],
        "offered_note": _offered_note(ans),
        "decision": {
            "word": ans.decision,
            "label": DECISION_LABEL[ans.decision],
            "color": DECISION_COLOR[ans.decision],
        },
        "explanations": [_explanation_entry(e) for e in ans.explanations],
        "evidence_note": EVIDENCE_NOTE,
        "plan_b_text": _plan_b_text(ans),
        "tracks_text": _tracks_text(ans),
        "days": days,
        "skipped_note": _skipped_note(ans),
        "period": ans.provenance.period,
        "footer": footer_text(ans),  # type: ignore[arg-type]  # reads provenance.period only
    }

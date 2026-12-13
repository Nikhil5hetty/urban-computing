"""Exact trip: fuzzy verdict, "Why" sentences and view model (UC-088, D-035). App only.

Interfaces frozen by UC-085 (tests/test_exact_trip_interfaces.py); bodies are UC-088.
Pure: works on the replayed days (`itinerary.replay`), no data access.

Engine pieces reused (docs/methods.md §5): mu_missed of `connection_slack_minutes`
(config/vocabulary.yaml) on slack_min (cancelled leg = 1), late / very_late of
`arrival_delay_minutes` on arrival_delay_min, the fuzzy proportion (fuzzy/truth.py), the
decision sets and `engine.decide`, the core quantifiers, and the H1.1 evidence check
(`fuzzy/evidence.py`, clusters = operating days).
"""

from __future__ import annotations

from urban_computing.assistant.trip_contract import (
    DayReplay,
    Itinerary,
    PlanB,
    TrackInfo,
    TripAnswer,
    TripQuestion,
)
from urban_computing.fuzzy.vocabulary import Vocabulary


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
    proportion of max(mu_late, mu_very_late)(arrival_delay_min); decision =
    decide(p_late), arrival-based (D-035 (7)); p_miss is explained, not decisive.
    Explanations: the best core-quantifier sentence on each input with its truth and n,
    kept only if it passes the evidence check (clusters = days); a count sentence
    ("missed on 1 of 5 weekdays").

    Inputs: question, itinerary, replayed days, vocabulary, study config, optional plan B
    and planned tracks. Output: TripAnswer. Raises `engine.NoDataError` if no day counts.
    """
    raise NotImplementedError("UC-088")


def verify_trip_answer(
    ans: TripAnswer, vocab: Vocabulary, config: dict, tol: float = 1e-9
) -> list[str]:
    """Recompute p_miss, p_late, the decision and every explanation truth / n from
    `ans.days` (faithfulness check, like invariant I4 for connections).

    Inputs: a TripAnswer, vocabulary, study config, absolute tolerance. Output: list of
    mismatch messages, empty if the answer is faithful.
    """
    raise NotImplementedError("UC-088")


def trip_view_model(ans: TripAnswer) -> dict:
    """Everything the "Exact trip" view displays, derived only from the TripAnswer.

    Keys: question (one line), itinerary (one line per leg), offered_note (sentence if the
    timetable does not offer the change, else None), decision {word, label, color},
    explanations (same entry shape as `render.answer_view_model`), plan_b_text ("If you
    miss the IC1, the IR16 leaves 5 min later, arrives 08:54, +26 min." or None),
    tracks_text ("Planned track: arrive on 4, depart from 7 (planned; the actual platform
    may differ)." or None), days [{day, status, slack, delay, caught}], skipped_note
    (not-counted days by status, or None), period, footer.
    """
    raise NotImplementedError("UC-088")

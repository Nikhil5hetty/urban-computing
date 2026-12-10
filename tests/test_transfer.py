"""UC-076 (D-033): required minimum per pair, offered pairs, T_cell and the official engine rule."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from tests import factories
from urban_computing.assistant.engine import (
    FALLBACK_MIN_CONNECTIONS,
    answer,
    official_segment,
    personal_slack,
    pin_preregistered,
    verify_answer,
)
from urban_computing.assistant.render import answer_view_model
from urban_computing.assistant.transfer import (
    cell_minimum,
    offered_mask,
    pin_fixed,
    required_transfer,
    usable_mask,
    with_official,
)
from urban_computing.fuzzy.truth import fuzzy_proportion
from urban_computing.fuzzy.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
# Base config on the pre-registered rules (D-034); tests set the official rule explicitly.
CONFIG = pin_preregistered(
    yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
)
VOCAB = load_vocabulary(ROOT / "config" / "vocabulary.yaml")
MISSED = VOCAB.summarizers["connection_slack_minutes"]["missed"]
DAY = factories.DEFAULT_DAY
Q = factories.sample_question  # Olten, IC1 -> IR16, morning peak, Mondays, margin 4


def _line(a1, c1, l1, a2, c2, l2, minutes):
    return {"admin1": a1, "category1": c1, "line1": l1, "direction1": "*", "admin2": a2,
            "category2": c2, "line2": l2, "direction2": "*", "minutes": minutes,
            "guaranteed": False}  # fmt: skip


def _z(trip1, trip2, minutes, days=None):
    return {"trip1": trip1, "admin1": "000011", "trip2": trip2, "admin2": "000011",
            "minutes": minutes, "guaranteed": False, "bitfield": None, "days": days}  # fmt: skip


TT = {
    "hubs": {
        "Olten": {
            "umsteigb": {"ic_ic": 5, "other": 5},
            "umsteigl": [
                _line("000011", "IC", "1", "000011", "IR", "16", 3),
                _line("000011", "S", "12", "000011", "S", "14", 10),
            ],
            "umsteigv": [{"admin1": "000011", "admin2": "000033", "minutes": 4}],
            "umsteigz": [
                _z("000100", "000200", 999),
                _z("000102", "000202", 2, days=["2026-10-06"]),  # not on DAY (5 Oct)
                _z("000103", "000203", 4, days=[DAY.isoformat()]),
            ],
        }
    }
}


def _journeys(pairs: list[tuple[int, str, str, str, str]]) -> pd.DataFrame:
    """(connection index i, arr trip, arr admin, dep trip, dep admin) -> matched journeys."""
    rows = []
    for i, at, aa, dt, da in pairs:
        for jid, trip, admin, dep in ((f"A{i}", at, aa, None), (f"B{i}", dt, da, 8 * 60)):
            rows.append({"hub": "Olten", "operating_day": DAY, "journey_id": jid,
                         "trip_no": trip, "admin": admin, "matched": True,
                         "planned_arr_min": None, "planned_dep_min": dep})  # fmt: skip
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- precedence


def test_precedence_trip_pair_line_operator_stop():
    pairs = pd.concat(
        [
            factories.connections([4.0] * 6),  # IC1 -> IR16, line rule 3
            factories.connections([4.0], arr_line="S1", dep_line="S2"),  # no rule -> stop 5
        ],
        ignore_index=True,
    )
    pairs.loc[6, ["arr_journey_id", "dep_journey_id"]] = ["A6", "B6"]
    journeys = _journeys(
        [
            (0, "000100", "000011", "000200", "000011"),  # UMSTEIGZ 999 (any day)
            (1, "000101", "000011", "000201", "000011"),  # line rule, operators checked
            (2, "000101", "000011", "000201", "000033"),  # line rule operator differs -> V 4
            (4, "000102", "000011", "000202", "000011"),  # UMSTEIGZ on another day -> line
            (5, "000103", "000011", "000203", "000011"),  # UMSTEIGZ 4 on DAY
        ]
    )
    req = required_transfer(pairs, TT, journeys)
    assert req["t_pair"].tolist() == [999.0, 3.0, 4.0, 3.0, 3.0, 4.0, 5.0]
    assert req["t_source"].tolist() == [
        "trip_pair", "line", "operator", "line", "line", "trip_pair", "stop"
    ]  # fmt: skip
    assert req.loc[3, "arr_admin"] is None  # unmatched pair: UMSTEIGL by line label only
    offered = offered_mask(pairs, req)
    assert offered.tolist() == [False, True, True, True, True, True, False]  # 999; 4 < 5


def test_without_journeys_only_line_rules_and_stop_default():
    pairs = factories.connections([4.0, 4.0])
    req = required_transfer(pairs, TT)
    assert req["t_pair"].tolist() == [3.0, 3.0] and set(req["t_source"]) == {"line"}


def test_offered_mask_gap_window():
    pairs = factories.connections([1.0] * 6)
    pairs["planned_gap_min"] = [2.0, 3.0, 4.0, 5.0, 15.0, 16.0]
    req = pd.DataFrame({"t_pair": [4.0] * 5 + [999.0]}, index=pairs.index)
    assert offered_mask(pairs, req).tolist() == [False, False, True, True, True, False]


# ---------------------------------------------------------------------------- T_cell


def _official(pairs=None, journeys=None):
    pairs = factories.connections([4.0] * 30) if pairs is None else pairs
    return with_official(pairs, CONFIG, TT, journeys)


def test_cell_minimum_shorter_line_rule_sets_margins_and_no_flag():
    pairs, config = _official()
    official = config["connections"]["official"]
    t_cell, source, label = cell_minimum(Q(), official)
    assert (t_cell, source, label) == (3.0, "line", "IC1 to IR16")
    buffers = config["connections"]["official_buffers_minutes"]
    assert [t_cell + b for b in buffers] == [3, 4, 5, 6, 8]
    ans = answer(Q(margin_min=3.0), pairs, factories.arrivals([0.0] * 20), VOCAB, config)
    assert not ans.below_official_minimum and ans.official_min_transfer_min == 3.0
    assert ans.official_note() is None


def test_cell_minimum_longer_line_rule_product_departure_and_no_trip_pair():
    _, config = _official()
    official = config["connections"]["official"]
    assert cell_minimum(Q(arr_line="S12", dep_line="S14"), official)[:2] == (10.0, "line")
    assert cell_minimum(Q(dep_line=None, dep_product="IR"), official) == (5.0, "stop", None)
    only_z = {"hubs": {"Olten": {**TT["hubs"]["Olten"], "umsteigl": [], "umsteigv": []}}}
    _, config_z = with_official(factories.connections([4.0]), CONFIG, only_z)
    assert cell_minimum(Q(), config_z["connections"]["official"]) == (5.0, "stop", None)


def test_operator_rule_sets_t_cell_when_line_operators_are_known():
    pairs = factories.connections([4.0], arr_line="S7", dep_line="S8")
    journeys = _journeys([(0, "000300", "000011", "000400", "000033")])
    _, config = with_official(pairs, CONFIG, TT, journeys)
    assert cell_minimum(Q(arr_line="S7", dep_line="S8"), config["connections"]["official"]) == (
        4.0, "operator", "S7 to S8"
    )  # fmt: skip


# ---------------------------------------------------------------------------- engine


def test_personal_slack_array_equals_scalar():
    seg = factories.connections([1.0, 4.0, None, 7.5])
    scalar = personal_slack(seg, 4.0, 2.0)
    array = personal_slack(seg, 4.0, np.full(len(seg), 2.0))
    np.testing.assert_array_equal(scalar, array)
    with pytest.raises(ValueError):
        personal_slack(seg, 4.0, np.array([2.0, 2.0]))


def test_official_main_path_uses_t_pair_per_row():
    gaps = [1.0] * 6 + [4.0] * 18  # IC1 -> IR16, T_pair 3 (line rule), planned gap 4
    pairs, config = _official(factories.connections(gaps))
    ans = answer(Q(margin_min=3.0), pairs, factories.arrivals([0.0] * 20), VOCAB, config)
    s = 3.0 + (np.array(gaps) - 4.0) - 3.0
    assert ans.p_miss == pytest.approx(fuzzy_proportion(MISSED(s)))
    assert not ans.provenance.fallback
    assert verify_answer(ans, pairs, factories.arrivals([0.0] * 20), VOCAB, config)


def test_pairs_needing_more_than_the_margin_are_excluded_and_shorter_ones_stay():
    long_rule = factories.connections(
        [12.0] * 25, planned_gap_min=12.0, arr_line="S12", dep_line="S14"
    )  # fmt: skip  (T_pair 10)
    short_rule = factories.connections([4.0] * 25)  # T_pair 3 < T_cell 5 (stop default)
    pairs, config = _official(pd.concat([long_rule, short_rule], ignore_index=True))
    q_long = Q(arr_line="S12", dep_line="S14", margin_min=8.0)
    assert len(official_segment(q_long, pairs)) == 0  # T_pair 10 > margin 8: excluded
    assert len(official_segment(q_long.model_copy(update={"margin_min": 10.0}), pairs)) == 25
    q_short = Q(dep_line=None, margin_min=5.0)  # T_cell = stop default 5
    seg = official_segment(q_short, pairs)
    assert len(seg) == 25 and (seg["t_pair"] < 5.0).all()  # T_pair < T_cell stays in
    assert usable_mask(pairs, 5.0).sum() == 25


def test_official_fallback_slack_uses_t_cell():
    pairs, config = _official(factories.connections([4.0] * 3))  # < 20 usable pairs
    delays = [0.0, 1.0, 2.0, 3.5, 6.0] * 4
    arrivals = factories.arrivals(delays)
    q = Q(dep_line=None, margin_min=7.0)  # T_cell = 5
    ans = answer(q, pairs, arrivals, VOCAB, config)
    assert ans.provenance.fallback and len(official_segment(q, pairs)) < FALLBACK_MIN_CONNECTIONS
    expected = fuzzy_proportion(MISSED((7.0 - 5.0) - np.array(delays)))
    assert ans.p_miss == pytest.approx(expected)
    assert ans.explanations[0].summarizer == "arrival_slack_minutes:missed"
    assert verify_answer(ans, pairs, arrivals, VOCAB, config)


def test_below_minimum_flag_and_sentence():
    pairs, config = _official()
    arrivals = factories.arrivals([0.0] * 20)
    ans = answer(Q(dep_line=None, margin_min=4.0), pairs, arrivals, VOCAB, config)
    assert ans.below_official_minimum and ans.official_min_transfer_min == 5.0
    note = "The timetable's minimum transfer time for this change at Olten is 5 min; " \
           "this connection is not offered."  # fmt: skip
    assert ans.official_note() == note and note in ans.to_text()
    assert answer_view_model(ans)["official_note"] == note
    long_rule = Q(arr_line="S12", dep_line="S14", margin_min=8.0)
    s12 = factories.arrivals([0.0] * 20, line="S12")
    ans = answer(long_rule, pairs, s12, VOCAB, config)
    assert "at Olten for S12 to S14 is 10 min" in ans.official_note()


def test_fixed_rule_ignores_annotations_and_official_needs_them():
    plain = factories.connections([1.0] * 6 + [4.0] * 18)
    annotated, official = _official(plain)
    arrivals = factories.arrivals([0.0] * 20)
    fixed = pin_fixed(official)
    a = answer(Q(), plain, arrivals, VOCAB, CONFIG)
    b = answer(Q(), annotated, arrivals, VOCAB, fixed)
    assert (a.p_miss, a.decision, a.explanations) == (b.p_miss, b.decision, b.explanations)
    assert not b.below_official_minimum and b.official_min_transfer_min is None
    with pytest.raises(ValueError, match="with_official"):
        answer(Q(), plain, arrivals, VOCAB, official)
    bad = {**CONFIG, "connections": {**CONFIG["connections"], "transfer_rule": "nearest"}}
    with pytest.raises(ValueError, match="transfer_rule"):
        answer(Q(), plain, arrivals, VOCAB, bad)

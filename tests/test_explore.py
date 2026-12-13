"""UC-107 (D-043): the "Your view" core (`assistant.explore`), on factory arrivals.

Two lines at Olten: the IC1 mostly on time (the network word), the R9 on time about half the
time. Each factory row is its own train run (journey J<i>), so the evidence check has as
many clusters as rows unless a test puts rows into one run.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from tests import factories as f
from urban_computing.assistant import explore as ex
from urban_computing.fuzzy.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
VOCAB = load_vocabulary(ROOT / "config" / "vocabulary.yaml")
IC1, R9 = "SBB/IC/IC1", "SBB/R/R9"


def _arrivals() -> pd.DataFrame:
    ic = f.arrivals([0.0] * 190 + [6.0] * 10)  # 95 % on time
    r9 = f.arrivals([0.0] * 50 + [6.0] * 50, product="R", line="R9", stop_name="Aarau",
                    stop_id="8502113", time_band="midday")  # fmt: skip
    r9["journey_id"] = "R" + r9["journey_id"]
    cancelled = f.arrivals([None, None])  # no measured delay: left out
    cancelled["journey_id"] = "X" + cancelled["journey_id"]
    return pd.concat([ic, r9, cancelled], ignore_index=True)


@pytest.fixture(scope="module")
def index() -> ex.Index:
    return ex.build_index(_arrivals(), CONFIG)


def test_index_keeps_measured_rows_and_uses_the_h11_line_key(index):
    assert index.n == 300
    assert index.line_keys == [IC1, R9]
    assert ex.line_label(R9) == "R9 (SBB)"
    assert ex.line_options(index) == [(IC1, 200), (R9, 100)]


def test_masks_and_stop_options_follow_the_restriction(index):
    assert index.mask(ex.Restriction()).sum() == 300
    assert index.mask(ex.Restriction(line=R9)).sum() == 100
    assert index.mask(ex.Restriction(line=R9, stop="Olten")).sum() == 0
    assert index.mask(ex.Restriction(time_band="midday")).sum() == 100
    weekday = f.DEFAULT_DAY.weekday() < 5
    assert index.mask(ex.Restriction(days="weekend")).sum() == (0 if weekday else 300)
    assert ex.stop_options(index, R9) == [("Aarau", 100)]  # only the line's stations
    assert [s for s, _ in ex.stop_options(index, None)] == ["Aarau", "Olten"]
    with pytest.raises(ValueError):
        ex.Restriction(days="sunday")


def test_levels_build_the_trail_in_order():
    r = ex.Restriction(line=R9, stop="Aarau", time_band="midday", days="weekday")
    steps = [s for s, _ in ex.levels(r)]
    assert steps == ["network", "line", "stop", "time_band", "days"]
    assert ex.levels(r)[-1][1] == r
    assert [s for s, _ in ex.levels(ex.Restriction(line=R9, days="friday"))] == [
        "network", "line", "days"]  # fmt: skip
    assert ex.step_text("stop", r) == "+ at Aarau"
    assert ex.step_text("time_band", r) == "+ at midday"


def test_crisp_share_is_the_share_under_the_threshold():
    d = np.array([0.0, 2.9, 3.0, 10.0, np.nan])
    assert ex.crisp_share(d, 3.0) == pytest.approx(0.5)
    assert np.isnan(ex.crisp_share(np.array([np.nan]), 3.0))


def test_word_summary_uses_the_mean_membership_and_best_quantifier(index):
    r = ex.Restriction(line=R9)
    m = index.mask(r)
    w = ex.word_summary(index.delay[m], index.cluster[m], "on_time", r, VOCAB, CONFIG)
    mu = VOCAB.summarizers["arrival_delay_minutes"]["on_time"](index.delay[m])
    assert w["p_hat"] == pytest.approx(float(np.mean(mu)))
    assert w["quantifier"] == "about_half" and w["valid"] and w["holds"]
    assert w["sentence"] == "About half of the SBB R9 arrivals are on time."
    assert w["n_runs"] == 100


def test_invalid_word_gives_no_sentence():
    delays = np.array([0.0] * 3 + [5.0] * 7)  # on-time share 0.3: no core word reaches β
    w = ex.word_summary(delays, np.arange(10), "on_time", ex.Restriction(), VOCAB, CONFIG)
    assert not w["valid"] and not w["holds"] and w["sentence"] is None
    assert np.isnan(w["v_low"])  # no evidence computed for an invalid sentence


def test_one_train_run_fails_the_evidence_check():
    delays = np.zeros(40)
    w = ex.word_summary(delays, np.zeros(40, dtype=int), "on_time", ex.Restriction(), VOCAB,
                        CONFIG)  # fmt: skip
    assert w["valid"] and not w["holds"] and w["sentence"] is None  # G = 1 < 2


def test_evidence_uses_the_config_settings(monkeypatch):
    seen = {}

    def spy(mu, clusters, q, level, method):
        seen.update(level=level, method=method)
        return {"lo": 0.9, "hi": 1.0, "v_low": 1.0, "n_clusters": 10, "n": len(mu)}

    monkeypatch.setattr(ex, "evidence_interval", spy)
    ex.word_summary(np.zeros(10), np.arange(10), "on_time", ex.Restriction(), VOCAB, CONFIG)
    assert seen == {"level": CONFIG["mining"]["evidence_ci_level"],
                    "method": CONFIG["mining"]["evidence_interval"]}  # fmt: skip


def test_view_model_flags_where_the_network_sentence_hides_the_line(index):
    vm = ex.view_model(index, ex.Restriction(line=R9, time_band="midday"), VOCAB, CONFIG)
    trail = vm["trail"]
    assert [row["step"] for row in trail] == ["network", "line", "time_band"]
    assert trail[0]["headline"]["quantifier"] == "most"
    assert trail[1]["headline"]["quantifier"] == "about_half"
    assert [row["hides"] for row in trail] == [False, True, True] and vm["hidden"]
    assert trail[1]["crisp_punctual"] == pytest.approx(0.5)
    assert [w["word"] for w in vm["detail"]["words"]] == list(
        VOCAB.summarizers["arrival_delay_minutes"]
    )
    same = ex.view_model(index, ex.Restriction(line=IC1), VOCAB, CONFIG)
    assert not same["hidden"]


def test_small_samples_are_flagged_not_hidden():
    a = f.arrivals([0.0] * 5, operating_day=date(2026, 10, 5))
    ix = ex.build_index(a, CONFIG)
    vm = ex.view_model(ix, ex.Restriction(line=IC1), VOCAB, CONFIG)
    assert vm["trail"][1]["small"] and vm["trail"][1]["n"] == 5


def test_trail_html_marks_the_hiding_row(index):
    pytest.importorskip("streamlit")
    from app import explore_view as xv

    vm = ex.view_model(index, ex.Restriction(line=R9), VOCAB, CONFIG)
    page = xv.trail_html(vm)
    assert page.count('class="xp-row') == 2 and 'class="xp-row hides"' in page
    assert "About half of the SBB R9 arrivals are on time." in page
    assert "50 % under 3 min late" in page
    none = ex.word_summary(np.array([0.0] * 3 + [5.0] * 7), np.arange(10), "on_time",
                           ex.Restriction(), VOCAB, CONFIG)  # fmt: skip
    assert "no word fits this share" in xv.sentence_html(none)
    assert xv.pct(0.696) == "70 %" and xv.pct(float("nan")) == "–"


def test_detail_rows_and_legend_come_from_the_view_model_and_vocabulary(index):
    pytest.importorskip("streamlit")
    from app import explore_view as xv

    vm = ex.view_model(index, ex.Restriction(line=R9), VOCAB, CONFIG)
    page = xv.detail_html(vm)
    assert page.count('class="xp-row xp-two"') == len(VOCAB.summarizers["arrival_delay_minutes"])
    on_time = VOCAB.summarizers["arrival_delay_minutes"]["on_time"]
    text = xv.legend(VOCAB)
    assert (
        f"under {on_time.d:g} min late" in text and f"from {on_time.c:g} to {on_time.d:g}" in text
    )


def test_line_and_station_lists_narrow_each_other(index):
    assert ex.line_options(index, "Aarau") == [(R9, 100)]
    assert [k for k, _ in ex.line_options(index, None)] == [IC1, R9]
    assert ex.stop_options(index, IC1) == [("Olten", 200)]


def test_any_part_alone_or_combined_builds_a_trail(index):
    for r, steps in [
        (ex.Restriction(stop="Olten"), ["network", "stop"]),
        (ex.Restriction(time_band="midday"), ["network", "time_band"]),
        (ex.Restriction(days="weekday"), ["network", "days"]),
        (ex.Restriction(stop="Aarau", days="weekday"), ["network", "stop", "days"]),
    ]:
        vm = ex.view_model(index, r, VOCAB, CONFIG)
        assert [row["step"] for row in vm["trail"]] == steps


def test_station_summaries_equal_word_summary_per_station(index):
    for r in (ex.Restriction(), ex.Restriction(time_band="midday"), ex.Restriction(line=IC1)):
        table = ex.station_summaries(index, r, VOCAB, CONFIG)
        for row in table.itertuples():
            rr = ex.Restriction(line=r.line, stop=row.stop, time_band=r.time_band, days=r.days)
            m = index.mask(rr)
            w = ex.word_summary(index.delay[m], index.cluster[m], "on_time", rr, VOCAB, CONFIG)
            assert (row.quantifier, row.holds, row.n) == (w["quantifier"], w["holds"], w["n"])
            assert row.truth == pytest.approx(w["truth"])
    table = ex.station_summaries(index, ex.Restriction(stop="Olten"), VOCAB, CONFIG)
    assert set(table["stop"]) == {"Aarau", "Olten"}  # the station itself is not a filter here


def test_map_helpers(index, tmp_path):
    pytest.importorskip("streamlit")
    from app import explore_view as xv

    csv = tmp_path / "actual-date-swiss-service-point.csv"
    csv.write_text("number;designationOfficial;wgs84East;wgs84North\n8500218;Olten;7.9077;"
                   "47.3519\n9999999;Nowhere;;\n", encoding="utf-8")  # fmt: skip
    coords = xv.load_coords(tmp_path)
    assert list(coords["stop_id"]) == ["8500218"]
    assert xv.load_coords(tmp_path / "none").empty
    table = ex.station_summaries(index, ex.Restriction(), VOCAB, CONFIG)
    pts = xv.map_points(table, coords)  # only Olten has coordinates
    assert list(pts["stop"]) == ["Olten"]
    assert pts["color"].iloc[0][:3] == list(xv.WORD_RGB["most"])
    assert "Olten: most on time" in pts["tip"].iloc[0]
    assert xv.view_state(pts, whole=True) == xv.SWISS_VIEW
    assert xv.view_state(pts, whole=False)["latitude"] == pytest.approx(47.3519)
    assert "no word passes the evidence check" in xv.map_legend()
    assert "dark ring: the three hubs" in xv.map_legend()


def test_shares_are_two_wholes(index):
    vm = ex.view_model(index, ex.Restriction(line=R9), VOCAB, CONFIG)
    sh = ex.shares(vm)
    assert sh["crisp"]["punctual"] == pytest.approx(0.5)
    assert sum(sh["crisp"].values()) == pytest.approx(1.0)
    assert sum(sh["fuzzy"].values()) == pytest.approx(1.0)  # Ruspini partition
    assert sh["fuzzy"]["on_time"] == pytest.approx(0.5) and sh["n"] == 100


def test_delay_histogram_counts_every_arrival(index):
    h = ex.delay_histogram(index, ex.Restriction(), VOCAB)
    assert h["counts"].sum() == h["n"] == 300
    i0 = int(np.searchsorted(h["edges"], 0.0, side="right") - 1)
    assert h["counts"][i0] == 240 and h["words"][i0] == "on_time"
    i6 = int(np.searchsorted(h["edges"], 6.0, side="right") - 1)
    assert h["counts"][i6] == 60 and h["words"][i6] == "late"


def test_fold_removes_accents_for_the_dropdown_search():
    pytest.importorskip("streamlit")
    from app import explore_view as xv

    assert xv.fold("Zürich HB") == "zurich hb" and xv.fold("Bümpliz") == "bumpliz"
    assert xv.station_label("Zürich HB", 1).endswith(" · zurich hb")


def test_charts_and_caption(index):
    pytest.importorskip("matplotlib")
    from app import explore_view as xv

    vm = ex.view_model(index, ex.Restriction(line=R9), VOCAB, CONFIG)
    sh = ex.shares(vm)
    fig = xv.pie_figure(sh)
    assert len(fig.axes) == 2 and [a.get_title() for a in fig.axes] == [
        "Strict: official 3-min rule", "Fuzzy: our four words"]  # fmt: skip
    hist = ex.delay_histogram(index, ex.Restriction(line=R9), VOCAB)
    fig2 = xv.cluster_figure(hist, VOCAB, sh["threshold"])
    assert len(fig2.axes) == 2
    text = xv.chart_caption(sh)
    assert "counts 50 % as punctual" in text and "100 arrivals" in text


def _od_arrivals() -> pd.DataFrame:
    """60 runs Aarau → Olten (same journey ids, Olten 20 min later): 40 of the R9 that keep
    their delay or lose 4 min, 20 of the IC1 (operator BLS) that gain a minute."""
    r9_a = f.arrivals([1.0] * 40, product="R", line="R9", stop_name="Aarau", stop_id="8502113")
    r9_b = f.arrivals([1.0] * 30 + [5.0] * 10, start="07:20", product="R", line="R9")
    ic_a = f.arrivals([2.0] * 20, stop_name="Aarau", stop_id="8502113", operator_abbr="BLS")
    ic_b = f.arrivals([1.0] * 20, start="07:20", operator_abbr="BLS")
    for frame in (ic_a, ic_b):
        frame["journey_id"] = "I" + frame["journey_id"]
    return pd.concat([r9_a, r9_b, ic_a, ic_b], ignore_index=True)


@pytest.fixture(scope="module")
def od_index() -> ex.Index:
    return ex.build_index(_od_arrivals(), CONFIG)


def test_destinations_follow_the_runs(od_index):
    assert ex.destinations(od_index, "Aarau") == [("Olten", 60)]
    assert ex.destinations(od_index, "Olten") == []  # no run goes on after Olten
    assert ex.destinations(od_index, "Nowhere") == []


def test_od_pairs_filter_and_delay_change(od_index):
    p = ex.od_pairs(od_index, ex.Between("Aarau", "Olten"))
    assert len(p) == 60
    assert sorted(p["operator"].unique()) == ["BLS", "SBB"]
    r9 = p[p["line"] == "SBB/R/R9"]
    assert (r9["change"] == r9["d_b"] - r9["d_a"]).all() and r9["change"].max() == 4.0
    assert len(ex.od_pairs(od_index, ex.Between("Aarau", "Olten", operator="BLS"))) == 20
    assert ex.od_pairs(od_index, ex.Between("Olten", "Aarau")).empty  # wrong direction
    assert ex.od_pairs(od_index, ex.Between("Aarau", "Olten", time_band="evening")).empty


def test_od_view_model_lines_and_sentences(od_index):
    vm = ex.od_view_model(od_index, ex.Between("Aarau", "Olten"), VOCAB, CONFIG)
    o = vm["overall"]
    assert o["n"] == 60 and o["crisp_punctual"] == pytest.approx(50 / 60)
    assert [row["line"] for row in vm["lines"]] == ["SBB/R/R9", "BLS/IC/IC1"]
    ic = vm["lines"][1]
    assert ic["median_change"] == pytest.approx(-1.0) and ic["crisp_punctual"] == 1.0
    assert ic["headline"]["sentence"] == "Most of the trains from Aarau arrive at Olten on time."
    assert sum(ex.shares(vm)["fuzzy"].values()) == pytest.approx(1.0)
    assert ex.od_histogram(vm["pairs"], VOCAB)["n"] == 60
    route = dict(ex.od_route(od_index, vm["pairs"]))
    assert route == {"Aarau": 60, "Olten": 60}


def test_labels_for_search_and_change():
    pytest.importorskip("streamlit")
    from app import explore_view as xv

    assert xv.station_label("Bern Bümpliz Nord", 7146) == (
        "Bern Bümpliz Nord · 7,146 arrivals · bern bumpliz nord"
    )
    assert xv.station_label("Bolligen", 14811) == "Bolligen · 14,811 arrivals"
    assert xv.change_text(0.63) == "loses 0.6 min" and xv.change_text(-0.83) == "gains 0.8 min"
    assert xv.change_text(0.0) == "keeps its delay" and xv.change_text(float("nan")) == "–"


def _via_arrivals() -> pd.DataFrame:
    """The A → B runs plus a stop on the way for the first five R9 runs (Däniken, 10 min
    after Aarau), so one R9 run calls at three stations."""
    via = f.arrivals([1.0] * 5, start="07:10", product="R", line="R9", stop_name="Däniken",
                     stop_id="8500105")  # fmt: skip
    return pd.concat([_od_arrivals(), via], ignore_index=True)


def test_od_paths_one_route_per_line_in_time_order():
    """UC-107: per line the run with the most stops between A and B gives the route."""
    idx = ex.build_index(_via_arrivals(), CONFIG)
    p = ex.od_pairs(idx, ex.Between("Aarau", "Olten"))
    paths = ex.od_paths(idx, p)
    assert [(x["line"], x["stops"], x["runs"]) for x in paths] == [
        ("SBB/R/R9", ["Aarau", "Däniken", "Olten"], 40),
        ("BLS/IC/IC1", ["Aarau", "Olten"], 20),
    ]
    assert ex.od_paths(idx, p.iloc[0:0]) == []


def test_line_path_takes_the_longest_run():
    idx = ex.build_index(_via_arrivals(), CONFIG)
    assert ex.line_path(idx, "SBB/R/R9") == ["Aarau", "Däniken", "Olten"]
    assert ex.line_path(idx, "BLS/IC/IC1") == ["Aarau", "Olten"]
    assert ex.line_path(idx, "NOPE/X/Y") == []


def test_path_rows_place_the_stops_and_drop_unplaced_routes():
    pytest.importorskip("streamlit")
    from app import explore_view as xv

    idx = ex.build_index(_via_arrivals(), CONFIG)
    coords = pd.DataFrame({"stop_id": ["8502113", "8500105", "8500218"],
                           "lon": [8.05, 7.95, 7.90], "lat": [47.39, 47.36, 47.35]})  # fmt: skip
    paths = [{"line": "SBB/R/R9", "stops": ["Aarau", "Däniken", "Olten"], "runs": 40},
             {"line": "BLS/IC/IC1", "stops": ["Aarau", "Nowhere"], "runs": 20}]  # fmt: skip
    rows = xv.path_rows(paths, idx, coords)
    assert len(rows) == 1 and rows.iloc[0]["path"] == [[8.05, 47.39], [7.95, 47.36], [7.9, 47.35]]
    assert rows.iloc[0]["tip"] == "R9 (SBB) · 40 runs · Aarau → Olten, 3 stops"
    assert xv.path_rows([], idx, coords).empty

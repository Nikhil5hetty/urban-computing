"""UC-076 (D-033): post-hoc H21 / H22 on the official transfer rule (fixture only)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from tests import factories
from urban_computing.evaluation import srq2_official
from urban_computing.evaluation.registry import Context, Result
from urban_computing.evaluation.run import verdict

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
SPECS = {
    h["id"]: h
    for h in yaml.safe_load((ROOT / "eval" / "hypotheses.yaml").read_text())["hypotheses"]
}


def _ctx(tmp_path: Path, config: dict = CONFIG, sample: bool = True) -> Context:
    (tmp_path / "interim").mkdir(parents=True, exist_ok=True)
    (tmp_path / "processed").mkdir(exist_ok=True)
    fixtures = ROOT / "tests" / "fixtures" / "ist_sample"
    return Context(
        config=config,
        sample=sample,
        paths={"raw_dir": str(fixtures), "service_points_dir": str(fixtures),
               "interim_dir": str(tmp_path / "interim"),
               "processed_dir": str(tmp_path / "processed"),
               "arrivals": str(tmp_path / "processed" / "arrivals.parquet"),
               "connections": str(tmp_path / "processed" / "connections.parquet"),
               "vocabulary": str(ROOT / "config" / "vocabulary.yaml")},
        seed=config["study"]["seed"],
    )  # fmt: skip


# ---------------------------------------------------------------------------- verdict rules


@pytest.mark.parametrize(
    "result,expected",
    [
        (Result(point=0.15, ci_low=0.05), "supported"),
        (Result(point=0.10, ci_low=0.03), "supported"),
        (Result(point=0.12, ci_low=0.02), "inconclusive"),  # ci_low must exceed 0.02
        (Result(point=0.05, ci_low=0.01), "inconclusive"),
        (Result(point=0.01, ci_low=0.0), "not_supported"),
    ],
)
def test_h21_rules_as_h2a(result, expected):
    assert SPECS["H21"]["supported_if"] == SPECS["H2a"]["supported_if"]
    assert SPECS["H21"]["not_supported_if"] == SPECS["H2a"]["not_supported_if"]
    assert verdict(SPECS["H21"], result) == expected


@pytest.mark.parametrize(
    "result,expected",
    [
        (Result(point=0.2, p=0.01), "supported"),
        (Result(point=0.2, p=0.2), "not_supported"),
        (Result(point=-0.1, p=0.01), "not_supported"),
        (Result(point=0.0, p=0.01), "not_supported"),
    ],
)
def test_h22_rules_as_h2b(result, expected):
    assert SPECS["H22"]["supported_if"] == SPECS["H2b"]["supported_if"]
    assert verdict(SPECS["H22"], result) == expected


def test_post_hoc_metadata():
    for key in ("H21", "H22"):
        spec = SPECS[key]
        assert spec["post_hoc"] is True and spec["decision"] == "D-033"
        assert str(spec["added"]) == "2026-12-09" and spec["rq"] == "SRQ2"


# ---------------------------------------------------------------------------- H22 groups


def _cell(buffer: float, flipped: bool) -> srq2_official._Cell:
    ans = factories.sample_answer(
        decision="risky" if flipped else "safe",
        crisp_decision="safe",
        question=factories.sample_question(margin_min=5.0 + buffer),
    )
    return srq2_official._Cell(
        question=ans.question, buffer=buffer, t_cell=5.0, t_source="stop", n_pairs=20,
        n_offered=20, n_usable=20, n_excluded_t_pair=0, official=ans,
    )  # fmt: skip


def test_h22_compares_small_and_large_buffers(monkeypatch):
    cells = [_cell(b, f) for b, f in [(0, True), (1, True), (0, True), (1, False), (2, True),
                                      (3, False), (5, False), (3, False), (5, True)]]  # fmt: skip
    monkeypatch.setattr(srq2_official, "_study", lambda ctx: srq2_official._Study(cells=cells))
    result = srq2_official.h22(None)
    assert result.details["small"] == {"n": 4, "n_flips": 3, "flip_rate": 0.75}
    assert result.details["large"] == {"n": 4, "n_flips": 1, "flip_rate": 0.25}
    assert result.details["n_between"] == 1  # b = 2 is in neither group
    assert result.point == pytest.approx(0.5) and 0 < result.p <= 1
    assert result.details["n_small"] == 4 and result.details["flip_rate_large"] == 0.25


# ---------------------------------------------------------------------------- fixture run


def test_h21_h22_and_tables_on_the_fixture(tmp_path):
    ctx = _ctx(tmp_path)
    h21 = srq2_official.h21(ctx)
    d = h21.details
    assert d["n_cells"] == 10 and d["n_compared"] == 10  # 2 fixture cells x 5 buffers
    assert 0 <= h21.point <= 1 and h21.ci_low <= h21.point <= h21.ci_high
    assert d["cells_by_t_cell_source"] == {"stop": 10}
    assert set(d["flip_rate_by_hub_buffer"]) == {"Olten", "Zürich HB"}
    assert d["n_fallback"] == d["n_cells_lt20_usable"] == 5  # Olten: 1 offered pair
    assert d["umsteigz_status"] == "partly applied" and 0 < d["arrival_match_rate"] < 1
    assert "h2a_point" in d and "flip_rate_fixed_2min" in d
    assert srq2_official.h22(ctx).details["n_between"] == 2

    cells = srq2_official.cells_table(ctx).rows
    assert len(cells) == 10
    assert {(c["hub"], c["t_cell_min"]) for c in cells} == {("Olten", 5.0), ("Zürich HB", 7.0)}
    assert all(c["margin_min"] == c["t_cell_min"] + c["buffer_min"] for c in cells)
    sens = srq2_official.sensitivity_table(ctx).rows
    assert [r["transfer_rule"] for r in sens] == ["official", "fixed_2min"]
    rows = srq2_official.pairs_table(ctx).rows
    pairs = {r["hub"]: r for r in rows if r["measure"] == "hub_summary"}
    zurich = pairs["Zürich HB"]
    # UC-078: SJYID match per hub x operator x side (fixture operator "TEST").
    match = {(r["hub"], r["side"]): r for r in rows if r["measure"] == "match_rate"}
    assert match["Zürich HB", "arrival"]["n"] == 25
    assert match["Zürich HB", "arrival"]["n_matched"] == 24  # one trip left out on purpose
    assert match["Zürich HB", "departure"]["match_rate"] == 1.0
    assert {r["operator"] for r in rows if r["measure"] == "match_rate"} == {"TEST"}
    assert zurich["n_blocked_999"] == 1 and zurich["n_trip_pair_applied"] == 2
    assert zurich["n_offered_line_rule"] == 23 and zurich["share_offered_line_or_operator"] > 0.9
    assert (
        zurich["n_line_operator_checked"] + zurich["n_line_label_only"] == zurich["n_line_applied"]
    )


def _write_questions(path: Path, margins) -> list:
    q = factories.sample_question(hub="Zürich HB", arr_line="IC1", dep_line=None,
                                  time_band="morning_peak", weekday_group="all")  # fmt: skip
    qs = [q.model_copy(update={"margin_min": m}) for m in margins]
    path.write_text("\n".join(x.model_dump_json() for x in qs) + "\n", encoding="utf-8")
    return qs


def test_sample_mode_never_reads_the_real_question_file(tmp_path):
    # The committed eval/questions_official.jsonl (batch F, real cells) and any explicitly set
    # questions_official_file are ignored in sample mode: the cells are derived from the fixture.
    assert (ROOT / srq2_official.QUESTIONS_FILE).exists()
    config = copy.deepcopy(CONFIG)
    config["evaluation"]["questions_official_file"] = str(tmp_path / "real.jsonl")
    _write_questions(tmp_path / "real.jsonl", (7.0, 8.0))
    for cfg in (CONFIG, config):
        d = srq2_official.h21(_ctx(tmp_path / "run", cfg)).details
        assert d["n_cells"] == 10 and d["n_compared"] == 10  # derived: 2 fixture cells x 5


def test_real_mode_reads_the_question_file(tmp_path):
    config = copy.deepcopy(CONFIG)
    config["evaluation"]["questions_official_file"] = str(tmp_path / "real.jsonl")
    qs = _write_questions(tmp_path / "real.jsonl", (7.0, 8.0))
    ctx = _ctx(tmp_path / "run", config, sample=False)
    assert srq2_official._read_questions(ctx, None, config) == qs
    config["evaluation"]["questions_official_file"] = str(tmp_path / "missing.jsonl")
    with pytest.raises(FileNotFoundError, match="make questions-official"):
        srq2_official._read_questions(_ctx(tmp_path / "run", config, sample=False), None, config)


def test_sample_specific_question_file_is_used_when_set(tmp_path):
    config = copy.deepcopy(CONFIG)
    path = tmp_path / "official.jsonl"
    config["evaluation"]["questions_official_sample_file"] = str(path)
    _write_questions(path, (7.0, 8.0))
    result = srq2_official.h21(_ctx(tmp_path / "run", config))
    assert result.details["n_questions"] == 2 and result.details["n_cells"] == 2


def test_real_mode_requires_transfer_time_files(tmp_path):
    ctx = _ctx(tmp_path, sample=False)
    ctx.cache["i4_tables"] = (factories.arrivals([0.0]), factories.connections([4.0]), None)
    with pytest.raises(FileNotFoundError, match="make data-transfer-times"):
        srq2_official.h21(ctx)


# ---------------------------------------------------------------------------- UC-078 rows


def test_match_rate_rows_per_operator_and_side_in_long_format():
    import pandas as pd

    def ev(op, matched, arr=600.0, dep=None):
        return {"hub": "Bern", "operator_abbr": op, "matched": matched,
                "planned_arr_min": arr, "planned_dep_min": dep}  # fmt: skip

    journeys = pd.DataFrame(
        [
            ev("RBS", True),
            ev("RBS", True),
            ev("RBS", False),
            ev("BLS", True, dep=605.0),
            ev("SBB", False, arr=None, dep=610.0),
        ]  # fmt: skip
    )
    rows = srq2_official._match_rows(journeys)
    got = {(r["operator"], r["side"]): (r["n"], r["n_matched"], r["match_rate"]) for r in rows}
    assert got == {
        ("BLS", "arrival"): (1, 1, 1.0),
        ("BLS", "departure"): (1, 1, 1.0),
        ("RBS", "arrival"): (3, 2, 2 / 3),
        ("SBB", "departure"): (1, 0, 0.0),
    }
    assert {r["measure"] for r in rows} == {"match_rate"} and {r["hub"] for r in rows} == {"Bern"}


def test_operator_rule_share_rows():
    import pandas as pd

    annotated = pd.DataFrame(
        {
            "hub": ["Bern"] * 4,
            "t_source": ["operator", "operator", "stop", "line"],
            "arr_admin": ["000088", "000088", "000088", None],
            "dep_admin": ["000088", "000033", "000088", None],
        }
    )
    tt = {"hubs": {"Bern": {"umsteigv": [{"admin1": "000088", "admin2": "000088", "minutes": 3},
                                         {"admin1": "000088", "admin2": "000033", "minutes": 4}],
                            "operators": {"000088": "RBS", "000033": "BLS"}}}}  # fmt: skip
    rows = srq2_official._operator_rule_rows(annotated, tt)
    assert [(r["operator"], r["n_pairs"], r["n_rule"], r["share"]) for r in rows] == [
        ("RBS->RBS", 4, 1, 0.25),
        ("RBS->BLS", 4, 1, 0.25),
    ]
    assert {r["measure"] for r in rows} == {"operator_rule_share"}

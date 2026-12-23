"""SRQ1, H1.1: network-wide sentences that mask a local line, operator or canton."""

from datetime import date
from pathlib import Path

import pandas as pd
import pytest
import yaml

from tests import factories
from urban_computing.evaluation import srq1
from urban_computing.evaluation.registry import Context
from urban_computing.evaluation.run import verdict

ROOT = Path(__file__).resolve().parents[1]
SPECS = {
    h["id"]: h for h in yaml.safe_load((ROOT / "eval/hypotheses.yaml").read_text())["hypotheses"]
}


def _config():
    return yaml.safe_load((ROOT / "config/study.yaml").read_text(encoding="utf-8"))


def _ctx() -> Context:
    return Context(_config(), False, {"vocabulary": str(ROOT / "config/vocabulary.yaml")}, 1)


# ------------------------------------------------------------------------------- H11


def _arrivals(day, *, local_on_time=20, local_late=20, network=100):
    return pd.concat(
        [
            factories.arrivals([0.0] * network, operating_day=day, every_min=1),
            factories.arrivals(
                [0.0] * local_on_time + [12.0] * local_late,
                operating_day=day,
                every_min=1,
                operator_abbr="BLS",
                product="S",
                line="S23",
                canton="BE",
                journey_id="L",
            ),
        ],
        ignore_index=True,
    )


@pytest.fixture
def masking_ctx(monkeypatch):
    arrivals = pd.concat(
        [_arrivals(date(2026, 10, 5)), _arrivals(date(2026, 11, 20))], ignore_index=True
    )
    assert set(arrivals["half"]) == {"first", "second"}
    monkeypatch.setattr(srq1, "study_tables", lambda ctx: (arrivals, None, None))
    return _ctx()


def test_h11_counts_cases_stable_in_both_halves_with_sentence_pairs(masking_ctx):
    # Network: 120 of 140 on time (most), 20 of 140 very late (few). The BLS line S23 in
    # canton BE (40 rows) is half on time, half very late: "about half" for both words. The
    # same rows form operator=BLS, line=S23 and canton=BE: 3 restrictions x 2 summarizers.
    result = srq1.h11(masking_ctx)
    assert result.value == 6
    assert verdict(SPECS["H11"], result) == "supported"
    assert result.details["n_compared"] >= result.value  # denominator: all compared pairs
    assert result.details["by_family"] == {"operator": 2, "line": 2, "canton": 2}
    cases = {(c["restriction"], c["summarizer"]): c for c in result.details["examples"]}
    on_time = cases[("line=S23", "arrival_delay_minutes:on_time")]
    assert on_time["network_quantifier_first"] == on_time["network_quantifier_second"] == "most"
    assert on_time["local_quantifier_first"] == on_time["local_quantifier_second"] == "about_half"
    assert on_time["network_sentence"].startswith("Most of the arrivals")
    assert on_time["local_sentence"].startswith("About half of the S23 arrivals")
    very_late = cases[("canton=BE", "arrival_delay_minutes:very_late")]
    assert (very_late["network_quantifier_first"], very_late["local_quantifier_first"]) == (
        "few",
        "about_half",
    )


def test_h11_needs_the_case_in_both_halves(monkeypatch):
    # Second half: S23 behaves like the network (all on time), so no case is stable.
    arrivals = pd.concat(
        [
            _arrivals(date(2026, 10, 5)),
            _arrivals(date(2026, 11, 20), local_on_time=40, local_late=0),
        ],
        ignore_index=True,
    )
    monkeypatch.setattr(srq1, "study_tables", lambda ctx: (arrivals, None, None))
    result = srq1.h11(_ctx())
    assert result.value == 0
    assert verdict(SPECS["H11"], result) == "not_supported"


def test_masking_table_lists_every_case(masking_ctx):
    table = srq1.masking_table(masking_ctx)
    assert table.name == "srq1_masking_cases"
    assert len(table.rows) == 6
    assert {row["family"] for row in table.rows} == {"operator", "line", "canton"}
    assert all(not row["local_small_n"] for row in table.rows)


def test_h11_flags_small_samples_in_either_half_and_prefers_larger_examples(monkeypatch):
    frames = []
    for day, small_n in ((date(2026, 10, 5), 30), (date(2026, 11, 20), 5)):
        frames.extend([
            _arrivals(day, network=300),
            factories.arrivals(
                [12.0] * small_n, operating_day=day, line="A1", canton="SO",
            ),
        ])  # fmt: skip
    arrivals = pd.concat(frames, ignore_index=True)
    monkeypatch.setattr(srq1, "study_tables", lambda ctx: (arrivals, None, None))
    ctx = _ctx()
    result = srq1.h11(ctx)
    rows = srq1.masking_table(ctx).rows
    small = [row for row in rows if row["restriction"] == "line=A1"]
    assert small and all(row["local_small_n"] and row["local_n"] == 30 for row in small)
    assert result.value == len(rows)
    assert result.details["n_cases_not_small_n"] == sum(not row["local_small_n"] for row in rows)
    examples = result.details["examples"]
    assert (
        examples[: len(rows) - len(small)]
        == sorted(
            (row for row in rows if not row["local_small_n"]),
            key=lambda row: (-row["local_n"], row["restriction"], row["summarizer"]),
        )[:10]
    )
    assert any(row["local_small_n"] for row in examples)

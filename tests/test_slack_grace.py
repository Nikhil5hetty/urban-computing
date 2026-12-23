"""UC-095 (D-038, post hoc): "missed" with 1 min grace, its tables, figure and paper macros.

Hand-made change days whose verdicts can be worked out on paper (decision sets: safe up
to 0.05 / 0.10, at risk 0.10-0.20, risky from 0.30; crossovers 0.075 and 0.25):

- A, Bern, 10 weekdays: 4 days 0.6 min short, 6 days +0.5 -> official p = 0.4 risky;
  grace p = 0 safe (a flip risky -> safe).
- B, Zürich HB, 10 weekdays: 3 days 3.5 min short, 7 days +2 -> p = 0.3 risky under both.
- C, Bern, 10 weekend days: 2 days 2 min short, 8 days +1 -> official p = 0.2 at risk;
  grace mu(-2) = 0.5, p = 0.1 at risk.
- E, Olten, 12 weekdays: 2 days with the departing train cancelled, 10 days +3 -> p = 1/6
  at risk under both; with cancelled days left out (10 days) p = 0, safe.
- D, Bern, 5 weekdays (below min_days 10): counted in the day tables, no pattern.
- a not-offered row and a row without a gap: dropped.
"""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from tests import factories as f
from urban_computing.evaluation import registry
from urban_computing.evaluation import slack_grace as sg
from urban_computing.evaluation.registry import Context
from urban_computing.fuzzy.vocabulary import Trapezoid, load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config" / "study.yaml").read_text(encoding="utf-8"))
VOCAB = load_vocabulary(ROOT / "config" / "vocabulary.yaml")
RAW = yaml.safe_load((ROOT / "config" / "vocabulary.yaml").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def days() -> pd.DataFrame:
    return sg.change_days(f.slack_grace_connections())


# ---------------------------------------------------------------------------- the word


def test_grace_word_is_rule_b_and_the_registered_word_is_unchanged():
    assert RAW["summarizers"]["connection_slack_grace_minutes"] == {
        "missed": [None, None, -3, -1], "tight": [-3, -1, 1, 2], "comfortable": [1, 2, None, None]
    }  # fmt: skip
    assert RAW["summarizers"]["connection_slack_minutes"] == {  # pre-registered (methods §1)
        "missed": [None, None, -0.5, 0], "tight": [-0.5, 0, 1, 2],
        "comfortable": [1, 2, None, None],
    }  # fmt: skip
    missed = VOCAB.summarizers[sg.GRACE]["missed"]
    x = np.array([-np.inf, -3.0, -2.0, -1.0, -0.6, 0.0])
    assert list(missed(x)) == [1.0, 1.0, 0.5, 0.0, 0.0, 0.0]
    assert VOCAB.summarizers[sg.OFFICIAL]["missed"](np.array(-0.6)) == 1.0
    total = sum(fn(np.linspace(-6, 6, 241)) for fn in VOCAB.summarizers[sg.GRACE].values())
    assert np.allclose(total, 1.0)  # Ruspini partition, like the registered words


def test_lexicon_keeps_missed_on_the_registered_word():
    """LLM claims (SRQ3) still map "missed" to the pre-registered word only."""
    lexicon = (ROOT / "config" / "lexicon.yaml").read_text(encoding="utf-8")
    assert sg.GRACE not in lexicon


# ---------------------------------------------------------------------------- tables


def test_change_days_keep_offered_days_with_a_gap_and_cancel_to_minus_inf(days):
    assert len(days) == 47  # 3 x 10 + 12 + 5; not-offered and gapless rows dropped
    cancelled = days.loc[days["cancelled"]]
    assert len(cancelled) == 2 and np.isinf(cancelled["s"]).all() and (cancelled["s"] < 0).all()
    a = days.loc[days["pattern"].str.startswith("IC1#728>S52#16270@6")]
    assert len(a) == 10 and sorted(a["s"].round(2).unique()) == [-0.6, 0.5]
    assert set(days.loc[days["pattern"].str.startswith("S5#"), "day_type"]) == {"weekend"}


def test_shortfall_shares(days):
    rows = {r["hub"]: r for r in sg.shortfall_rows(days)}
    assert [r["hub"] for r in sg.shortfall_rows(days)] == ["all", "Bern", "Olten", "Zürich HB"]
    total = rows["all"]
    # short (finite s < 0): A 4 x -0.6, B 3 x -3.5, C 2 x -2, D 1 x -5 = 10 of 47 days
    assert (total["n_days"], total["n_cancelled"], total["n_short"]) == (47, 2, 10)
    assert total["share_short"] == pytest.approx(10 / 47)
    assert total["share_short_lt_0_5"] == 0.0
    assert total["share_short_lt_1"] == pytest.approx(4 / 10)
    assert total["share_short_lt_2"] == pytest.approx(4 / 10)  # -2 is not less than 2 short
    assert total["share_short_lt_3"] == pytest.approx(6 / 10)
    assert rows["Olten"]["n_short"] == 0 and rows["Olten"]["share_short_lt_1"] is None


def _verdicts(rows, rule, convention="missed", hub="all"):
    return next(r for r in rows if r["rule"] == rule and r["cancelled_days"] == convention
                and r["hub"] == hub)  # fmt: skip


def test_verdicts_per_word_and_cancelled_convention(days):
    rows = sg.verdict_rows(days, VOCAB, CONFIG)
    off, grace = _verdicts(rows, "official"), _verdicts(rows, "grace")
    assert off["n_patterns"] == grace["n_patterns"] == 4  # D has 5 days < min_days
    assert (off["n_safe"], off["n_at_risk"], off["n_risky"]) == (0, 2, 2)  # C, E | A, B
    assert (grace["n_safe"], grace["n_at_risk"], grace["n_risky"]) == (1, 2, 1)  # A | C, E | B
    left_out = _verdicts(rows, "grace", "left out")
    assert (left_out["n_safe"], left_out["n_at_risk"], left_out["n_risky"]) == (2, 1, 1)  # + E
    assert _verdicts(rows, "official", hub="Bern")["n_patterns"] == 2
    assert grace["share_safe"] == pytest.approx(0.25)


def test_flips_only_go_towards_safe(days):
    flips = {(r["official"], r["grace"]): r["n"] for r in sg.flip_rows(days, VOCAB, CONFIG)}
    assert flips[("risky", "safe")] == 1 and flips[("risky", "risky")] == 1
    assert flips[("at_risk", "at_risk")] == 2 and sum(flips.values()) == 4
    order = list(sg.WORDS)
    assert all(n == 0 for (a, b), n in flips.items() if order.index(b) > order.index(a))


def test_sweep_has_the_official_reference_and_rule_b(days):
    rows = sg.sweep_rows(days, VOCAB, CONFIG)
    assert [r["rule"] for r in rows] == ["official", *[f"g={g:g}" for g in sg.SWEEP_STARTS]]
    verdicts = sg.verdict_rows(days, VOCAB, CONFIG)
    for name, rule in (("official", "official"), ("g=1", "grace")):
        r = next(x for x in rows if x["rule"] == name)
        v = _verdicts(verdicts, rule)
        assert [r[f"share_{w}"] for w in sg.WORDS] == [v[f"share_{w}"] for w in sg.WORDS]
    b = [r for r in rows if r["is_rule_b"]]
    assert len(b) == 1 and (b[0]["start_short_min"], b[0]["full_short_min"]) == (1.0, 3.0)
    within = [r["share_short_within_start"] for r in rows[1:]]
    assert within[0] == 0.0 and within == sorted(within)
    assert rows[0]["start_short_min"] is None and rows[0]["share_short_within_start"] is None


def test_histogram_counts_every_day_once(days):
    rows = sg.histogram_rows(days)
    assert sum(r["n"] for r in rows) == len(days)
    assert rows[0] == {"bin_lo": None, "bin_hi": -10.0, "n": 2}  # the two cancelled days
    assert rows[-1]["bin_hi"] is None and len(rows) == 2 + 40
    assert next(r for r in rows if r["bin_lo"] == 0.0)["n"] == 0  # no slack in [0, 0.5)
    assert next(r for r in rows if r["bin_lo"] == 0.5)["n"] == 6  # A's six +0.5 days
    assert next(r for r in rows if r["bin_lo"] == -1.0)["n"] == 4  # A's -0.6 days


# ---------------------------------------------------------------------------- run / CLI


def _ctx(days: pd.DataFrame) -> Context:
    ctx = Context(config=CONFIG, sample=True, paths={}, seed=0)
    ctx.cache["slack_grace"] = (days, VOCAB)
    return ctx


def test_registered_as_tables_only_and_cli_writes_only_csvs(days, tmp_path):
    assert "urban_computing.evaluation.slack_grace" in registry.EXPERIMENT_MODULES
    names = {f"slack_grace_{n}" for n in ("shortfall", "verdicts", "flips", "sweep", "histogram")}
    assert names <= set(registry.TABLES)
    assert not [k for k, fn in registry.EXPERIMENTS.items() if fn.__module__ == sg.__name__]
    written = sg.write_tables(_ctx(days), tmp_path)
    assert sorted(p.name for p in written) == sorted(f"{n}.csv" for n in names)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(f"{n}.csv" for n in names)
    again = tmp_path / "again"
    sg.write_tables(_ctx(days), again)
    for p in written:
        assert p.read_bytes() == (again / p.name).read_bytes()  # deterministic
    mk = (ROOT / "Makefile").read_text()
    assert "python -m urban_computing.evaluation.slack_grace" in mk[mk.index("\nslack-grace:") :]


def test_real_context_uses_the_runner_paths():
    ctx = sg.real_context(ROOT / "config" / "study.yaml")
    assert not ctx.sample and ctx.paths["vocabulary"] == "config/vocabulary.yaml"
    assert ctx.paths["connections"].endswith("connections.parquet")


# ---------------------------------------------------------------------------- figure, paper


def test_figure_is_deterministic_and_needs_its_tables(days, tmp_path):
    plot = _load("plot_slack_grace")
    sg.write_tables(_ctx(days), tmp_path)
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    assert plot.main(["--tables", str(tmp_path), "--out", str(a)]) == 0
    assert plot.main(["--tables", str(tmp_path), "--out", str(b)]) == 0
    assert a.read_bytes()[:4] == b"%PDF" and a.read_bytes() == b.read_bytes()
    assert plot.main(["--tables", str(tmp_path / "none"), "--out", str(a)]) == 2
    assert plot._spread({"risky": 4.8, "at_risk": 7.0, "safe": 88.0}, gap=7.0) == {
        "risky": 4.8, "at_risk": pytest.approx(11.8), "safe": 88.0
    }  # fmt: skip
    mk = (ROOT / "Makefile").read_text()
    target = mk[mk.index("\npaper-numbers:") :].split("\n\n")[0]
    assert target.index("export_paper_numbers.py") < target.index("plot_slack_grace.py")
    ignored = (ROOT / "paper" / ".gitignore").read_text()
    assert "tables/slack_grace.tex" in ignored and "figures/slack_grace.pdf" in ignored


def test_paper_macros_and_table_from_the_csvs(days, tmp_path):
    exp = _load("export_paper_numbers")
    sg.write_tables(_ctx(days), tmp_path)
    sink = exp._Sink()
    exp._slack_grace_macros(sink, tmp_path)
    pairs = [line[len("\\newcommand{\\") : -1].split("}{", 1) for line in sink.lines
             if line.startswith("\\newcommand")]  # fmt: skip
    macros = dict(pairs)
    assert not sink.missing, sink.missing
    assert macros["SlackGraceNDays"] == "47" and macros["SlackGraceNShort"] == "10"
    assert macros["SlackGraceNPatterns"] == "4"
    assert macros["SlackGraceShortUnderOneMinPct"] == exp.pct(0.4)
    assert macros["SlackGraceOfficialRiskyPct"] == exp.pct(0.5)
    assert macros["SlackGraceGraceRiskyPct"] == exp.pct(0.25)
    assert macros["SlackGraceGraceSafeNoCancelPct"] == exp.pct(0.5)
    assert macros["SlackGraceRiskyToSafe"] == "1" and macros["SlackGraceNStricter"] == "0"
    assert macros["SlackGraceSweepMaxStart"] == "3"
    table = sink.tables["slack_grace.tex"]
    assert "Cancelled left out" in table and "\\placeholder" not in table
    empty = exp._Sink()
    exp._slack_grace_macros(empty, tmp_path / "none")
    assert empty.missing and "\\placeholder" in empty.tables["slack_grace.tex"]


def test_paper_uses_only_defined_slack_grace_macros():
    exp = _load("export_paper_numbers")
    tex = "\n".join(exp.result_tables({}, None, CONFIG).lines)  # placeholders, no tables
    defined = set(__import__("re").findall(r"\\newcommand\{\\(SlackGrace\w+)\}", tex))
    used = set()
    # UC-110: the final report replaces this analysis by the change rule (D-045) and may use
    # none of these macros; every one it uses must still be defined.
    for path in sorted((ROOT / "paper" / "sections").glob("*.tex")):
        src = path.read_text(encoding="utf-8")
        used |= set(__import__("re").findall(r"\\(SlackGrace[A-Za-z]+)", src))
    assert defined and used <= defined, used - defined


def test_csv_round_trip_keeps_empty_cells_empty(days, tmp_path):
    sg.write_tables(_ctx(days), tmp_path)
    with (tmp_path / "slack_grace_sweep.csv").open(encoding="utf-8", newline="") as f:
        first = next(csv.DictReader(f))
    assert first["rule"] == "official" and first["start_short_min"] == ""


def test_sweep_trapezoids_are_valid():
    width = float(VOCAB.summarizers[sg.GRACE]["missed"].d) - float(
        VOCAB.summarizers[sg.GRACE]["missed"].c
    )
    assert width == 2.0
    for g in sg.SWEEP_STARTS:
        t = Trapezoid(None, None, -(g + width), -g)
        assert t(np.array(-g)) == 0.0 and t(np.array(-(g + width))) == 1.0

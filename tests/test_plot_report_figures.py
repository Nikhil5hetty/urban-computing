"""UC-110: the report figures (scripts/plot_report_figures.py) on synthetic inputs."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load():
    path = ROOT / "scripts" / "plot_report_figures.py"
    spec = importlib.util.spec_from_file_location("plot_report_figures", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["plot_report_figures"] = mod
    spec.loader.exec_module(mod)
    return mod


fig = _load()

RESULTS = {"hypotheses": {"H12": {"details": {"by_quantifier": {
    "few": {"point": 0.9, "n_hold": 9, "n_valid": 10},
    "about_half": {"point": 0.2, "n_hold": 1, "n_valid": 5},
    "most": {"point": 0.85, "n_hold": 17, "n_valid": 20}}}}}}  # fmt: skip

# spare, train rule, crisp change rule, fuzzy change rule
PATTERNS = [
    (0, "safe", "at_risk", "risky"),  # tight: fuzzy more cautious than both
    (1, "safe", "risky", "risky"),  # tight: more cautious than the train rule only
    (2, "at_risk", "at_risk", "at_risk"),  # same
    (4, "risky", "safe", "safe"),  # spare: less cautious than the train rule
    (5, "safe", "safe", "safe"),
    (6, "", "safe", "safe"),  # no train verdict: left out of the train comparison
]


def _rows() -> list[dict[str, str]]:
    return [{"spare": str(b), "train": t, "crisp": c, "fuzzy": f} for b, t, c, f in PATTERNS]


def test_h11_rows_pool_all_quantifiers():
    rows = fig.h11_rows(RESULTS)
    assert [r[0] for r in rows] == ["all valid", "few", "most", "about half"]
    assert rows[0][1:] == (27 / 35, 35)
    assert rows[3][1:] == (0.2, 5)


def test_srq2_series_counts_direction_and_spare_groups():
    s = fig.srq2_series(_rows())
    assert s["overall"]["train", "fuzzy"] == (2, 1, 5)  # (more cautious, less cautious, compared)
    assert s["overall"]["crisp", "fuzzy"] == (1, 0, 6)
    assert s["overall"]["train", "crisp"] == (2, 1, 5)
    tight = s["by_spare"]["train", "fuzzy"][0]
    assert tight[0] == "0–1" and tight[1:] == (1.0, 2, 0, 2)
    assert s["by_spare"]["train", "fuzzy"][2][1:] == (
        1 / 2,
        0,
        1,
        2,
    )  # spare >= 3, one without train
    assert s["by_spare"]["crisp", "fuzzy"][1][1:] == (0.0, 0, 0, 1)


def test_figures_are_written_and_deterministic(tmp_path):
    res = tmp_path / "results.json"
    res.write_text(json.dumps(RESULTS))
    tables = tmp_path / "tables"
    tables.mkdir()
    with (tables / "srq2_patterns.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["spare", "train", "crisp", "fuzzy"])
        w.writeheader()
        w.writerows(_rows())
    args = ["--results", str(res), "--tables", str(tables)]
    assert fig.main([*args, "--out-dir", str(tmp_path / "a")]) == 0
    assert fig.main([*args, "--out-dir", str(tmp_path / "b")]) == 0
    for name in ("report_termsets.pdf", "report_results.pdf"):
        a, b = (tmp_path / "a" / name).read_bytes(), (tmp_path / "b" / name).read_bytes()
        assert a.startswith(b"%PDF") and a == b


@pytest.mark.parametrize("missing", ["results", "patterns"])
def test_missing_inputs_exit_2(tmp_path, missing, capsys):
    res = tmp_path / "results.json"
    tables = tmp_path / "tables"
    tables.mkdir()
    if missing != "results":
        res.write_text(json.dumps(RESULTS))
    if missing != "patterns":
        (tables / "srq2_patterns.csv").write_text("spare,train,crisp,fuzzy\n")
    code = fig.main(["--results", str(res), "--tables", str(tables),
                     "--out-dir", str(tmp_path / "out")])  # fmt: skip
    assert code == 2
    assert "missing" in capsys.readouterr().err or missing == "patterns"


def test_make_paper_numbers_draws_the_report_figures():
    make = (ROOT / "Makefile").read_text()
    target = make.split("\npaper-numbers:")[1].split("\n\n")[0]
    assert "scripts/plot_report_figures.py" in target

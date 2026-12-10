"""D-033 (UC-076): the fixed-rule results do not change.

H1a-H3c, H11, the invariants, the baseline tables and every existing ablation row of the
sample evaluation equal the snapshot taken on main before the change
(tests/make_regression_snapshot.py). New tables and the ablation rows of later hypotheses
(H31-H33, D-034) are not compared; H21 and H22 are in the snapshot since UC-080, which flips
the study defaults to the revised rules (D-034) and must leave all of these unchanged.
Numbers (also numeric CSV cells) are compared with a relative tolerance of 1e-9: the snapshot
was written on macOS and CI runs on Linux, where the last bits of a float sum may differ.
"""

from __future__ import annotations

import json
import math

from tests.make_regression_snapshot import HYPOTHESES, SNAPSHOT, sample_results

REL_TOL = 1e-9


def _number(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def differences(expected, actual, path: str = "") -> list[str]:
    """Paths where `actual` differs from `expected` (numbers within REL_TOL are equal)."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        out = [f"{path}/{k}: missing" for k in expected.keys() - actual.keys()]
        out += [f"{path}/{k}: extra" for k in actual.keys() - expected.keys()]
        for key in expected.keys() & actual.keys():
            out += differences(expected[key], actual[key], f"{path}/{key}")
        return out
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [f"{path}: {len(actual)} items, expected {len(expected)}"]
        return [d for i, (e, a) in enumerate(zip(expected, actual, strict=True))
                for d in differences(e, a, f"{path}[{i}]")]  # fmt: skip
    e, a = _number(expected), _number(actual)
    if e is not None and a is not None:
        same = math.isclose(e, a, rel_tol=REL_TOL, abs_tol=1e-12) or (e != e and a != a)
    else:
        same = expected == actual
    return [] if same else [f"{path}: {actual!r} != expected {expected!r}"]


def test_differences_tolerates_float_noise_only():
    assert differences({"x": 0.1 + 0.2, "s": "0.30000000000000004"}, {"x": 0.3, "s": "0.3"}) == []
    assert differences({"x": 0.3}, {"x": 0.31}) and differences({"v": "a"}, {"v": "b"})


def test_sample_results_equal_pre_d033_snapshot():
    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    actual = json.loads(json.dumps(sample_results(), sort_keys=True, ensure_ascii=False))
    diffs = []
    for key in HYPOTHESES:
        diffs += differences(expected["hypotheses"][key], actual["hypotheses"][key], key)
    diffs += differences(expected["invariants"], actual["invariants"], "invariants")
    # Ablation rows of hypotheses added later (H31-H33, D-034) are not compared; the rows of
    # the snapshot's hypotheses must be identical and in the same order.
    tables = dict(actual["tables"])
    tables["ablations"] = [r for r in tables.get("ablations", []) if r["hypothesis"] in HYPOTHESES]
    diffs += differences(expected["tables"], tables, "tables")
    assert not diffs, "\n".join(diffs[:40])

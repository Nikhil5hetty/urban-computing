"""The sample run reproduces the committed snapshot (tests/make_regression_snapshot.py).

Numbers (also numeric CSV cells) are compared with a relative tolerance of 1e-9: the snapshot
was written on macOS and CI runs on Linux, where the last bits of a float sum may differ.
"""

from __future__ import annotations

import json
import math

from tests.make_regression_snapshot import SNAPSHOT, sample_results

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


def test_sample_results_equal_the_snapshot():
    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    actual = json.loads(json.dumps(sample_results(), sort_keys=True, ensure_ascii=False))
    diffs = differences(expected, actual)
    assert not diffs, "\n".join(diffs[:40])

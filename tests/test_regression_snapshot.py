"""D-033 (UC-076): the fixed-rule results do not change.

H1a-H3c, H11, the invariants, the baseline tables and every existing ablation row of the
sample evaluation equal the snapshot taken on main before the change
(tests/make_regression_snapshot.py). New rows or tables (H21, H22) are not compared.
"""

from __future__ import annotations

import json

from tests.make_regression_snapshot import HYPOTHESES, SNAPSHOT, sample_results


def test_sample_results_equal_pre_d033_snapshot():
    expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    actual = json.loads(json.dumps(sample_results(), sort_keys=True, ensure_ascii=False))
    for key in HYPOTHESES:
        assert actual["hypotheses"][key] == expected["hypotheses"][key], key
    assert actual["invariants"] == expected["invariants"]
    assert actual["tables"].keys() == expected["tables"].keys()
    for name, rows in expected["tables"].items():
        assert actual["tables"][name] == rows, name

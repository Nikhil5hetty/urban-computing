"""UC-098: the cluster graph of an exact-trip change (app/cluster_view.py).

Pure checks on the figure (one dot per day in each panel, stacking, the axis range, labels)
and an AppTest run of `render` (an image and the caption).
"""

from __future__ import annotations

import pytest

pytest.importorskip("matplotlib")
AppTest = pytest.importorskip("streamlit.testing.v1").AppTest

from app import cluster_view as cv  # noqa: E402
from tests import planner_samples as samples  # noqa: E402


def _cluster(**overrides) -> dict:
    base = {
        "n_unmeasured": 0,
        "curve": {"slack": [-8.0, -3.0, -1.0, 8.0], "mu": [1.0, 1.0, 0.0, 0.0]},
        "planned": 13.0,
        "official": 6.0,
        "grace": 1.0,
        "full": 3.0,
        "value": 0.15,
        "word": "At risk",
        "points": [
            {"day": "Thu 1 Oct", "change": 12.9, "mu": 0.0, "zone": "kept"},
            {"day": "Fri 2 Oct", "change": 12.95, "mu": 0.0, "zone": "kept"},
            {"day": "Mon 5 Oct", "change": 11.0, "mu": 0.5, "zone": "partly"},
            {"day": "Tue 6 Oct", "change": 3.0, "mu": 1.0, "zone": "lost"},  # off the axis
        ],
    }
    return {**base, **overrides}


def test_one_dot_per_day_in_each_panel_and_stacks():
    cl = _cluster()
    fig = cv.figure(cl)
    top, bottom = fig.axes
    n_top = sum(len(c.get_offsets()) for c in top.collections)
    n_bottom = sum(len(c.get_offsets()) for c in bottom.collections)
    assert n_top == n_bottom == len(cl["points"])
    levels = [k for _, k, _ in cv.stacks(cl)]
    assert levels[:2] == [0, 1]  # 12.9 and 12.95 share a bin
    lo, hi = cv.x_range(cl)
    assert (lo, hi) == (5.0, 15.0)  # at most 8 min below the planned 13
    xs = [x for x, _, _ in cv.stacks(cl)]
    assert xs[3] == pytest.approx(lo + cv.BIN / 2)  # the 3-min day sits at the edge
    texts = " ".join(t.get_text() for t in bottom.texts)
    assert "◂ 1 day at 3 min" in texts
    assert "planned 13 min" in texts and "official minimum 6" in texts
    assert {"kept the planned time", "partly lost", "lost"} <= {t.get_text() for t in bottom.texts}


def test_planned_equal_to_official_gets_one_label():
    fig = cv.figure(_cluster(planned=6.0, official=6.0, points=[
        {"day": "Thu 1 Oct", "change": 5.3, "mu": 0.0, "zone": "kept"}]))  # fmt: skip
    texts = [t.get_text().strip() for t in fig.axes[1].texts]
    assert "planned 6 min = official minimum" in texts
    assert not any(t.startswith("official minimum") for t in texts)


def test_caption_repeats_the_view_model():
    assert cv.caption(_cluster()) == (
        "Each dot is one of the 4 days. p_miss = mean membership in “missed” = 0.15 → At risk."
    )
    assert cv.caption(_cluster(n_unmeasured=2)).endswith(
        "2 more days without a measured change time count as missed."
    )


def test_render_shows_an_image_and_the_caption():
    code = (
        "from app import cluster_view\n"
        "from tests import planner_samples\n"
        "cluster_view.render(planner_samples.detail_vm()['verdict_math']['cluster'])\n"
    )
    at = AppTest.from_string(code, default_timeout=60).run()
    assert not at.exception, [e.value for e in at.exception]
    assert [type(e).__name__ for e in at.main][1:3] == ["Image", "Caption"]
    cl = samples.detail_vm()["verdict_math"]["cluster"]
    assert [c.value for c in at.caption] == [cv.caption(cl)]

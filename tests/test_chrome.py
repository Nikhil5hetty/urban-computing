"""UC-108 (D-044): the app's theme (Swiss Joint Master site + slides) in app/chrome.py.

The theme's text colours meet WCAG AA (4.5:1) on the ground and the cards, amber is only
decoration, the Streamlit config uses the same colours, and no view keeps the old blue or
an operator colour.
"""

from __future__ import annotations

import re
from pathlib import Path

from app import about_view, chrome, explore_view, trip_view

ROOT = Path(__file__).resolve().parents[1]


def _luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(fg: str, bg: str) -> float:
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_text_colours_meet_4_5_to_1():
    t = chrome.THEME
    for fg in ("ink", "ink2", "ink3", "navy"):
        for bg in ("ground", "card", "tint"):
            assert _contrast(t[fg], t[bg]) >= 4.5, (fg, bg)
    for bg in ("navy", "navy_dark"):  # white text on the hero
        assert _contrast("#FFFFFF", t[bg]) >= 4.5
    assert _contrast(t["amber"], t["card"]) < 4.5  # why amber is never used for text


def test_streamlit_config_uses_the_theme():
    toml = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    t = chrome.THEME
    for key, token in (("primaryColor", "navy"), ("backgroundColor", "ground"),
                       ("textColor", "ink"), ("linkColor", "navy")):  # fmt: skip
        assert f'{key} = "{t[token]}"' in toml


def test_no_old_blue_or_operator_red_in_the_views():
    css = chrome.CSS + trip_view.CSS + explore_view.CSS + about_view.CSS
    assert not re.search("1F4FA8", css, re.I) and not re.search("EB0000", css, re.I)
    assert chrome.THEME["amber"] in chrome.CSS  # the amber rule on the app bar
    assert chrome.SEMINAR in chrome.bar_html()

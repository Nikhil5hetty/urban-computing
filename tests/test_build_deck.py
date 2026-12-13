"""UC-102: the HTML deck takes every result from paper/numbers.tex (invariant I6)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_deck", ROOT / "slides" / "build_deck.py")
assert _spec and _spec.loader
build_deck = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_deck)


def test_read_macros(tmp_path: Path) -> None:
    numbers = tmp_path / "numbers.tex"
    numbers.write_text(
        "% generated\n\\newcommand{\\HtwoonePointPct}{51\\%}\n\\newcommand{\\Hx}{--}\n",
        encoding="utf-8",
    )
    assert build_deck.read_macros(numbers) == {"HtwoonePointPct": "51\\%", "Hx": "--"}


@pytest.mark.parametrize(
    ("tex", "text"),
    [
        ("51\\%", "51%"),
        ("$-58$", "−58"),
        ("$<$ 0.001", "&lt; 0.001"),
        ("2--3\\%", "2–3%"),
        ("--", "–"),
        ("[86\\%, 90\\%]", "[86%, 90%]"),
        ("late\\_ok \\& 50\\% on time.", "late_ok &amp; 50% on time."),
    ],
)
def test_tex_to_text(tex: str, text: str) -> None:
    assert build_deck.tex_to_text(tex) == text


def test_tex_to_text_rejects_unknown_tex() -> None:
    with pytest.raises(ValueError):
        build_deck.tex_to_text("\\textbf{51}")


def test_render_fills_and_fails_on_unknown_macro() -> None:
    assert build_deck.render("<b>{{A}}</b> {{ A }}", {"A": "51\\%"}) == "<b>51%</b> 51%"
    with pytest.raises(KeyError, match="Nope"):
        build_deck.render("{{Nope}}", {"A": "1"})


def test_read_config_decision_sets(tmp_path: Path) -> None:
    vocab = tmp_path / "vocabulary.yaml"
    vocab.write_text(
        "quantifiers:\n  core:   # Pincay words\n    few: [null, null, 0.1, 0.35]\n"
        "    about_half: [0.3, 0.45, 0.55, 0.7]\n    most: [0.5, 0.85, null, null]\n"
        "  other:\n    few: [0, 0, 0.2, 0.4]\n# decision words\ndecision_words: [safe, risky]\n"
        "decision_sets:\n  safe:    [null, null, 0.05, 0.10]\n"
        "  at_risk: [0.05, 0.10, 0.20, 0.30]  # mid\n  risky:   [0.20, 0.30, null, null]\n"
        "other: 1\n",
        encoding="utf-8",
    )
    config = build_deck.read_config(vocab)
    sets = json.loads(config["DecisionSets"])
    assert sets == {"safe": [None, None, 0.05, 0.1], "at_risk": [0.05, 0.1, 0.2, 0.3],
                    "risky": [0.2, 0.3, None, None]}  # fmt: skip
    assert json.loads(config["Quantifiers"])["few"] == [None, None, 0.1, 0.35]


def test_render_config_placeholder() -> None:
    out = build_deck.render('<g data-sets="{{config:DecisionSets}}">{{A}}</g>', {"A": "1"},
                            {"DecisionSets": '{"safe": [null]}'})  # fmt: skip
    assert out == '<g data-sets="{&quot;safe&quot;: [null]}">1</g>'
    with pytest.raises(KeyError, match="config:Nope"):
        build_deck.render("{{config:Nope}}", {}, {})


def test_render_fact_placeholder(tmp_path: Path) -> None:
    facts = tmp_path / "facts.json"
    facts.write_text(json.dumps({"_about": "x", "Sbb": {"value": "94.1%", "what": "trains",
                     "source": "https://example.org/p", "read": "2026-12-12"}}))  # fmt: skip
    values = build_deck.read_facts(facts)
    assert values == {"Sbb": "94.1%"}
    assert build_deck.render("<b>{{fact:Sbb}}</b>", {}, {}, values) == "<b>94.1%</b>"
    with pytest.raises(KeyError, match="fact:Nope"):
        build_deck.render("{{fact:Nope}}", {}, {}, values)


def test_render_app_placeholder() -> None:
    assert build_deck.render("{{app:Arrivals}} arrivals", {}, app={"Arrivals": "12,732,172"}) == (
        "12,732,172 arrivals"
    )
    with pytest.raises(KeyError, match="app:Nope"):
        build_deck.render("{{app:Nope}}", {}, app={})


def test_read_facts_requires_a_source(tmp_path: Path) -> None:
    facts = tmp_path / "facts.json"
    facts.write_text(json.dumps({"Sbb": {"value": "94.1%", "what": "trains", "read": "x"}}))
    with pytest.raises(ValueError, match="Sbb"):
        build_deck.read_facts(facts)


def test_pending_results_keep_layout(tmp_path: Path) -> None:
    cfg = tmp_path / "pending.json"
    cfg.write_text(json.dumps({"pending": True, "prefixes": ["Hone"], "except": ["Tcell"]}))
    pending = build_deck.read_pending(cfg)
    macros = {"HonePct": "51\\%", "HoneTcell": "7", "Other": "3"}
    template = ('<p data-n="{{HonePct}}">{{HonePct}} {{HoneTcell}} {{Other}}</p>'
                '<svg><text>{{HonePct}}</text></svg>')  # fmt: skip
    out = build_deck.render(template, macros, pending=pending)
    assert out == ('<p data-n=""><span class="pending">pending</span> 7 3</p>'
                   '<svg><text><tspan class="pending">pending</tspan></text></svg>')  # fmt: skip
    cfg.write_text(json.dumps({"pending": False, "prefixes": ["Hone"]}))
    assert build_deck.render("{{HonePct}}", macros, pending=build_deck.read_pending(cfg)) == "51%"
    assert build_deck.read_pending(tmp_path / "missing.json")("HonePct") is False


def test_check_flags_typed_numbers_in_visible_text_only() -> None:
    template = """
    <style>.a { opacity: 0.5; width: 50%; }</style>
    <p>{{HtwoonePointPct}} of cells, at 17:32, 3-minute rule</p>
    <svg aria-label="share 0.74"><rect width="0.5"/></svg>
    <p>about 51 % of cells</p>
    <script>const s = 0.25;</script>
    """
    found = sorted(v.text for v in build_deck.check(template))
    assert found == ["0.74", "51 %"]


def test_deck_template_passes_i6() -> None:
    template = build_deck.TEMPLATE.read_text(encoding="utf-8")
    assert build_deck.check(template) == []


def test_deck_template_uses_only_known_macros() -> None:
    template = build_deck.TEMPLATE.read_text(encoding="utf-8")
    names = set(build_deck.PLACEHOLDER.findall(template))
    if not build_deck.NUMBERS.is_file():
        pytest.skip("paper/numbers.tex not built (make paper-numbers)")
    assert names <= set(build_deck.read_macros())
    configs = set(build_deck.CONFIG_PLACEHOLDER.findall(template))
    assert configs <= set(build_deck.read_config())
    assert set(build_deck.FACT_PLACEHOLDER.findall(template)) <= set(build_deck.read_facts())
    apps = set(build_deck.APP_PLACEHOLDER.findall(template))
    if apps and not build_deck.APP.is_file():
        pytest.skip("slides/deck/app.json not built (slides/app_numbers.py)")
    assert apps <= set(build_deck.read_app())

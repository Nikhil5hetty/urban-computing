"""Fuzzy words view (UC-093): the membership functions behind every word the assistant says.

A summary reads "Q of the R trains are S" (docs/glossary.md, docs/methods.md §2):
- Q, quantifier ("few", "about half", "most"): a fuzzy set over a share in [0, 1];
- R, restriction ("morning peak", "weekdays", "this exact connection"): which trains or days
  the share is taken over; crisp in this study (a train is in it or not);
- S, summarizer ("late", "missed"): a fuzzy set over a measured value in minutes.
The verdict words (safe / at risk / risky) are fuzzy sets over the share of missed changes.

Everything is read from config/vocabulary.yaml (`data.vocab`) and config/study.yaml
(`time_bands`, `mining.beta`), so the charts always show the words in use. `panels` is pure
(NumPy only) and tested; `render` draws it with matplotlib (one chart per panel, two per row
on wide screens, one per row on phones). Query parameter `p_miss` (from the "How is this
verdict computed?" link of the journey planner) marks a share on the verdict chart.
"""

from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import streamlit as st  # noqa: E402

from urban_computing.assistant.engine import CAUTION, decision_sets  # noqa: E402
from urban_computing.assistant.render import DECISION_LABEL  # noqa: E402
from urban_computing.assistant.trip_answer import (  # noqa: E402
    GRACE_SLACK,
    grace_of,
    slack_words,
    yardstick,
)
from urban_computing.fuzzy.vocabulary import Trapezoid, Vocabulary  # noqa: E402

# Okabe-Ito colours (colour-blind safe) and a line style per word, so words are never told
# apart by hue alone; every curve is also labelled on the chart.
COLORS = ("#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9")
STYLES = ("-", "--", "-.", ":", (0, (5, 1, 1, 1)), (0, (1, 1)))
VERDICT_COLORS = {"safe": "#1A6B30", "at_risk": "#B26A00", "risky": "#A11F1F"}
WORD_TEXT = {"about_half": "about half", "on_time": "on time", "slightly_late": "slightly late",
             "very_late": "very late", "at_risk": "at risk", "late_for_my_transfer":
             "late for my transfer"}  # fmt: skip
EXAMPLE_MARGIN_MIN = 4.0  # the margin of the "late for my transfer" example chart (minutes)
# (planned P, official T): Olten, Bern, Zürich HB
CHANGE_EXAMPLES = ((6.0, 5.0), (12.0, 6.0), (9.0, 7.0))
POINTS = 601
# D-053: word sets of the study that do not decide the verdict stay closed.
EXTRA_LABEL = {"Q": "Other quantifier sets in the study (not used in the app)",
               "S": "Other words for a change in the study (not used for the verdict)"}  # fmt: skip

INTRO = (
    "The assistant speaks in words. Each word is a **fuzzy set**: a membership function that "
    "turns a measured number into a degree of truth between 0 (not at all) and 1 (fully). "
    "A sentence has the form **“Q of the R trains are S”**, for example “On **few** "
    "**weekdays** (R) you **miss** (S) the change at Bern”."
)
TRUTH_RULE = (
    "**How a sentence gets its truth.** For each train or day x in R, μ_S(x) says how much it "
    "is S. The fuzzy share is p = (μ_S(x₁) + … + μ_S(xₙ)) / n. The truth of the sentence is "
    "μ_Q(p). A sentence is shown only if its truth is at least β = {beta:g} and it passes the "
    "evidence check (docs/methods.md §2, §5.1)."
)
VERDICT_RULE = (
    "**How the verdict is picked.** p_miss is the fuzzy share of the counted days that count "
    "as missed (μ_missed at the change, the word shown under S). The verdict is "
    "the word below "
    "with the highest membership at p_miss; a tie goes to the more cautious word. The "
    "crossovers (membership 0.5) lie at 7.5 % and 25 %."
)


def word_text(word: str) -> str:
    """'about_half' -> 'about half' (display name of a vocabulary word)."""
    return WORD_TEXT.get(word, word.replace("_", " "))


def _fmt(x: float, unit: str) -> str:
    if unit == "%":
        return f"{100 * x:g} %"
    return f"{x:g} {unit}".strip()


def describe(t: Trapezoid, unit: str) -> str:
    """Plain-language breakpoints of a trapezoid [a, b, c, d]: where the word is fully true
    and where it is partly true, e.g. 'fully true up to 10 %; partly 10 %–35 %'."""
    lo = None if t.b is None else float(t.b)
    hi = None if t.c is None else float(t.c)
    if lo is None and hi is not None:
        full = f"fully true up to {_fmt(hi, unit)}"
    elif hi is None and lo is not None:
        full = f"fully true from {_fmt(lo, unit)}"
    elif lo == hi:
        full = f"fully true only at {_fmt(lo, unit)}"  # type: ignore[arg-type]
    else:
        full = f"fully true {_fmt(lo, unit)}–{_fmt(hi, unit)}"  # type: ignore[arg-type]
    parts = []
    if t.a is not None and t.b is not None and t.a < t.b:
        parts.append(f"{_fmt(t.a, unit)}–{_fmt(t.b, unit)}")
    if t.c is not None and t.d is not None and t.c < t.d:
        parts.append(f"{_fmt(t.c, unit)}–{_fmt(t.d, unit)}")
    return full + (f"; partly {' and '.join(parts)}" if parts else "")


def _curves(sets: dict[str, Trapezoid], x: np.ndarray, unit: str) -> list[dict]:
    return [
        {"word": w, "label": word_text(w), "y": np.asarray(t(x), dtype=np.float64),
         "breaks": [t.a, t.b, t.c, t.d], "text": describe(t, unit)}
        for w, t in sets.items()
    ]  # fmt: skip


def _band_minutes(hhmm: str) -> float:
    h, m = hhmm.split(":")
    return 60 * int(h) + int(m)


def panels(vocab: Vocabulary, config: dict) -> list[dict]:
    """The charts of the view, in order: Q (core quantifiers; Pincay 2021 baseline and the
    extended ablation set as extra panels), S (arrival delay, change slack, late for my
    transfer at a 4-min margin), R (time bands, crisp), and the verdict words over p_miss.

    Each panel: {group "Q" | "S" | "R" | "D", key, title, question, x (np.ndarray), x_label,
    unit ("%" or "min" or "h"), curves [{word, label, y, breaks, text}], note, extra}.
    y is the membership at x (in [0, 1]); breaks are [a, b, c, d] (None = open shoulder)."""
    share = np.linspace(0.0, 1.0, POINTS)
    out: list[dict] = []
    core = vocab.quantifiers["core"]
    out.append({
        "group": "Q", "key": "q_core", "title": "Q · Quantifiers: how many?",
        "question": "“few”, “about half”, “most” of the trains or days",
        "x": share, "x_label": "share p (fuzzy share of trains or days that are S)",
        "unit": "%", "curves": _curves(core, share, "%"),
        "note": "Used in every sentence of the app (same three words as Pincay et al. 2021, "
        "with the study's own breakpoints, D-028).", "extra": False,
    })  # fmt: skip
    for key, title in (("pincay2021", "Q · Pincay et al. 2021 (baseline only)"),
                       ("extended", "Q · Extended set (ablation only)")):  # fmt: skip
        if key in vocab.quantifiers:
            out.append({
                "group": "Q", "key": f"q_{key}", "title": title, "question": "",
                "x": share, "x_label": "share p", "unit": "%",
                "curves": _curves(vocab.quantifiers[key], share, "%"),
                "note": "Not used in the app's sentences.", "extra": True,
            })  # fmt: skip
    delay = np.linspace(-3.0, 15.0, POINTS)
    out.append({
        "group": "S", "key": "s_delay", "title": "S · Arrival delay",
        "question": "how late a train arrives (actual − planned arrival)",
        "x": delay, "x_label": "arrival delay (minutes)", "unit": "min",
        "curves": _curves(vocab.summarizers["arrival_delay_minutes"], delay, "min"),
        "note": "3 min is the punctuality boundary (D-007). “late or very late” in a sentence "
        "is the larger of the two memberships.", "extra": False,
    })  # fmt: skip
    slack = np.linspace(-3.0, 5.0, POINTS)
    out.append({
        "group": "S", "key": "s_slack", "title": "S · Change slack",
        "question": "time left at the change: (actual departure − actual arrival) − official "
        "minimum transfer time",
        "x": slack, "x_label": "slack (minutes)", "unit": "min",
        "curves": _curves(vocab.summarizers["connection_slack_minutes"], slack, "min"),
        "note": "Slack words without grace: fully missed from 0.5 min short of the "
        "official minimum, partly between 0.5 and 0 min short.",
        "extra": yardstick(config) == "change",
    })  # fmt: skip
    if yardstick(config) == "change":
        out.append(change_panel(vocab))
    if GRACE_SLACK in vocab.summarizers:
        grace, full = grace_of(vocab.summarizers[GRACE_SLACK]["missed"])
        used = slack_words(config) == GRACE_SLACK and yardstick(config) != "change"
        wide = np.linspace(-5.0, 5.0, 1001)  # the full "missed" shoulder (fully true from -3)
        out.append({
            "group": "S", "key": "s_slack_grace",
            "title": f"S · Change slack with {grace:g} min grace"
            + (" (used by the Exact trip)" if used else ""),
            "question": "the same slack, judged with grace (D-038): the official minimum "
            "transfer time is a planning value, not a hard wall",
            "x": wide, "x_label": "slack (minutes)", "unit": "min",
            "curves": _curves(vocab.summarizers[GRACE_SLACK], wide, "min"),
            "note": f"Not missed up to {grace:g} min short of the official minimum, partly "
            f"between {grace:g} and {full:g} min short, fully missed from {full:g} min short."
            + (
                (
                    " The Exact trip measures it against the planned change time (D-039): "
                    "losing up to 1 min of it is fine."
                    if yardstick(config) == "planned"
                    else " This is what the exact-trip verdict counts."
                )
                if used
                else ""
            ),
            "extra": yardstick(config) == "change",
        })  # fmt: skip
    late_for_me = vocab.late_for_my_transfer(EXAMPLE_MARGIN_MIN)
    out.append({
        "group": "S", "key": "s_perception",
        "title": f"S · Late for my transfer (your margin {EXAMPLE_MARGIN_MIN:g} min)",
        "question": "a delay judged against the passenger's own change time (SRQ2)",
        "x": delay, "x_label": "arrival delay (minutes)", "unit": "min",
        "curves": _curves({"late_for_my_transfer": late_for_me}, delay, "min"),
        "note": f"Rises over the last {vocab.perception_spread_min:g} min before your margin; "
        "the margin moves with the passenger.", "extra": yardstick(config) == "change",
    })  # fmt: skip
    day = np.linspace(0.0, 24.0, 24 * 60 + 1)
    bands = []
    for name, (start, end) in (config.get("time_bands") or {}).items():
        lo, hi = _band_minutes(start) / 60, _band_minutes(end) / 60
        y = ((day >= lo) & (day < hi)).astype(np.float64)
        bands.append({"word": name, "label": word_text(name), "y": y, "breaks": [lo, lo, hi, hi],
                      "text": f"{start}–{end} (crisp: in or out)"})  # fmt: skip
    out.append({
        "group": "R", "key": "r_bands", "title": "R · Time of day",
        "question": "which trains the share is taken over",
        "x": day, "x_label": "planned time (hour of day)", "unit": "h", "curves": bands,
        "note": "Restrictions are crisp in this study (membership 0 or 1): time band, weekday "
        "group (all days, weekdays, Mondays, Fridays, weekends), line. In the journey planner "
        "R is “the days this exact connection ran on the same kind of day”.", "extra": False,
    })  # fmt: skip
    p = np.linspace(0.0, 0.5, POINTS)
    sets = decision_sets(config)
    verdict = _curves({w: sets[w] for w in CAUTION}, p, "%")
    for c in verdict:
        c["label"] = DECISION_LABEL[c["word"]]
    out.append({
        "group": "D", "key": "d_verdict", "title": "Verdict words: safe, at risk, risky",
        "question": "the decision on p_miss, the share of counted days with a missed change",
        "x": p, "x_label": "p_miss (share of counted days with a missed change)", "unit": "%",
        "curves": verdict, "note": VERDICT_RULE, "extra": False,
    })  # fmt: skip
    return out


def change_panel(vocab: Vocabulary) -> dict:
    """D-045: the Exact trip's 'missed' at a change, over the actual change time c, for the
    official minimums of the example connections CHANGE_EXAMPLES (planned P, official
    minimum T; P is not part of the rule). One curve per distinct T:
    `Vocabulary.change_missed(c, T)`; breaks = [T - w, T, T + w]."""
    cm = vocab.change_missed
    w = float(cm.width_min)
    x = np.linspace(0.0, 14.0, 1401)
    curves = []
    for official in sorted({float(t) for _, t in CHANGE_EXAMPLES}):
        curves.append({
            "word": "missed", "label": f"official minimum {official:g}",
            "y": np.asarray(cm(x, official)),
            "breaks": [official - w, official, official + w],
            "text": (f"1 up to {official - w:g} min, 0.5 at {official:g} min, 0 from "
                     f"{official + w:g} min"),
        })  # fmt: skip
    return {
        "group": "S", "key": "s_change",
        "title": "S · Missed at a change (used by the Exact trip)",
        "question": "the real change time c (actual departure − actual arrival) judged "
        "against the official minimum T, with a soft edge (D-045)",
        "x": x, "x_label": "real change time c (minutes)", "unit": "min", "curves": curves,
        "note": f"The official rule says missed iff c < T. Here the edge is soft: fully missed "
        f"from {w:g} min under the official minimum, half at exactly T, not missed from {w:g} "
        f"min above it, linear in between. The planned change time is not part of the rule. "
        "The strict view counts a day as missed iff c < T.",
        "extra": False,
    }  # fmt: skip


def verdict_at(config: dict, p_miss: float) -> list[tuple[str, float]]:
    """(verdict label, membership) of p_miss in each decision set, in CAUTION order."""
    sets = decision_sets(config)
    return [(DECISION_LABEL[w], float(np.asarray(sets[w](np.asarray(p_miss))))) for w in CAUTION]


def parse_share(value: str | None) -> float | None:
    """A share from a query parameter ('0.083'), or None if missing / not in [0, 1]."""
    try:
        x = float(value) if value is not None else math.nan
    except ValueError:
        return None
    return x if 0.0 <= x <= 1.0 else None


def figure(panel: dict, marker: float | None = None, marker_label: str | None = None):
    """Matplotlib figure of one panel: one labelled line per word (colour + line style),
    membership 0..1, optional vertical marker (a share on the verdict chart) labelled
    `marker_label` (default 'your p_miss = 0.08'; UC-108 marks the Q chart too)."""
    fig, ax = plt.subplots(figsize=(6.4, 2.9), dpi=150)
    x = panel["x"]
    scale = 100.0 if panel["unit"] == "%" else 1.0
    verdict = panel["group"] == "D"
    for i, c in enumerate(panel["curves"]):
        color = VERDICT_COLORS.get(c["word"]) if verdict else COLORS[i % len(COLORS)]
        style = STYLES[i % len(STYLES)]
        ax.plot(x * scale, c["y"], color=color, linestyle=style, linewidth=2.2, label=c["label"])
        top = np.flatnonzero(c["y"] >= c["y"].max() - 1e-9)
        # label at the plateau's middle; bands and official minimums overlap there: legend only
        if top.size and panel["group"] != "R" and panel["key"] != "s_change":
            j = top[top.size // 2]
            ax.annotate(c["label"], (x[j] * scale, min(1.0, c["y"][j])), textcoords="offset points",
                        xytext=(0, 5), ha="center", fontsize=8.5, color=color,
                        fontweight="bold")  # fmt: skip
    if marker is not None:
        ax.axvline(marker * scale, color="#212121", linewidth=1.2, linestyle="--")
        text = marker_label or f"your p_miss = {marker:.2f}"
        right = marker > 0.75 * float(x.max())  # near the right edge: label on the left
        ax.annotate(text, (marker * scale, 0.5), ha="right" if right else "left",
                    textcoords="offset points", xytext=(-6 if right else 6, 0), fontsize=8.5,
                    color="#212121")  # fmt: skip
    ax.set_ylim(-0.03, 1.18)
    ax.set_yticks([0, 0.5, 1])
    ax.set_ylabel("membership μ", fontsize=9)
    ax.set_xlabel(panel["x_label"] + (" in %" if panel["unit"] == "%" else ""), fontsize=9)
    if panel["unit"] == "h":
        ax.set_xticks(range(0, 25, 3))
    ax.tick_params(labelsize=8.5)
    ax.grid(alpha=0.25)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.32),
              ncol=min(4, len(panel["curves"])))  # fmt: skip
    fig.tight_layout()
    return fig


def _panel(panel: dict, marker: float | None = None) -> None:
    st.markdown(f"**{panel['title']}**")
    if panel["question"]:
        st.caption(panel["question"])
    fig = figure(panel, marker)
    st.pyplot(fig, width="stretch")
    plt.close(fig)
    st.markdown("\n".join(f"- **{c['label']}**: {c['text']}" for c in panel["curves"]))
    if panel["note"] and panel["group"] != "D":
        st.caption(panel["note"])


def render(data) -> None:
    """Draw the fuzzy-words view: intro, Q, S, R and the verdict words, each a section with
    membership charts (two per row on wide screens, stacked on phones) and the breakpoints
    in words.

    Input: the loaded AppData (vocab, config). Output: none (Streamlit elements)."""
    st.title("How the assistant's words work")
    st.markdown(INTRO)
    beta = float(data.config.get("mining", {}).get("beta", 0.6))
    st.markdown(TRUTH_RULE.format(beta=beta))
    all_panels = panels(data.vocab, data.config)
    marker = parse_share(st.query_params.get("p_miss"))
    sections = [
        ("Q", "Q · Quantifiers (how many?)"),
        ("S", "S · Summarizers (what is said about each train or day)"),
        ("R", "R · Restrictions (which trains or days)"),
        ("D", "The verdict words"),
    ]
    for group, heading in sections:
        st.header(heading, divider="gray")
        shown = [p for p in all_panels if p["group"] == group and not p["extra"]]
        if group == "D":
            st.markdown(VERDICT_RULE)
            if marker is not None:
                at = verdict_at(data.config, marker)
                mus = ", ".join(f"{label} {mu:.2f}" for label, mu in at)
                st.info(f"Your connection: p_miss = {marker:.2f} → memberships {mus}.")
        for i in range(0, len(shown), 2):
            cols = st.columns(2, gap="large")
            for col, panel in zip(cols, shown[i : i + 2], strict=False):
                with col:
                    _panel(panel, marker if group == "D" else None)
        extra = [p for p in all_panels if p["group"] == group and p["extra"]]
        if extra:
            with st.expander(EXTRA_LABEL[group]):
                for panel in extra:
                    _panel(panel)
    st.caption("Breakpoints: config/vocabulary.yaml (justified in docs/methods.md §1). "
               "Restrictions: config/study.yaml.")  # fmt: skip

#!/usr/bin/env python3
"""Slack-grace figure (UC-095, D-038): the two "missed" words, the real slack, the sweep.

    make paper-numbers        # runs this after scripts/export_paper_numbers.py
    python3 scripts/plot_slack_grace.py --tables results/tables \
        --out paper/figures/slack_grace.pdf

Three panels:
(a) the membership of "missed" over the slack (actual change time - official minimum),
    pre-registered (solid) and with 1 min of grace (dashed), read from
    config/vocabulary.yaml;
(b) the real slack of all observed changes at the hubs, share of change days per 0.5-min
    bin (results/tables/slack_grace_histogram.csv), days short of the official minimum
    shaded;
(c) the sweep (results/tables/slack_grace_sweep.csv): share of Safe / At risk / Risky
    change patterns when "missed" starts g minutes short (full at g + 2), the
    pre-registered word as thin horizontal references, rule B (g = 1) marked.

Exits 2 if a table is missing, so a build that includes the figure fails instead of
silently dropping it. The PDF has no creation date, so the same tables give the same file.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results" / "tables"
VOCAB = ROOT / "config" / "vocabulary.yaml"
OUT = ROOT / "paper" / "figures" / "slack_grace.pdf"
OFFICIAL, GRACE = "connection_slack_minutes", "connection_slack_grace_minutes"
INK, GRACE_COLOR, MUTED = "#1B1B1B", "#0072B2", "#6B6B6B"
WORD_COLOR = {"safe": "#009E73", "at_risk": "#E69F00", "risky": "#D55E00"}  # Okabe-Ito
WORD_LABEL = {"safe": "Safe", "at_risk": "At risk", "risky": "Risky"}
WORD_STYLE = {"safe": "-", "at_risk": "--", "risky": ":"}
HIST_WINDOW = (-6.0, 6.0)  # minutes shown in panel (b)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def histogram_shares(rows: list[dict[str, str]]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(bin lower edges, bin widths, share of all change days) of the closed 0.5-min bins;
    the shares are of every day, open end bins included in the total."""
    total = sum(int(r["n"]) for r in rows)
    closed = [r for r in rows if r["bin_lo"] and r["bin_hi"]]
    lo = np.array([float(r["bin_lo"]) for r in closed])
    width = np.array([float(r["bin_hi"]) - float(r["bin_lo"]) for r in closed])
    share = np.array([int(r["n"]) / total if total else 0.0 for r in closed])
    return lo, width, share


def sweep_series(rows: list[dict[str, str]]) -> tuple[list[float], dict, dict]:
    """(g values, {word: shares along g}, {word: share under the official word})."""
    grid = sorted((float(r["start_short_min"]), r) for r in rows if r["start_short_min"])
    official = next(r for r in rows if not r["start_short_min"])
    xs = [g for g, _ in grid]
    ys = {w: [float(r[f"share_{w}"]) for _, r in grid] for w in WORD_COLOR}
    ref = {w: float(official[f"share_{w}"]) for w in WORD_COLOR}
    return xs, ys, ref


def _spread(ys: dict[str, float], gap: float) -> dict[str, float]:
    """Label positions: the values, pushed upwards so neighbours are at least `gap` apart."""
    out: dict[str, float] = {}
    last = None
    for key, y in sorted(ys.items(), key=lambda kv: kv[1]):
        y = y if last is None else max(y, last + gap)
        out[key] = last = y
    return out


def plot(hist: list[dict[str, str]], sweep: list[dict[str, str]], vocab_path: Path,
         out: Path) -> None:  # fmt: skip
    """Write the three-panel figure (PDF, no creation date)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from urban_computing.fuzzy.vocabulary import load_vocabulary

    vocab = load_vocabulary(vocab_path)
    plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                         "axes.labelcolor": INK})  # fmt: skip
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(7.2, 2.5), gridspec_kw={"wspace": 0.42})

    # (a) the two words
    x = np.linspace(-5, 3, 801)
    off = vocab.summarizers[OFFICIAL]["missed"](x)
    gr = vocab.summarizers[GRACE]["missed"](x)
    a.plot(x, off, "-", color=INK, linewidth=2)
    a.plot(x, gr, "--", color=GRACE_COLOR, linewidth=2)
    a.annotate("pre-registered", (0.15, 0.62), color=INK, fontsize=7)
    a.annotate("1 min grace", (-4.9, 0.18), color=GRACE_COLOR, fontsize=7)
    a.axvline(0, color=MUTED, linewidth=0.6, linestyle=":")
    a.set_xlabel("slack (min): actual change $-$ official minimum")
    a.set_ylabel("membership in missed")
    a.set_ylim(-0.03, 1.05)
    a.set_title("(a) the word missed", fontsize=8, loc="left", color=INK)

    # (b) the real slack
    lo, width, share = histogram_shares(hist)
    keep = (lo >= HIST_WINDOW[0]) & (lo < HIST_WINDOW[1])
    colors = [MUTED if v < 0 else "#B9C4CF" for v in lo[keep]]
    b.bar(lo[keep], 100 * share[keep], width=width[keep] * 0.88, align="edge", color=colors)
    b.axvline(0, color=INK, linewidth=0.8)
    top = b.get_ylim()[1]
    for edge, txt in ((-1.0, "$-1$"), (-3.0, "$-3$")):
        b.axvline(edge, color=GRACE_COLOR, linewidth=0.8, linestyle="--")
        b.annotate(txt, (edge - 0.1, top * 0.97), color=GRACE_COLOR, fontsize=7, va="top",
                   ha="right")  # fmt: skip
    b.annotate("short of\nminimum", (-6.0, top * 0.62), color=INK, fontsize=6.5)
    b.set_xlabel("slack (min)")
    b.set_ylabel("share of change days (%)")
    b.set_title("(b) real slack, all hub changes", fontsize=8, loc="left", color=INK)

    # (c) the sweep
    xs, ys, ref = sweep_series(sweep)
    label_y = _spread({w: 100 * ys[w][-1] for w in WORD_COLOR}, gap=7.0)
    for w, color in WORD_COLOR.items():
        c.plot(xs, [100 * v for v in ys[w]], WORD_STYLE[w], color=color, linewidth=2,
               marker="o", markersize=3)  # fmt: skip
        c.axhline(100 * ref[w], color=color, linewidth=0.6, alpha=0.6)
        c.annotate(WORD_LABEL[w], (xs[-1] + 0.12, label_y[w]), color=INK, fontsize=7,
                   va="center")  # fmt: skip
    c.axvline(1.0, color=GRACE_COLOR, linewidth=0.8, linestyle="--")
    c.annotate("rule B", (1.05, 50), color=GRACE_COLOR, fontsize=7)
    c.annotate("thin lines: pre-registered word", (0.0, 97), color=MUTED, fontsize=6.5, va="top")
    c.set_xlim(-0.1, xs[-1] + 0.95)
    c.set_ylim(0, 100)
    c.set_xlabel("$g$: missed from $g$ min short")
    c.set_ylabel("share of change patterns (%)")
    c.set_title("(c) verdicts by grace", fontsize=8, loc="left", color=INK)

    for ax in (a, b, c):
        ax.grid(axis="y", color="#E4E4E4", linewidth=0.5)
        ax.set_axisbelow(True)
    fig.subplots_adjust(left=0.07, right=0.98, bottom=0.2, top=0.88)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--tables", type=Path, default=TABLES)
    ap.add_argument("--vocab", type=Path, default=VOCAB)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    paths = [args.tables / f"slack_grace_{n}.csv" for n in ("histogram", "sweep")]
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        print(f"{', '.join(missing)} missing: run `make slack-grace` (or `make eval`) first",
              file=sys.stderr)  # fmt: skip
        return 2
    hist, sweep = (read_csv(p) for p in paths)
    if not hist or not sweep:
        print("slack-grace tables are empty", file=sys.stderr)
        return 2
    plot(hist, sweep, args.vocab, args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

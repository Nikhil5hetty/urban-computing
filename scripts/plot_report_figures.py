#!/usr/bin/env python3
"""Figures of the paper: the term sets and the SRQ1 / SRQ2 results.

    make paper-numbers        # runs this after scripts/export_paper_numbers.py
    python3 scripts/plot_report_figures.py --results results/results.json \
        --tables results/tables --out-dir paper/figures

report_termsets.pdf (from config/vocabulary.yaml and config/study.yaml only, no results):
(a) the arrival-delay words S with the official 3-minute rule; (b) "missed" for one change
over c - T (actual change time minus official minimum); (c) the quantifiers Q with
the validity threshold beta; (d) the decision words over the share of days missed, with the
cut points of the crisp rules.

report_results.pdf (from results.json and results/tables/srq2_patterns.csv):
(a) H1.2: share of valid sentences that stay valid over their whole interval, all and by
quantifier, with the number of valid sentences; (b) verdicts that differ between two rules:
train rule (3-minute rule on the arriving train) to crisp change rule, crisp to fuzzy change
rule (H2.1) and train to fuzzy change rule, split into the second rule being more / less
cautious; (c) the same shares of the first two steps by the timetable's spare b = P - T (0-1,
2, 3+ minutes; crisp to fuzzy is H2.2).

Exits 2 if an input is missing, so a build that includes the figures fails instead of
silently dropping them. The PDFs have no creation date: the same inputs give the same files.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "results.json"
TABLES = ROOT / "results" / "tables"
VOCAB = ROOT / "config" / "vocabulary.yaml"
STUDY = ROOT / "config" / "study.yaml"
OUT_DIR = ROOT / "paper" / "figures"
INK, MUTED, NAVY, LAV, GREY = "#1B1B1B", "#6B6B6B", "#2C3178", "#9B9EC9", "#DCDCDC"
ORANGE, SKY = "#D55E00", "#56B4E9"  # Okabe-Ito: the two steps of panel (c)
WORD_COLOR = {"safe": "#009E73", "at_risk": "#E69F00", "risky": "#D55E00"}  # Okabe-Ito
DELAY_COLOR = {"on_time": "#009E73", "slightly_late": "#6B6B6B", "late": "#D55E00",
               "very_late": "#7A0010"}  # fmt: skip
Q_COLOR = {"few": INK, "about_half": NAVY, "most": "#D55E00"}
QUANTIFIERS = (("all", "all valid"), ("few", "few"), ("most", "most"),
               ("about_half", "about half"))  # fmt: skip
SPARE_GROUPS = (("0–1", lambda b: b <= 1), ("2", lambda b: (b > 1) & (b < 3)),
                ("3+", lambda b: b >= 3))  # fmt: skip
# (first rule, second rule): what changes if the second one judges the same patterns
STEPS = (("train", "crisp"), ("crisp", "fuzzy"), ("train", "fuzzy"))
STEP_LABEL = {("train", "crisp"): "train rule →\ncrisp change",
              ("crisp", "fuzzy"): "crisp change →\nfuzzy change",
              ("train", "fuzzy"): "train rule →\nfuzzy change"}  # fmt: skip
RANK = {"safe": 0, "at_risk": 1, "risky": 2}


def _style() -> Any:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 7, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                         "axes.labelcolor": INK, "axes.titlesize": 7.5,
                         "pdf.fonttype": 42})  # fmt: skip
    return plt


def _save(fig: Any, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, metadata={"CreationDate": None, "ModDate": None})


def plot_termsets(vocab_path: Path, study_path: Path, out: Path) -> None:
    """Write report_termsets.pdf: four panels, each a term set of the vocabulary (no data)."""
    import yaml

    from urban_computing.fuzzy.change import ChangeMissed
    from urban_computing.fuzzy.vocabulary import Trapezoid, load_vocabulary

    plt = _style()
    vocab = load_vocabulary(vocab_path)
    raw = yaml.safe_load(vocab_path.read_text(encoding="utf-8"))
    study = yaml.safe_load(study_path.read_text(encoding="utf-8"))
    crisp = study["crisp_baseline"]
    beta = float(study["mining"]["beta"])
    fig, ax = plt.subplots(1, 4, figsize=(7.0, 1.75), gridspec_kw={"wspace": 0.32})

    a = ax[0]
    x = np.linspace(-1, 11, 1201)
    for w, col in DELAY_COLOR.items():
        a.plot(x, vocab.summarizers["arrival_delay_minutes"][w](x), color=col, lw=1.4)
    a.vlines(crisp["punctual_threshold_minutes"], 0, 1, color=MUTED, ls=":", lw=0.9)
    for (w, col), xy in zip(DELAY_COLOR.items(), ((-1.0, 1.06), (1.0, 1.2), (5.6, 1.06),
                                                 (8.6, 1.06)), strict=True):  # fmt: skip
        a.annotate(w.replace("_", " "), xy, color=col, fontsize=5.5)
    a.set_xlabel("arrival delay (min)")
    a.set_title("(a) S: arrival delay", loc="left", pad=11)

    b = ax[1]
    cm = ChangeMissed(width_min=float(raw["change_missed"]["width_minutes"]))
    d = np.linspace(-3, 3, 601)
    b.plot(d, cm(d, np.zeros_like(d)), color=WORD_COLOR["risky"], lw=1.4)
    b.plot(d, (d < 0).astype(float), color=MUTED, lw=0.9, ls="--")
    b.vlines(0, 0, 1, color=MUTED, ls=":", lw=0.9)
    b.annotate("fuzzy", (-2.9, 0.82), color=WORD_COLOR["risky"], fontsize=6)
    b.annotate("crisp", (0.12, 0.88), color=MUTED, fontsize=6)
    b.set_xlabel("$c - T$ (min)")
    b.set_title("(b) S: change missed", loc="left", pad=11)

    c = ax[2]
    q = np.linspace(0, 1, 1001)
    for w, col in Q_COLOR.items():
        c.plot(q, vocab.quantifiers["core"][w](q), color=col, lw=1.4)
    for (w, col), xy in zip(Q_COLOR.items(), ((0.0, 1.06), (0.34, 1.06), (0.86, 1.06)),
                            strict=True):  # fmt: skip
        c.annotate(w.replace("_", " "), xy, color=col, fontsize=5.5)
    c.axhline(beta, color=NAVY, ls="--", lw=0.8)
    c.annotate(r"$\beta$", (0.93, beta + 0.04), color=NAVY, fontsize=6)
    c.set_xlabel("$p$: share of the $R$ that are $S$")
    c.set_title("(c) Q: quantifiers", loc="left", pad=11)

    e = ax[3]
    p = np.linspace(0, 0.5, 1001)
    for w, col in WORD_COLOR.items():
        e.plot(p, Trapezoid(*raw["decision_sets"][w])(p), color=col, lw=1.4)
    for (w, col), xy in zip(WORD_COLOR.items(), ((0.0, 1.06), (0.12, 1.06), (0.42, 1.06)),
                            strict=True):  # fmt: skip
        e.annotate(w.replace("_", " "), xy, color=col, fontsize=5.5)
    for cut in crisp["decision_thresholds"].values():
        e.vlines(float(cut), 0, 1, color=MUTED, ls=":", lw=0.9)
    e.set_xlabel("share of days missed")
    e.set_title("(d) verdict", loc="left", pad=11)

    for axis in ax:
        axis.set_ylim(-0.03, 1.32)
        axis.set_yticks([0, 0.5, 1])
        axis.grid(axis="y", color="#E4E4E4", lw=0.5)
        axis.set_axisbelow(True)
    ax[0].set_ylabel("membership")
    fig.subplots_adjust(left=0.06, right=0.99, bottom=0.25, top=0.86)
    _save(fig, out)
    plt.close(fig)


def h11_rows(results: dict[str, Any]) -> list[tuple[str, float, int]]:
    """(label, share holding, n valid) for all valid sentences and per quantifier (H1.2)."""
    h = (results.get("hypotheses") or {}).get("H12") or {}
    by_q = (h.get("details") or {}).get("by_quantifier") or {}
    rows = []
    for key, label in QUANTIFIERS:
        if key == "all":
            n = sum(int(v["n_valid"]) for v in by_q.values())
            k = sum(int(v["n_hold"]) for v in by_q.values())
            rows.append((label, k / n if n else float("nan"), n))
        elif key in by_q:
            rows.append((label, float(by_q[key]["point"]), int(by_q[key]["n_valid"])))
    return rows


def _differ(rows: list[dict[str, str]], base: str, other: str) -> tuple[int, int, int]:
    """(more cautious, less cautious, compared) of the verdict `other` against `base` (two
    of "train", "crisp", "fuzzy"); rows without one of the two verdicts are left out."""
    cautious = lenient = n = 0
    for r in rows:
        if not r.get(base) or not r.get(other):
            continue
        n += 1
        diff = RANK[r[other]] - RANK[r[base]]
        cautious += diff > 0
        lenient += diff < 0
    return cautious, lenient, n


def srq2_series(patterns: list[dict[str, str]]) -> dict[str, Any]:
    """Verdicts that differ between two rules (STEPS), overall and by spare group, from
    srq2_patterns.csv."""
    out: dict[str, Any] = {"overall": {}, "by_spare": {}}
    spare = np.array([float(r["spare"]) for r in patterns])
    for step in STEPS:
        out["overall"][step] = _differ(patterns, *step)
        out["by_spare"][step] = []
        for label, test in SPARE_GROUPS:
            keep = test(spare)
            kept = [r for r, k in zip(patterns, keep, strict=True) if k]
            c, len_, n = _differ(kept, *step)
            out["by_spare"][step].append((label, (c + len_) / n if n else float("nan"), c, len_, n))
    return out


def plot_results(results: dict[str, Any], patterns: list[dict[str, str]], out: Path) -> None:
    """Write report_results.pdf (three panels: H1.2, H2.1, H2.2)."""
    plt = _style()
    fig, ax = plt.subplots(
        1, 3, figsize=(7.0, 1.95), gridspec_kw={"wspace": 0.5, "width_ratios": [0.95, 1.2, 1.0]}
    )

    a = ax[0]
    rows = h11_rows(results)
    y = np.arange(len(rows))[::-1]
    shares = [s for _, s, _ in rows]
    a.barh(y, [100 * s for s in shares], color="#009E73", height=0.6)
    for yi, (_, s, _n) in zip(y, rows, strict=True):
        a.annotate(f"{100 * s:.0f}%", (100 * s + 2, yi), va="center", fontsize=6, color=INK)
    a.set_yticks(y, [f"{lab}\n(n = {n:,})" for lab, _, n in rows], fontsize=6)
    a.set_xlim(0, 112)
    a.set_xticks([0, 50, 100])
    a.set_xlabel("valid over the whole interval (%)")
    a.set_title("(a) H1.2: sentences that hold", loc="left")

    s = srq2_series(patterns)
    b = ax[1]
    for yi, step in zip((2, 1, 0), STEPS, strict=True):
        c, len_, n = s["overall"][step]
        left = 0.0
        for val, col in ((c, NAVY), (len_, LAV), (n - c - len_, GREY)):
            width = 100 * val / n if n else 0
            b.barh(yi, width, left=left, color=col, height=0.6, edgecolor="white", lw=0.5)
            left += width
        share = 100 * (c + len_) / n if n else 0.0
        text = f"{share:.0f}%" if share >= 10 else f"{share:.1f}%"
        b.annotate(f"{text} differ" if n else "--", (share + 2, yi), va="center", fontsize=6,
                   color=INK)  # fmt: skip
    b.set_yticks([2, 1, 0], [STEP_LABEL[step] for step in STEPS], fontsize=6)
    b.set_xlim(0, 100)
    b.set_ylim(-0.5, 3.35)  # the row above the bars holds the legend
    b.set_xlabel("change patterns (%)")
    b.set_title("(b) verdicts that differ", loc="left")
    from matplotlib.patches import Patch

    b.legend(handles=[Patch(color=NAVY, label="more cautious"),
                      Patch(color=LAV, label="less cautious"),
                      Patch(color=GREY, label="same")],
             fontsize=5.5, frameon=False, loc="upper left", bbox_to_anchor=(-0.02, 1.03),
             ncol=3, handlelength=0.9, columnspacing=1.0, borderaxespad=0.2)  # fmt: skip

    c_ax = ax[2]
    x = np.arange(len(SPARE_GROUPS))
    for off, step, col in ((-0.18, STEPS[0], ORANGE), (0.18, STEPS[1], SKY)):
        vals = [100 * v for _, v, _, _, _ in s["by_spare"][step]]
        c_ax.bar(x + off, vals, width=0.34, color=col,
                 label=STEP_LABEL[step].replace("\n", " "))  # fmt: skip
        for xi, v in zip(x + off, vals, strict=True):
            c_ax.annotate(f"{v:.0f}" if v >= 10 else f"{v:.1f}", (xi, v + 1.5), ha="center",
                          fontsize=5.5, color=INK)  # fmt: skip
    c_ax.set_xticks(x, [lab for lab, _ in SPARE_GROUPS])
    c_ax.set_xlabel("spare $P - T$ (min)")
    c_ax.set_ylabel("differ (%)")
    c_ax.set_ylim(0, 98)  # room for the legend above the tallest label
    c_ax.set_title("(c) by planned spare (H2.2)", loc="left")
    c_ax.legend(fontsize=5.5, frameon=False, loc="upper right", handlelength=1.0)

    for axis in ax:
        axis.grid(axis="x" if axis is not c_ax else "y", color="#E4E4E4", lw=0.5)
        axis.set_axisbelow(True)
    fig.subplots_adjust(left=0.1, right=0.99, bottom=0.22, top=0.87)
    _save(fig, out)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--tables", type=Path, default=TABLES)
    ap.add_argument("--vocab", type=Path, default=VOCAB)
    ap.add_argument("--study", type=Path, default=STUDY)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args(argv)
    plot_termsets(args.vocab, args.study, args.out_dir / "report_termsets.pdf")
    patterns_path = args.tables / "srq2_patterns.csv"
    missing = [str(p) for p in (args.results, patterns_path) if not p.exists()]
    if missing:
        print(f"{', '.join(missing)} missing: run `make eval` first",
              file=sys.stderr)  # fmt: skip
        return 2
    results = json.loads(args.results.read_text(encoding="utf-8"))
    with patterns_path.open(encoding="utf-8", newline="") as f:
        patterns = list(csv.DictReader(f))
    if not h11_rows(results) or not patterns:
        print("H12 details or srq2_patterns are empty", file=sys.stderr)
        return 2
    plot_results(results, patterns, args.out_dir / "report_results.pdf")
    print(f"wrote {args.out_dir / 'report_termsets.pdf'}, {args.out_dir / 'report_results.pdf'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

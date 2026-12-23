#!/usr/bin/env python3
"""Figures of the final report (UC-110): the term sets and the SRQ1 / SRQ2 results.

    make paper-numbers        # runs this after scripts/export_paper_numbers.py
    python3 scripts/plot_report_figures.py --results results/results.json \
        --tables results/tables --out-dir paper/figures

report_termsets.pdf (from config/vocabulary.yaml and config/study.yaml only, no results):
(a) the arrival-delay words S with the official 3-minute rule; (b) "missed" for one change
over c - T (actual change time minus official minimum, D-045); (c) the quantifiers Q with
the validity threshold beta; (d) the decision words over the share of days missed, with the
crisp cut points of the official view.

report_results.pdf (from results.json and results/tables/srq2_change_patterns.csv):
(a) H1.1: share of valid sentences that stay valid over their whole interval, all and by
quantifier, with the number of valid sentences and the support rule's point threshold;
(b) H2.1 on the change rule: verdicts that differ, ours (fuzzy change rule) against the
official punctuality figure (3-minute rule on the arriving train) and against the crisp
change rule, split into more cautious / less cautious; (c) H2.2: the same two shares by the
timetable's spare b = P - T (0-1, 2, 3+ minutes).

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
WORD_COLOR = {"safe": "#009E73", "at_risk": "#E69F00", "risky": "#D55E00"}  # Okabe-Ito
DELAY_COLOR = {"on_time": "#009E73", "slightly_late": "#6B6B6B", "late": "#D55E00",
               "very_late": "#7A0010"}  # fmt: skip
Q_COLOR = {"few": INK, "about_half": NAVY, "most": "#D55E00"}
QUANTIFIERS = (("all", "all valid"), ("few", "few"), ("most", "most"),
               ("about_half", "about half"))  # fmt: skip
SPARE_GROUPS = (("0–1", lambda b: b <= 1), ("2", lambda b: (b > 1) & (b < 3)),
                ("3+", lambda b: b >= 3))  # fmt: skip
RANK = {"safe": 0, "at_risk": 1, "risky": 2}
H11_SUPPORT_POINT = 0.5  # eval/hypotheses.yaml H11 supported_if "point >= 0.5 and ..."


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
    a.axvline(crisp["punctual_threshold_minutes"], color=MUTED, ls=":", lw=0.9)
    for (w, col), xy in zip(DELAY_COLOR.items(), ((-0.8, 1.1), (3.3, 0.82), (5.3, 1.1),
                                                 (8.4, 1.1)), strict=True):  # fmt: skip
        a.annotate(w.replace("_", " "), xy, color=col, fontsize=5.5)
    a.set_xlabel("arrival delay (min)")
    a.set_title("(a) S: arrival delay", loc="left", pad=11)

    b = ax[1]
    cm = ChangeMissed(width_min=float(raw["change_missed"]["width_minutes"]))
    d = np.linspace(-3, 3, 601)
    b.plot(d, cm(d, np.zeros_like(d)), color=WORD_COLOR["risky"], lw=1.4)
    b.plot(d, (d < 0).astype(float), color=MUTED, lw=0.9, ls="--")
    b.axvline(0, color=MUTED, ls=":", lw=0.9)
    b.annotate("fuzzy", (-2.9, 0.82), color=WORD_COLOR["risky"], fontsize=6)
    b.annotate("crisp", (0.15, 0.08), color=MUTED, fontsize=6)
    b.set_xlabel("$c - T$ (min)")
    b.set_title("(b) S: change missed", loc="left", pad=11)

    c = ax[2]
    q = np.linspace(0, 1, 1001)
    for w, col in Q_COLOR.items():
        c.plot(q, vocab.quantifiers["core"][w](q), color=col, lw=1.4)
    for (w, col), xy in zip(Q_COLOR.items(), ((0.0, 1.1), (0.34, 1.1), (0.86, 1.1)),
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
    for (w, col), xy in zip(WORD_COLOR.items(), ((0.0, 1.1), (0.12, 1.1), (0.42, 1.1)),
                            strict=True):  # fmt: skip
        e.annotate(w.replace("_", " "), xy, color=col, fontsize=5.5)
    for cut in crisp["decision_thresholds"].values():
        e.axvline(float(cut), color=MUTED, ls=":", lw=0.9)
    e.set_xlabel("share of days missed")
    e.set_title("(d) verdict", loc="left", pad=11)

    for axis in ax:
        axis.set_ylim(-0.03, 1.22)
        axis.set_yticks([0, 0.5, 1])
        axis.grid(axis="y", color="#E4E4E4", lw=0.5)
        axis.set_axisbelow(True)
    ax[0].set_ylabel("membership")
    fig.subplots_adjust(left=0.06, right=0.99, bottom=0.25, top=0.86)
    _save(fig, out)
    plt.close(fig)


def h11_rows(results: dict[str, Any]) -> list[tuple[str, float, int]]:
    """(label, share holding, n valid) for all valid sentences and per quantifier (H1.1)."""
    h = (results.get("hypotheses") or {}).get("H11") or {}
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


def _differ(rows: list[dict[str, str]], base: str) -> tuple[int, int, int]:
    """(ours more cautious, ours less cautious, compared) of the fuzzy change verdict against
    the column `base` ("train" or "crisp"); rows without a `base` verdict are left out."""
    cautious = lenient = n = 0
    for r in rows:
        if not r.get(base) or not r.get("fuzzy"):
            continue
        n += 1
        diff = RANK[r["fuzzy"]] - RANK[r[base]]
        cautious += diff > 0
        lenient += diff < 0
    return cautious, lenient, n


def srq2_series(patterns: list[dict[str, str]]) -> dict[str, Any]:
    """Shares that differ (fuzzy change rule vs the train view and vs the crisp change rule),
    overall and by spare group, from srq2_change_patterns.csv."""
    out: dict[str, Any] = {"overall": {}, "by_spare": {}}
    for base in ("train", "crisp"):
        out["overall"][base] = _differ(patterns, base)
        spare = np.array([float(r["spare"]) for r in patterns])
        out["by_spare"][base] = []
        for label, test in SPARE_GROUPS:
            keep = test(spare)
            c, len_, n = _differ([r for r, k in zip(patterns, keep, strict=True) if k], base)
            out["by_spare"][base].append((label, (c + len_) / n if n else float("nan"), c, len_, n))
    return out


def plot_results(results: dict[str, Any], patterns: list[dict[str, str]], out: Path) -> None:
    """Write report_results.pdf (three panels: H1.1, H2.1, H2.2)."""
    plt = _style()
    fig, ax = plt.subplots(
        1, 3, figsize=(7.0, 1.95), gridspec_kw={"wspace": 0.5, "width_ratios": [1.0, 1.1, 1.0]}
    )

    a = ax[0]
    rows = h11_rows(results)
    y = np.arange(len(rows))[::-1]
    shares = [s for _, s, _ in rows]
    colors = ["#009E73" if s >= H11_SUPPORT_POINT else "#9A9A9A" for s in shares]
    a.barh(y, [100 * s for s in shares], color=colors, height=0.6)
    for yi, (_, s, _n) in zip(y, rows, strict=True):
        a.annotate(f"{100 * s:.0f}%", (100 * s + 2, yi), va="center", fontsize=6, color=INK)
    a.axvline(100 * H11_SUPPORT_POINT, color=MUTED, ls="--", lw=0.8)
    a.set_yticks(y, [f"{lab}\n(n = {n:,})" for lab, _, n in rows], fontsize=6)
    a.set_xlim(0, 112)
    a.set_xticks([0, 50, 100])
    a.set_xlabel("valid over the whole interval (%)")
    a.set_title("(a) H1.1: sentences that hold", loc="left")

    s = srq2_series(patterns)
    b = ax[1]
    labels = {"train": "vs official\nfigure", "crisp": "vs crisp\nrule"}
    for yi, base in zip((1, 0), ("train", "crisp"), strict=True):
        c, len_, n = s["overall"][base]
        left = 0.0
        for val, col in ((c, NAVY), (len_, LAV), (n - c - len_, GREY)):
            b.barh(yi, 100 * val / n if n else 0, left=left, color=col, height=0.55)
            left += 100 * val / n if n else 0
        share = 100 * (c + len_) / n if n else 0.0
        b.annotate(f"{share:.0f}% differ" if n else "--", (share + 2, yi + 0.36), fontsize=6,
                   color=INK)  # fmt: skip
    b.set_yticks([1, 0], [labels["train"], labels["crisp"]], fontsize=6)
    b.set_xlim(0, 100)
    b.set_ylim(-0.5, 1.7)
    b.set_xlabel("change patterns (%)")
    b.set_title("(b) H2.1: verdicts that differ", loc="left")
    from matplotlib.patches import Patch

    b.legend(handles=[Patch(color=NAVY, label="ours more cautious"),
                      Patch(color=LAV, label="ours less cautious"),
                      Patch(color=GREY, label="same verdict")],
             fontsize=5.5, frameon=False, loc="upper right", bbox_to_anchor=(1.0, 0.72),
             handlelength=1.0)  # fmt: skip

    c_ax = ax[2]
    x = np.arange(len(SPARE_GROUPS))
    for off, base, col in ((-0.18, "train", NAVY), (0.18, "crisp", LAV)):
        vals = [100 * v for _, v, _, _, _ in s["by_spare"][base]]
        c_ax.bar(x + off, vals, width=0.36, color=col,
                 label="vs official figure" if base == "train" else "vs crisp rule")  # fmt: skip
        for xi, v in zip(x + off, vals, strict=True):
            c_ax.annotate(f"{v:.0f}" if v >= 10 else f"{v:.1f}", (xi, v + 1.5), ha="center",
                          fontsize=5.5, color=INK)  # fmt: skip
    c_ax.set_xticks(x, [lab for lab, _ in SPARE_GROUPS])
    c_ax.set_xlabel("spare $P - T$ (min)")
    c_ax.set_ylabel("differ (%)")
    c_ax.set_ylim(0, 85)
    c_ax.set_title("(c) H2.2: by planned spare", loc="left")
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
    patterns_path = args.tables / "srq2_change_patterns.csv"
    missing = [str(p) for p in (args.results, patterns_path) if not p.exists()]
    if missing:
        print(f"{', '.join(missing)} missing: run `make eval` and `make srq2-change` first",
              file=sys.stderr)  # fmt: skip
        return 2
    results = json.loads(args.results.read_text(encoding="utf-8"))
    with patterns_path.open(encoding="utf-8", newline="") as f:
        patterns = list(csv.DictReader(f))
    if not h11_rows(results) or not patterns:
        print("H11 details or srq2_change_patterns are empty", file=sys.stderr)
        return 2
    plot_results(results, patterns, args.out_dir / "report_results.pdf")
    print(f"wrote {args.out_dir / 'report_termsets.pdf'}, {args.out_dir / 'report_results.pdf'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

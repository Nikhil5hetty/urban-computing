#!/usr/bin/env python3
"""H2.1 figure (UC-079): flip rate against the buffer above the official minimum, per hub.

    make paper-numbers        # runs this after scripts/export_paper_numbers.py
    python3 scripts/plot_h21_buffers.py --cells results/tables/srq2_official_cells.csv \
        --out paper/figures/h21_buffer_flips.pdf

Reads results/tables/srq2_official_cells.csv (one row per H2.1 cell). Solid lines: the
official rule (D-033), a cell flips if `flipped`. Dashed lines: the same cells under the
fixed 2-minute rule (`fixed_rule_decision` differs from `crisp_decision`), the optimistic
bound of `srq2_official_sensitivity`. One colour per hub. Exits 2 without the cells table,
so a build that includes the figure fails instead of silently dropping it. The PDF has no
creation date, so the same table gives the same file.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CELLS = ROOT / "results" / "tables" / "srq2_official_cells.csv"
OUT = ROOT / "paper" / "figures" / "h21_buffer_flips.pdf"
HUB_ORDER = ("Zürich HB", "Bern", "Olten")  # config/study.yaml connections.hubs
COLORS = ("#1f6f8b", "#c2571a", "#5b8a3a", "#7a4f9a")


def flip_rates(rows: list[dict[str, str]]) -> dict[str, dict[str, dict[float, float]]]:
    """{hub: {"official": {b: rate}, "fixed_2min": {b: rate}}} from the cells table."""
    counts: dict[tuple[str, str, float], list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        b = float(r["buffer_min"])
        for rule, flipped in (
            ("official", r["flipped"] == "True"),
            ("fixed_2min", r["fixed_rule_decision"] != r["crisp_decision"]),
        ):
            c = counts[(r["hub"], rule, b)]
            c[0] += flipped
            c[1] += 1
    out: dict[str, dict[str, dict[float, float]]] = defaultdict(lambda: defaultdict(dict))
    for (hub, rule, b), (k, n) in sorted(counts.items()):
        out[hub][rule][b] = k / n
    return out


def plot(rates: dict[str, dict[str, dict[float, float]]], out: Path) -> None:
    """Write the figure (PDF, no creation date)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    hubs = [h for h in HUB_ORDER if h in rates] + sorted(h for h in rates if h not in HUB_ORDER)
    fig, ax = plt.subplots(figsize=(6.0, 3.4))
    for i, hub in enumerate(hubs):
        color = COLORS[i % len(COLORS)]
        for rule, style, label in (("official", "-", hub), ("fixed_2min", "--", None)):
            series = rates[hub].get(rule) or {}
            xs = sorted(series)
            ax.plot(xs, [series[x] for x in xs], style, marker="o" if rule == "official" else
                    None, color=color, label=label, linewidth=1.6)  # fmt: skip
    ax.plot([], [], "--", color="0.4", label="fixed 2-min rule (same cells)")
    ax.set_xlabel("buffer $b$ above the official minimum (minutes)")
    ax.set_ylabel("share of cells that flip")
    ax.set_ylim(0, 1)
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--cells", type=Path, default=CELLS)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    if not args.cells.exists():
        print(f"{args.cells} missing: run `make eval` (or `make eval-sample`) first",
              file=sys.stderr)  # fmt: skip
        return 2
    with args.cells.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print(f"{args.cells} has no cells", file=sys.stderr)
        return 2
    plot(flip_rates(rows), args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Cluster graph of an exact-trip change (UC-098): every counted day as a dot at its real
change time, stacked where days bunch up, on the zones of the fuzzy word "missed"; a thin
panel above shows the membership curve with the same days on it. App only.

Input: `planner.detail_view_model(...)["verdict_math"]["cluster"]` (keys in
`planner._cluster`). The figure computes no number: positions are the view model's change
times and memberships; the caption repeats its p_miss and verdict word.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import streamlit as st  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

INK, MUTED, GRID = "#212121", "#5A5A5A", "#E4E4E4"
ZONE = {  # colour (Okabe-Ito), marker, background tint, label
    "kept": ("#009E73", "o", "#E6F4EF", "kept the planned time"),
    "partly": ("#E69F00", "^", "#FCF1DC", "partly lost"),
    "lost": ("#D55E00", "s", "#FBE7DC", "lost"),
}
BIN = 0.25  # minutes: dots closer than this stack
MARGIN = 8.0  # minutes around the planned time shown at most


def x_range(cluster: dict) -> tuple[float, float]:
    """Axis range: all days and the zones, at most MARGIN minutes from the planned time; under
    the change rule (D-045) far enough left to show where 'missed' is fully true."""
    planned, full = cluster["planned"], cluster["full"]
    changes = [p["change"] for p in cluster["points"]] or [planned]
    margin = max(MARGIN, full + 1.0) if cluster.get("rule") == "change" else MARGIN
    lo = max(min(min(changes), planned - full - 1.0, cluster["official"] - 0.5), planned - margin)
    hi = min(max(max(changes), planned + 2.0), planned + MARGIN)
    return float(np.floor(lo)), float(np.ceil(hi))


def stacks(cluster: dict) -> list[tuple[float, int, dict]]:
    """(x shown, stack level 0.., point) per day: days outside the axis sit at its edge;
    days in the same BIN-minute bin stack upwards, in date order."""
    lo, hi = x_range(cluster)
    level: dict[float, int] = {}
    out = []
    for p in cluster["points"]:
        x = min(max(p["change"], lo + BIN / 2), hi - BIN / 2)
        key = round(x / BIN) * BIN
        k = level.get(key, 0)
        level[key] = k + 1
        out.append((x, k, p))
    return out


def figure(cluster: dict) -> Figure:
    """The two-panel figure (the curve from cluster['curve'], the days from 'points')."""
    lo, hi = x_range(cluster)
    placed = stacks(cluster)
    top_level = max([k for _, k, _ in placed], default=0)
    with plt.rc_context({"font.size": 8}):
        return _figure(cluster, lo, hi, placed, top_level)


def _figure(cluster: dict, lo: float, hi: float, placed: list, top_level: int) -> Figure:
    planned, official = cluster["planned"], cluster["official"]
    grace, full = cluster["grace"], cluster["full"]
    fig, (top, bottom) = plt.subplots(
        2, 1, figsize=(7.0, 2.4 + 0.16 * top_level), sharex=True,
        gridspec_kw={"height_ratios": [1, 1.6 + 0.12 * top_level], "hspace": 0.12},
    )  # fmt: skip
    for ax in (top, bottom):
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(colors=MUTED, labelsize=7.5)
    # zones (bottom) and the membership curve with the days on it (top)
    edges = {"lost": (lo, planned - full), "partly": (planned - full, planned - grace),
             "kept": (planned - grace, hi)}  # fmt: skip
    for zone, (a, b) in edges.items():
        if b > a:
            bottom.axvspan(a, b, color=ZONE[zone][2], zorder=0)
            label = (cluster.get("zone_labels") or {}).get(zone, ZONE[zone][3])  # D-045
            bottom.text((a + b) / 2, 1.0, label, transform=bottom.get_xaxis_transform(),
                        ha="center", va="bottom", fontsize=7, color=ZONE[zone][0])  # fmt: skip
    curve = cluster.get("curve") or {}
    if curve:
        xs = planned + np.asarray(curve["slack"], dtype=float)
        top.plot(xs, curve["mu"], color=ZONE["lost"][0], lw=1.4)
    for x, _, p in placed:
        col, marker = ZONE[p["zone"]][0], ZONE[p["zone"]][1]
        top.scatter(x, p["mu"], s=22, color=col, marker=marker, edgecolor="white", lw=0.6,
                    zorder=3)  # fmt: skip
    top.set_ylim(-0.08, 1.12)
    top.set_yticks([0, 1])
    top.set_ylabel("μ missed", color=INK, fontsize=7.5)
    top.grid(axis="y", color=GRID, lw=0.5)
    # the clusters
    top_weight = max([p.get("weight", 1.0) for _, _, p in placed], default=1.0) or 1.0
    for x, k, p in placed:
        col, marker = ZONE[p["zone"]][0], ZONE[p["zone"]][1]
        alpha = 0.25 + 0.75 * p.get("weight", 1.0) / top_weight  # D-040: older days fainter
        bottom.scatter(x, k + 0.5, s=48, color=col, marker=marker, edgecolor="white", lw=0.8,
                       zorder=3, alpha=alpha)  # fmt: skip
    lines = [(planned, "-", f"planned {planned:g} min"),
             (official, "--", f"official minimum {official:g}")]  # fmt: skip
    if official == planned:
        lines = [(planned, "-", f"planned {planned:g} min = official minimum")]
    for value, style, label in lines:
        if lo <= value <= hi:
            for ax in (top, bottom):
                ax.axvline(value, color=INK if style == "-" else MUTED, lw=0.9, ls=style)
            bottom.text(value, top_level + 1.35, f" {label}", fontsize=7, color=INK, va="bottom",
                        ha="left")  # fmt: skip
    bottom.set_ylim(0, top_level + 2.2)
    bottom.set_yticks([])
    bottom.spines["left"].set_visible(False)
    bottom.set_xlim(lo, hi)
    bottom.set_xlabel("real change time (minutes): arrival of the first train → departure of "
                      "the second", color=INK)  # fmt: skip
    for side, days in (("◂", [p for p in cluster["points"] if p["change"] < lo]),
                       ("▸", [p for p in cluster["points"] if p["change"] > hi])):  # fmt: skip
        if days:
            at = ", ".join(f"{p['change']:.0f}" for p in days)
            text = f"{len(days)} day{'s' if len(days) > 1 else ''} at {at} min"
            x, ha = (lo, "left") if side == "◂" else (hi, "right")
            bottom.text(x, top_level + 1.9, f"{side} {text}" if side == "◂" else f"{text} {side}",
                        fontsize=7, color=MUTED, ha=ha)  # fmt: skip
    fig.subplots_adjust(left=0.08, right=0.98, top=0.95, bottom=0.2)
    return fig


def caption(cluster: dict) -> str:
    """'Each dot is one weekday. p_miss = mean membership in "missed" = 0.15 → At risk.'"""
    n = len(cluster["points"])
    unmeasured = int(cluster.get("n_unmeasured") or 0)
    extra = ""
    if unmeasured == 1:
        extra = " 1 more day without a measured change time counts as missed."
    elif unmeasured > 1:
        extra = f" {unmeasured} more days without a measured change time count as missed."
    half_life = cluster.get("half_life_days")
    if half_life:  # D-040
        return (
            f"Each dot is one of the {n} days; fainter dots are older days, which count less "
            f"(weight halves every {half_life:g} days). p_miss = weighted mean membership in "
            f"“missed” = {cluster['value']:.2f} → {cluster['word']}.{extra}"
        )
    return (
        f"Each dot is one of the {n} days. p_miss = mean membership in “missed” = "
        f"{cluster['value']:.2f} → {cluster['word']}.{extra}"
    )


def render(cluster: dict) -> None:
    """Draw the graph and its caption in the current Streamlit container."""
    fig = figure(cluster)
    st.pyplot(fig, width="stretch")
    plt.close(fig)
    st.caption(caption(cluster))

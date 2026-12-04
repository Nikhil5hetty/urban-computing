"""SRQ1 "Is the answer about my trip?": coverage, regional masking and ranking change (UC-050).

All three hypotheses use the summaries mined from ARRIVALS exactly as the UC-023 miner does
(network segment, whole period and each study half; restriction families operator, product,
line, canton, time band and weekday group; Q_c with `mining.qc_tnorm`).

- H1a `share_valid_but_low_coverage`: among restricted summaries of the two halves (pooled;
  the whole-period copies are left out so no summary is counted twice) with truth v ≥ β,
  the share with coverage C < `mining.coverage_threshold`. Wilson 95 % CI. Breakdowns by
  restriction family and by R's share of the segment |R|/n (i_C ≤ |R|/n, so R below r1 of
  the segment always has C = 0) are reported next to it (PM review of #55).
- H1b `n_stable_masking_cases`: a case is a local restriction R (operator, canton = region,
  or line) and a summarizer S whose best valid local quantifier differs from the best valid
  network-wide quantifier for S, in both halves. "Best" = highest truth among quantifiers
  with v ≥ β; ties are broken by the quantifier order few < about_half < most. Each case
  carries a citizen-readable sentence pair (network vs local, first half).
  Cases with a small local sample in either half are flagged and examples prefer larger samples.
- H1c `kendall_tau_top20`: Kendall τ-b on the union of the separate top-20 lists by v and Q_c,
  with average ranks for tied scores and rank 21 for missing entries. See D-030 (proposed)
  and docs/methods.md §7.
  Reported again for restrictions with |R| ≥ r1 of the segment (PM review of #55).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from urban_computing.evaluation.invariants import _i4_tables
from urban_computing.evaluation.registry import Context, Result, Table, experiment, table
from urban_computing.evaluation.segments import (
    PARTITION_FAMILIES,
    RESTRICTION_FAMILIES,
    family_codes,
    segments,
    weekday_group_masks,
)
from urban_computing.evaluation.stats import kendall_tau_perm, wilson_ci
from urban_computing.fuzzy.miner import SummaryRecord, mine, mine_categorical
from urban_computing.fuzzy.vocabulary import load_vocabulary

ATTRIBUTE = "arrival_delay_minutes"
MASKING_FAMILIES = ("operator", "canton", "line")  # "operator, region or line" (H1b)
QUANTIFIER_ORDER = ("few", "about_half", "most")
TOP_K = 20
HALVES = ("first", "second")


@dataclass
class _Mined:
    records: list[SummaryRecord]
    n_complete: dict[str | None, int]  # half -> complete (non-missing) rows of the segment


def _family(record: SummaryRecord) -> str:
    return (record.restriction or "").split("=", 1)[0]


def _mine(ctx: Context) -> _Mined:
    if "srq1_mined" in ctx.cache:
        return ctx.cache["srq1_mined"]
    arrivals, _, _ = _i4_tables(ctx)
    vocab = load_vocabulary(Path(ctx.paths.get("vocabulary", "config/vocabulary.yaml")))
    mining = ctx.config["mining"]
    beta, tnorm = float(mining["beta"]), str(mining["tnorm"])
    records: list[SummaryRecord] = []
    n_complete: dict[str | None, int] = {}
    for segment, half, rows in segments(arrivals):
        values = {ATTRIBUTE: rows["delay_min"].astype("float64").to_numpy()}
        kw = {"segment": segment, "half": half, "mining": mining}
        records += mine(values, weekday_group_masks(rows), vocab, beta, tnorm=tnorm, **kw)
        for family in PARTITION_FAMILIES:
            records += mine_categorical(values, family, family_codes(rows, family), vocab, **kw)
        n_complete[half] = int(rows["delay_min"].notna().sum())
    ctx.cache["srq1_mined"] = _Mined(records, n_complete)
    return ctx.cache["srq1_mined"]


def _settings(ctx: Context) -> tuple[float, float, float]:
    mining = ctx.config["mining"]
    return (
        float(mining["beta"]),
        float(mining["coverage_threshold"]),
        float(mining.get("coverage_r1", 0.02)),
    )


def _share(record: SummaryRecord, mined: _Mined) -> float:
    total = mined.n_complete.get(record.half, 0)
    return record.n / total if total else float("nan")


def _valid_restricted(records, beta: float, halves) -> list[SummaryRecord]:
    return [
        r
        for r in records
        if r.protoform == "restricted"
        and r.half in halves
        and r.truth is not None
        and np.isfinite(r.truth)
        and r.truth >= beta
    ]


def _proportion(low: list[SummaryRecord], valid: list[SummaryRecord]) -> dict:
    n, k = len(valid), len(low)
    point, ci_low, ci_high = wilson_ci(k, n) if n else (None, None, None)
    return {"n_valid": n, "n_low_coverage": k, "point": point, "ci_low": ci_low, "ci_high": ci_high}


@experiment("H1a")
def h1a(ctx: Context) -> Result:
    """Share of valid restricted summaries (v ≥ β, halves pooled) with C below the threshold.

    Returns the proportion with a Wilson 95 % CI, plus breakdowns by restriction family and
    by |R|/n below or at least r1 (proportions, unitless).
    """
    mined = _mine(ctx)
    beta, c_min, r1 = _settings(ctx)
    valid = _valid_restricted(mined.records, beta, HALVES)
    low = [r for r in valid if r.coverage is None or r.coverage < c_min]
    overall = _proportion(low, valid)

    by_family = {}
    for family in RESTRICTION_FAMILIES:
        v = [r for r in valid if _family(r) == family]
        by_family[family] = _proportion([r for r in low if _family(r) == family], v)
    is_small = {id(r): _share(r, mined) < r1 for r in valid}
    small = [r for r in valid if is_small[id(r)]]
    large = [r for r in valid if not is_small[id(r)]]
    by_size = {
        "below_r1": _proportion([r for r in low if is_small[id(r)]], small),
        "at_least_r1": _proportion([r for r in low if not is_small[id(r)]], large),
    }
    details = {
        "beta": beta,
        "coverage_threshold": c_min,
        "r1": r1,
        "restriction_families": list(RESTRICTION_FAMILIES),
        "n_valid": overall["n_valid"],
        "n_low_coverage": overall["n_low_coverage"],
        "n_low_coverage_from_small_r": sum(1 for r in low if is_small[id(r)]),
        "by_family": by_family,
        "by_r_share": by_size,
        "n_small_n_valid": sum(r.small_n for r in valid),
    }
    return Result(
        point=overall["point"],
        ci_low=overall["ci_low"],
        ci_high=overall["ci_high"],
        details=details,
    )


def _best(records: list[SummaryRecord], beta: float) -> SummaryRecord | None:
    valid = [r for r in records if r.truth is not None and np.isfinite(r.truth) and r.truth >= beta]
    if not valid:
        return None
    rank = {q: i for i, q in enumerate(QUANTIFIER_ORDER)}
    return max(valid, key=lambda r: (r.truth, rank.get(r.quantifier, -1)))


def _masking_cases(ctx: Context) -> list[dict]:
    if "srq1_masking" in ctx.cache:
        return ctx.cache["srq1_masking"]
    mined = _mine(ctx)
    beta = _settings(ctx)[0]
    network: dict[tuple, list] = defaultdict(list)
    local: dict[tuple, list] = defaultdict(list)
    for r in mined.records:
        if r.half not in HALVES:
            continue
        if r.protoform == "simple":
            network[(r.half, r.summarizer)].append(r)
        elif _family(r) in MASKING_FAMILIES:
            local[(r.half, r.restriction, r.summarizer)].append(r)

    per_half: dict[tuple, dict] = {}
    for (half, restriction, summarizer), recs in local.items():
        loc, net = _best(recs, beta), _best(network[(half, summarizer)], beta)
        if loc is not None and net is not None and loc.quantifier != net.quantifier:
            per_half[(half, restriction, summarizer)] = {"local": loc, "network": net}

    cases = []
    for (half, restriction, summarizer), pair in sorted(per_half.items(), key=lambda x: x[0][1:]):
        if half != HALVES[0] or (HALVES[1], restriction, summarizer) not in per_half:
            continue
        second = per_half[(HALVES[1], restriction, summarizer)]
        cases.append(
            {
                "restriction": restriction,
                "family": restriction.split("=", 1)[0],
                "summarizer": summarizer,
                "network_quantifier_first": pair["network"].quantifier,
                "local_quantifier_first": pair["local"].quantifier,
                "network_quantifier_second": second["network"].quantifier,
                "local_quantifier_second": second["local"].quantifier,
                "network_sentence": pair["network"].sentence,
                "network_truth": round(pair["network"].truth, 4),
                "local_sentence": pair["local"].sentence,
                "local_truth": round(pair["local"].truth, 4),
                "local_n": pair["local"].n,
                "local_small_n": pair["local"].small_n or second["local"].small_n,
            }
        )
    ctx.cache["srq1_masking"] = cases
    return cases


@experiment("H1b")
def h1b(ctx: Context) -> Result:
    """Count stable masking cases and report up to ten sentence pairs, prioritising larger n."""
    cases = _masking_cases(ctx)
    families = defaultdict(int)
    for case in cases:
        families[case["family"]] += 1
    examples = sorted(
        cases,
        key=lambda case: (
            case["local_small_n"],
            -case["local_n"],
            case["restriction"],
            case["summarizer"],
        ),
    )
    details = {
        "masking_families": list(MASKING_FAMILIES),
        "by_family": dict(families),
        "n_cases_not_small_n": sum(not case["local_small_n"] for case in cases),
        "examples": examples[:10],
    }
    return Result(value=float(len(cases)), details=details)


def _identity(record: SummaryRecord) -> tuple[str, str, str, str]:
    return record.segment, record.restriction or "", record.summarizer, record.quantifier


def _tau(records: list[SummaryRecord], ctx: Context) -> dict:
    usable = [r for r in records if r.quality is not None and np.isfinite(r.quality)]
    by_truth = sorted(usable, key=lambda r: (-r.truth, _identity(r)))[:TOP_K]
    by_quality = sorted(usable, key=lambda r: (-r.quality, _identity(r)))[:TOP_K]
    truth_ranks = dict(
        zip(map(_identity, by_truth), rankdata([-r.truth for r in by_truth]), strict=True)
    )
    quality_ranks = dict(
        zip(map(_identity, by_quality), rankdata([-r.quality for r in by_quality]), strict=True)
    )
    union = sorted(truth_ranks.keys() | quality_ranks.keys())
    cutoff_truth = by_truth[-1].truth if len(by_truth) == TOP_K else None
    cutoff_quality = by_quality[-1].quality if len(by_quality) == TOP_K else None

    def rows(ranked: list[SummaryRecord]) -> list[dict]:
        return [
            {"sentence": r.sentence, "truth": r.truth, "quality": r.quality, "n": r.n}
            for r in ranked
        ]

    out = {
        "n": len(by_truth),
        "n_union": len(union),
        "n_overlap": len(truth_ranks.keys() & quality_ranks.keys()),
        "cutoff_truth": cutoff_truth,
        "n_tied_at_cutoff_truth": sum(r.truth == cutoff_truth for r in usable),
        "cutoff_quality": cutoff_quality,
        "n_tied_at_cutoff_quality": sum(r.quality == cutoff_quality for r in usable),
        "top20": rows(by_truth),
        "top20_quality": rows(by_quality),
    }
    if len(union) < 2:
        return {**out, "tau": None, "p": None}
    truth = [truth_ranks.get(key, TOP_K + 1) for key in union]
    quality = [quality_ranks.get(key, TOP_K + 1) for key in union]
    n_perm = int(ctx.config["evaluation"].get("bootstrap_resamples", 2000))
    tau, p = kendall_tau_perm(truth, quality, n_perm=n_perm, seed=ctx.seed)
    if not np.isfinite(tau):
        return {**out, "tau": None, "p": None}
    return {**out, "tau": tau, "p": p}


@experiment("H1c")
def h1c(ctx: Context) -> Result:
    """Compare the whole-period top-20 lists by v and Q_c using rank τ-b and a permutation p.

    Also reported for restrictions with |R| ≥ r1 of the segment (`details.large_r`).
    """
    mined = _mine(ctx)
    r1 = _settings(ctx)[2]
    restricted = [
        r
        for r in mined.records
        if r.protoform == "restricted"
        and r.half is None
        and r.truth is not None
        and np.isfinite(r.truth)
    ]
    main = _tau(restricted, ctx)
    large = _tau([r for r in restricted if _share(r, mined) >= r1], ctx)
    details = {
        "n_top": main["n"],
        "n_union": main["n_union"],
        "n_overlap": main["n_overlap"],
        "cutoff_truth": main["cutoff_truth"],
        "n_tied_at_cutoff_truth": main["n_tied_at_cutoff_truth"],
        "cutoff_quality": main["cutoff_quality"],
        "n_tied_at_cutoff_quality": main["n_tied_at_cutoff_quality"],
        "large_r": large,
        "top20": main["top20"],
        "top20_quality": main["top20_quality"],
    }
    return Result(point=main["tau"], p=main["p"], details=details)


@table("srq1_masking_cases")
def masking_table(ctx: Context) -> Table:
    """All stable masking cases (H1b) with both halves' quantifiers and the sentence pair."""
    return Table("srq1_masking_cases", _masking_cases(ctx))


@table("srq1_coverage_breakdown")
def coverage_table(ctx: Context) -> Table:
    """H1a by restriction family and by |R|/n (below / at least r1), one row per group."""
    result = h1a(ctx)
    rows = [
        {
            "group": "all",
            **{k: result.details[k] for k in ("n_valid", "n_low_coverage")},
            "point": result.point,
            "ci_low": result.ci_low,
            "ci_high": result.ci_high,
        }
    ]
    for family, stats in result.details["by_family"].items():
        rows.append({"group": f"family={family}", **stats})
    for size, stats in result.details["by_r_share"].items():
        rows.append({"group": f"r_share={size}", **stats})
    if "results_dir" in ctx.paths:
        _coverage_figure(rows, Path(ctx.paths["results_dir"]) / "figures" / "srq1_coverage.png")
    return Table("srq1_coverage_breakdown", rows)


def _coverage_figure(rows: list[dict], path: Path) -> None:
    """Bar chart: share of valid restricted summaries with low coverage, per group."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    shown = [r for r in rows if r["group"] != "all" and r.get("n_valid")]
    if not shown:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    labels = [r["group"].split("=", 1)[1].replace("_", " ") for r in shown]
    ax.bar(labels, [r["point"] for r in shown], color="#4a6fa5")
    ax.set_ylim(0, 1)
    ax.set_ylabel("share with C below threshold")
    ax.set_title("Valid restricted summaries with low coverage (H1a)")
    ax.tick_params(axis="x", labelrotation=30)
    fig.tight_layout()
    fig.savefig(path, dpi=150, metadata={"Software": None})
    plt.close(fig)

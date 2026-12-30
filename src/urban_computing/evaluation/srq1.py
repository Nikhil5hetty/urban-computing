"""SRQ1 "Is the answer about my trip?", H1.1: network-wide sentences mask local lines.

Summaries are mined from ARRIVALS as the miner does (network segment, each study half;
restriction families operator, product, line, canton, time band and weekday group).

H1.1 `n_stable_masking_cases`: a case is a local restriction R (operator, canton or line)
and a summarizer S whose best valid local quantifier differs from the best valid
network-wide quantifier for S, in both halves. "Best" = highest truth among quantifiers
with v >= beta; ties go to the order few < about_half < most. `n_compared` is the
denominator: the (R, S) pairs with a valid local and a valid network sentence in both
halves. Each case carries the network and the local sentence (first half).

Descriptive, tables only: `srq1_masking_bound` counts what the comparison leaves out (pairs
with data in both halves but without a valid local sentence in one of them) and
`srq1_masking_dropped` lists these pairs. Truth of `most` rises with the share, so a truth
below beta means the share lies below the valid range of `most`: for a word the network
sentence gives `most` of, such a line fails the network sentence even if no other quantifier
is valid for it. `srq1_masking_punctuality` gives the official punctuality (arrivals less than
3 min late) of the restrictions with a case and of the network.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from urban_computing.evaluation.inputs import study_tables
from urban_computing.evaluation.registry import Context, Result, Table, experiment, table
from urban_computing.evaluation.segments import (
    FAMILY_COLUMN,
    PARTITION_FAMILIES,
    family_codes,
    segments,
    weekday_group_masks,
)
from urban_computing.fuzzy.miner import SummaryRecord, mine, mine_categorical
from urban_computing.fuzzy.vocabulary import load_vocabulary

ATTRIBUTE = "arrival_delay_minutes"
MASKING_FAMILIES = ("operator", "canton", "line")  # "operator, region or line"
QUANTIFIER_ORDER = ("few", "about_half", "most")
HALVES = ("first", "second")


@dataclass
class _Mined:
    records: list[SummaryRecord]


def _family(record: SummaryRecord) -> str:
    return (record.restriction or "").split("=", 1)[0]


def _mine(ctx: Context) -> _Mined:
    if "srq1_mined" in ctx.cache:
        return ctx.cache["srq1_mined"]
    arrivals, _, _ = study_tables(ctx)
    vocab = load_vocabulary(Path(ctx.paths.get("vocabulary", "config/vocabulary.yaml")))
    mining = ctx.config["mining"]
    beta, tnorm = float(mining["beta"]), str(mining["tnorm"])
    records: list[SummaryRecord] = []
    for segment, half, rows in segments(arrivals):
        if half not in HALVES:
            continue
        values = {ATTRIBUTE: rows["delay_min"].astype("float64").to_numpy()}
        kw = {"segment": segment, "half": half, "mining": mining}
        records += mine(values, weekday_group_masks(rows), vocab, beta, tnorm=tnorm, **kw)
        for family in PARTITION_FAMILIES:
            records += mine_categorical(values, family, family_codes(rows, family), vocab, **kw)
    ctx.cache["srq1_mined"] = _Mined(records)
    return ctx.cache["srq1_mined"]


def _beta(ctx: Context) -> float:
    return float(ctx.config["mining"]["beta"])


def _best(records: list[SummaryRecord], beta: float) -> SummaryRecord | None:
    valid = [r for r in records if r.truth is not None and np.isfinite(r.truth) and r.truth >= beta]
    if not valid:
        return None
    rank = {q: i for i, q in enumerate(QUANTIFIER_ORDER)}
    return max(valid, key=lambda r: (r.truth, rank.get(r.quantifier, -1)))


def _masking(ctx: Context) -> tuple[list[dict], int]:
    """(stable masking cases, number of (R, S) pairs compared in both halves)."""
    if "srq1_masking" in ctx.cache:
        return ctx.cache["srq1_masking"]
    beta = _beta(ctx)
    network: dict[tuple, list] = defaultdict(list)
    local: dict[tuple, list] = defaultdict(list)
    for r in _mine(ctx).records:
        if r.protoform == "simple":
            network[(r.half, r.summarizer)].append(r)
        elif _family(r) in MASKING_FAMILIES:
            local[(r.half, r.restriction, r.summarizer)].append(r)

    pairs: dict[tuple, dict] = {}
    for (half, restriction, summarizer), recs in local.items():
        loc, net = _best(recs, beta), _best(network[(half, summarizer)], beta)
        if loc is not None and net is not None:
            pairs[(half, restriction, summarizer)] = {"local": loc, "network": net}

    cases, n_compared = [], 0
    for (half, restriction, summarizer), first in sorted(pairs.items(), key=lambda x: x[0][1:]):
        second = pairs.get((HALVES[1], restriction, summarizer))
        if half != HALVES[0] or second is None:
            continue
        n_compared += 1
        if any(p["local"].quantifier == p["network"].quantifier for p in (first, second)):
            continue  # differs in one half only: not stable
        cases.append(
            {
                "restriction": restriction,
                "family": restriction.split("=", 1)[0],
                "summarizer": summarizer,
                "network_quantifier_first": first["network"].quantifier,
                "local_quantifier_first": first["local"].quantifier,
                "network_quantifier_second": second["network"].quantifier,
                "local_quantifier_second": second["local"].quantifier,
                "network_sentence": first["network"].sentence,
                "network_truth": round(first["network"].truth, 4),
                "local_sentence": first["local"].sentence,
                "local_truth": round(first["local"].truth, 4),
                "local_n": first["local"].n,
                "local_small_n": first["local"].small_n or second["local"].small_n,
            }
        )
    ctx.cache["srq1_masking"] = (cases, n_compared)
    return ctx.cache["srq1_masking"]


def masking_bound(records: list[SummaryRecord], beta: float) -> tuple[list[dict], list[dict]]:
    """(counts per summarizer, dropped pairs) over the local restrictions of H1.1.

    A pair (R, S) has data if its truths are finite in both halves. It is dropped if one of
    the halves has no valid local (or network) quantifier. `below_most` = the truth of `most`
    is below beta in both halves; for a dropped pair it is not a case of H1.1."""
    truth: dict[tuple, dict[str, SummaryRecord]] = defaultdict(dict)
    network: dict[tuple, list[SummaryRecord]] = defaultdict(list)
    for r in records:
        if r.protoform == "simple":
            network[(r.half, r.summarizer)].append(r)
        elif _family(r) in MASKING_FAMILIES and r.truth is not None and np.isfinite(r.truth):
            truth[(r.restriction, r.summarizer, r.half)][r.quantifier] = r
    pairs = sorted({k[:2] for k in truth if all((*k[:2], h) in truth for h in HALVES)})
    dropped, counts = [], {}
    for restriction, summarizer in pairs:
        local = [truth[(restriction, summarizer, h)] for h in HALVES]
        best = [_best(list(x.values()), beta) for x in local]
        net = [_best(network[(h, summarizer)], beta) for h in HALVES]
        below = all(x["most"].truth < beta for x in local)
        c = counts.setdefault(summarizer, {"n_pairs": 0, "n_dropped": 0, "n_dropped_below_most": 0})
        c["n_pairs"] += 1
        if None not in best and None not in net:
            continue
        c["n_dropped"] += 1
        c["n_dropped_below_most"] += below
        row = {"restriction": restriction, "family": restriction.split("=", 1)[0],
               "summarizer": summarizer, "below_most": below}  # fmt: skip
        for h, x, b in zip(HALVES, local, best, strict=True):
            row[f"local_quantifier_{h}"] = b.quantifier if b else None
            row[f"truth_most_{h}"] = round(x["most"].truth, 4)
            row[f"n_{h}"] = x["most"].n
        dropped.append(row)
    rows = [{"summarizer": s, **c} for s, c in sorted(counts.items())]
    total = {k: sum(c[k] for c in counts.values()) for k in
             ("n_pairs", "n_dropped", "n_dropped_below_most")}  # fmt: skip
    return [{"summarizer": "all", **total}, *rows], dropped


@experiment("H11")
def h11(ctx: Context) -> Result:
    """H1.1: number of stable masking cases (value), with the denominator and examples."""
    cases, n_compared = _masking(ctx)
    families: dict[str, int] = defaultdict(int)
    for case in cases:
        families[case["family"]] += 1
    examples = sorted(
        cases,
        key=lambda c: (c["local_small_n"], -c["local_n"], c["restriction"], c["summarizer"]),
    )
    details = {
        "masking_families": list(MASKING_FAMILIES),
        "n_compared": n_compared,
        "by_family": dict(families),
        "n_cases_not_small_n": sum(not c["local_small_n"] for c in cases),
        "examples": examples[:10],
    }
    return Result(value=float(len(cases)), details=details)


@table("srq1_masking_cases")
def masking_table(ctx: Context) -> Table:
    """All stable masking cases (H1.1) with both halves' quantifiers and the sentence pair."""
    return Table("srq1_masking_cases", _masking(ctx)[0])


@table("srq1_masking_bound")
def masking_bound_table(ctx: Context) -> Table:
    """Pairs with data in both halves, dropped pairs, and dropped pairs below `most`."""
    return Table("srq1_masking_bound", masking_bound(_mine(ctx).records, _beta(ctx))[0])


@table("srq1_masking_dropped")
def masking_dropped_table(ctx: Context) -> Table:
    """The pairs that H1.1 cannot compare (no valid quantifier in one of the halves)."""
    return Table("srq1_masking_dropped", masking_bound(_mine(ctx).records, _beta(ctx))[1])


@table("srq1_masking_punctuality")
def masking_punctuality_table(ctx: Context) -> Table:
    """Official punctuality of the network and of each restriction with a masking case."""
    arrivals, _, _ = study_tables(ctx)
    limit = float(ctx.config["crisp_baseline"]["punctual_threshold_minutes"])
    delay = arrivals["delay_min"].astype("float64")
    measured = delay.notna().to_numpy()
    punctual = (delay < limit).to_numpy()
    rows = []

    def add(name: str, sel: np.ndarray) -> None:
        n = int((sel & measured).sum())
        k = int((sel & measured & punctual).sum())
        rows.append({"restriction": name, "n": n, "n_punctual": k,
                     "share_punctual": k / n if n else None})  # fmt: skip

    add("network", np.ones(len(arrivals), dtype=bool))
    for family, value in sorted({tuple(c["restriction"].split("=", 1)) for c in _masking(ctx)[0]}):
        column = arrivals[FAMILY_COLUMN.get(family, family)].astype("string").str.strip()
        add(f"{family}={value}", (column == value).fillna(False).to_numpy(dtype=bool))
    return Table("srq1_masking_punctuality", rows)

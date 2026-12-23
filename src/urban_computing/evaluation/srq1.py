"""SRQ1 "Is the answer about my trip?", H1.1: network-wide sentences mask local lines.

Summaries are mined from ARRIVALS as the miner does (network segment, each study half;
restriction families operator, product, line, canton, time band and weekday group).

H1.1 `n_stable_masking_cases`: a case is a local restriction R (operator, canton or line)
and a summarizer S whose best valid local quantifier differs from the best valid
network-wide quantifier for S, in both halves. "Best" = highest truth among quantifiers
with v >= beta; ties go to the order few < about_half < most. `n_compared` is the
denominator: the (R, S) pairs with a valid local and a valid network sentence in both
halves. Each case carries the network and the local sentence (first half).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from urban_computing.evaluation.inputs import study_tables
from urban_computing.evaluation.registry import Context, Result, Table, experiment, table
from urban_computing.evaluation.segments import (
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

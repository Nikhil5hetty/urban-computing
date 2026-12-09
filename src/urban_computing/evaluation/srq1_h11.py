"""SRQ1 revision H1.1 (id `H11`; UC-075, D-032, docs/methods.md §4.1): citizen-relative quality.

Post-hoc hypothesis, added next to the pre-registered H1a–H1c (unchanged). H1a measures
Hudec coverage against the whole network, so every restriction below (r1 + r2)/2 of all
network arrivals fails C ≥ 0.5 whatever the data. H11 asks SRQ1's question for the
passenger's own line:

- Segments: one per line and study half; line key (operator_abbr, product, line), because a
  bare label such as "S1" is reused by different networks. Rows: measured arrivals of the
  half with a complete delay (NaN dropped row-wise, methods §2) and a complete key.
- Summaries per segment: simple "Q of the <line> arrivals are S" (C = 1, hudec2018 p. 987)
  and restricted with R ∈ the 6 time bands and the 4 weekday groups (crisp masks, no
  combinations); attribute `arrival_delay_minutes`, `core` quantifiers.
- Evidence: interval of the fuzzy proportion over train-run clusters
  (`mining.evidence_cluster`, default operating_day × journey_id), CR1 with Student t
  (`mining.evidence_interval: cr1_t`, D-032 revision R2, with the Clopper–Pearson
  zero-variation guard); passes if G ≥ 2 and v_low ≥ β (`fuzzy.evidence`).
- A valid summary (v ≥ β) holds if evidence passes (D-032 revision of 9 Dec 2026).
- The registered Batch E rule (hull of CR1 and Wilson with G trials, `wilson_hull`) is
  computed in the same pass and reported as `details.registered_wilson_hull` (R2).
- Table `srq1_h11_interval_diagnostic` (descriptive, no verdict): share holding for train-run
  and day clusters under four intervals (wilson_hull, cr1_z, cr1_t, wilson), by quantifier,
  the G distribution, the binding side of the hull and the zero-variation guard count.
- Hudec coverage within the segment, i_C = |{i ∈ R : μ_S > 0}| / n_segment, C = f(i_C) with
  the unchanged r1, r2, is reported (`coverage_ok` = C ≥ `coverage_threshold`) but is not a
  gate: restricted "few" summaries fail it by construction, and the passenger chooses R by
  asking the question.
- Vocabulary gap: per (segment, R, word) with a complete row, whether no core quantifier
  reaches β.

Metric `share_valid_local_that_hold` = holding / valid summaries over line segments, halves
pooled, simple and restricted together, with a percentile cluster bootstrap CI over line
keys (a resampled line brings both halves). Truth, coverage and evidence are computed in
O(rows) per restriction with `np.bincount` (as `fuzzy.miner.mine_categorical` does) and
are cross-checked against `truth_restricted`, `quality.coverage` and `evidence_interval`
in tests/test_srq1_h11.py. The runtime goes to `srq1_h11_runtime.csv`, not results.json,
so results.json stays byte-identical across runs (AGENTS §4.6).
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from urban_computing.evaluation.invariants import _i4_tables
from urban_computing.evaluation.registry import Context, Result, Table, experiment, table
from urban_computing.evaluation.segments import weekday_group_masks
from urban_computing.fuzzy.evidence import (
    DEFAULT_INTERVAL,
    INTERVALS,
    interval_from_sums,
    lowest_truth,
    select_interval,
)
from urban_computing.fuzzy.miner import render_sentence
from urban_computing.fuzzy.quality import DEFAULT_COVERAGE, coverage_from_ratio
from urban_computing.fuzzy.vocabulary import load_vocabulary

LOG = logging.getLogger(__name__)

ATTRIBUTE = "arrival_delay_minutes"
HALVES = ("first", "second")
DEFAULT_CLUSTER = ("operating_day", "journey_id")  # one train run (D-032)
REGISTERED_INTERVAL = "wilson_hull"  # the Batch E rule, reported next to cr1_t (D-032 R2)
DIAGNOSTIC_CLUSTERINGS = {"train_runs": DEFAULT_CLUSTER, "days": ("operating_day",)}
DIAGNOSTIC_INTERVALS = ("wilson_hull", "cr1_z", "cr1_t", "wilson")  # variants (a)-(d)
BINDING = ("wilson", "cr1", "tie", "g_lt_2")  # binding side of a failing wilson_hull summary
SEGMENT_FAMILIES: dict[str, tuple[str, ...]] = {
    "line": ("operator_abbr", "product", "line"),  # primary (the passenger's own line)
    "operator": ("operator_abbr",),  # secondary
    "canton": ("canton",),  # secondary
}
PRIMARY = "line"
QUANTIFIER_ORDER = ("few", "about_half", "most")
N_EXAMPLES = 10
FAIL_REASONS = ("evidence",)  # "" = holds


@dataclass(frozen=True)
class _Settings:
    beta: float
    c_min: float
    r1: float
    r2: float
    level: float
    n_boot: int
    alpha: float
    cluster: tuple[str, ...]
    interval: str

    @property
    def structural_share(self) -> float:
        """|R| / n_segment below which C < c_min whatever the data: (r1 + r2) / 2 for
        c_min = 0.5 (C(i_C) = 0.5 exactly at the midpoint, hudec2018 Eq. (A.4))."""
        return (self.r1 + self.r2) / 2.0


def _settings(ctx: Context) -> _Settings:
    mining, evaluation = ctx.config["mining"], ctx.config["evaluation"]
    return _Settings(
        beta=float(mining["beta"]),
        c_min=float(mining["coverage_threshold"]),
        r1=float(mining.get("coverage_r1", DEFAULT_COVERAGE["coverage_r1"])),
        r2=float(mining.get("coverage_r2", DEFAULT_COVERAGE["coverage_r2"])),
        level=float(mining.get("evidence_ci_level", 0.95)),
        n_boot=int(evaluation.get("bootstrap_resamples", 2000)),
        alpha=float(evaluation.get("alpha", 0.05)),
        cluster=tuple(mining.get("evidence_cluster") or DEFAULT_CLUSTER),
        interval=_interval(mining.get("evidence_interval", DEFAULT_INTERVAL)),
    )


def _interval(name: str) -> str:
    if name not in INTERVALS:
        raise ValueError(f"mining.evidence_interval must be one of {INTERVALS}, got {name!r}")
    return name


def _clean(col: pd.Series) -> pd.Series:
    """Strip strings; blank or missing -> NA."""
    s = col.astype("string").str.strip()
    return s.mask(s == "")


def _restrictions(rows: pd.DataFrame, ctx: Context) -> list[tuple[str | None, str, np.ndarray]]:
    """(label, family, boolean mask): no restriction, the time bands, the weekday groups."""
    out: list[tuple[str | None, str, np.ndarray]] = [(None, "none", np.ones(len(rows), bool))]
    bands = _clean(rows["time_band"]).to_numpy(dtype=object, na_value=None)
    for band in ctx.config["time_bands"]:
        out.append((f"time_band={band}", "time_band", bands == band))
    for label, mask in weekday_group_masks(rows).items():
        out.append((label, "weekday_group", mask > 0))
    return out


def _key_text(values: tuple) -> str:
    return "/".join(str(v) for v in values)


def _sentence(family: str, key: tuple, q: str, word: str, restriction: str | None) -> str:
    if family == "line":
        parts = [f"operator={key[0]}", f"line={key[2]}"]
    else:
        parts = [f"{family}={key[0]}"]
    if restriction:
        parts.append(restriction)
    return render_sentence(q, f"{ATTRIBUTE}:{word}", "&".join(parts))


def _summaries(ctx: Context, family: str, cluster: tuple[str, ...] | None = None) -> dict[str, Any]:
    """All valid summaries of one segment family (evidence, coverage, holds) and the
    vocabulary-gap counts per (segment, R, word).

    `cluster` overrides `mining.evidence_cluster` (the interval diagnostic). Each row also
    carries, under `_holds`, whether it holds under every interval of `INTERVALS`, and under
    `_binding` the binding side of a failing `wilson_hull` summary (`BINDING`, else "").
    """
    st = _settings(ctx)
    cluster = tuple(cluster or st.cluster)
    cache_key = f"srq1_h11:{family}:{'+'.join(cluster)}"
    if cache_key in ctx.cache:
        return ctx.cache[cache_key]
    started = time.perf_counter()
    vocab = load_vocabulary(Path(ctx.paths.get("vocabulary", "config/vocabulary.yaml")))
    words = vocab.summarizers[ATTRIBUTE]
    quants = {q: vocab.quantifiers["core"][q] for q in vocab.quantifiers["core"]}
    key_cols = SEGMENT_FAMILIES[family]

    arrivals, _, _ = _i4_tables(ctx)
    rows = arrivals.loc[arrivals["half"].isin(HALVES)].reset_index(drop=True)
    keys = pd.DataFrame({c: _clean(rows[c]) for c in key_cols})
    has_key = keys.notna().all(axis=1).to_numpy()
    complete = rows["delay_min"].notna().to_numpy()
    n_without_key = int((complete & ~has_key).sum())
    rows, keys = rows.loc[has_key].reset_index(drop=True), keys.loc[has_key].reset_index(drop=True)
    complete = rows["delay_min"].notna().to_numpy()

    seg_frame = pd.concat([rows["half"].astype(str), keys], axis=1)
    seg_code = seg_frame.groupby(list(seg_frame.columns), sort=True).ngroup().to_numpy()
    seg_index = seg_frame.assign(_code=seg_code).drop_duplicates("_code").sort_values("_code")
    seg_half = seg_index["half"].tolist()
    seg_key = [tuple(r) for r in seg_index[list(key_cols)].itertuples(index=False, name=None)]
    n_seg = len(seg_key)
    cl_code = rows.groupby(list(cluster), sort=True, dropna=False).ngroup().to_numpy()
    n_cl = int(cl_code.max()) + 1 if cl_code.size else 1

    delays = rows["delay_min"].to_numpy(dtype=np.float64)
    mu = {w: fn(delays) for w, fn in words.items()}
    n_segment = np.bincount(seg_code[complete], minlength=n_seg).astype(np.float64)

    out_rows: list[dict[str, Any]] = []
    gap_by_word = dict.fromkeys(words, 0)
    n_cells = 0
    for label, r_family, mask in _restrictions(rows, ctx):
        sel = mask & complete
        seg, cl = seg_code[sel], cl_code[sel]
        pair_code = seg.astype(np.int64) * n_cl + cl
        pairs, pair_inv = np.unique(pair_code, return_inverse=True)
        pair_inv = pair_inv.ravel()
        pair_seg = (pairs // n_cl).astype(np.int64)
        n_g = np.bincount(pair_inv, minlength=pairs.size).astype(np.float64)
        n_r = np.bincount(seg, minlength=n_seg).astype(np.float64)
        n_clusters = np.bincount(pair_seg, minlength=n_seg).astype(np.float64)
        sum_ng2 = np.bincount(pair_seg, weights=n_g * n_g, minlength=n_seg)
        r_share = np.divide(n_r, n_segment, out=np.full(n_seg, np.nan), where=n_segment > 0)
        for word, mu_w in mu.items():
            m = mu_w[sel]
            s_g = np.bincount(pair_inv, weights=m, minlength=pairs.size)
            total = np.bincount(seg, weights=m, minlength=n_seg)
            support = np.bincount(seg, weights=(m > 0).astype(np.float64), minlength=n_seg)
            ci = interval_from_sums(
                n_r, total, n_clusters,
                np.bincount(pair_seg, weights=s_g * s_g, minlength=n_seg),
                np.bincount(pair_seg, weights=n_g * s_g, minlength=n_seg),
                sum_ng2, st.level, st.interval,
            )  # fmt: skip
            bounds = {m: select_interval(ci, m) for m in INTERVALS}
            hull_lo, hull_hi = bounds["wilson_hull"]
            cr1 = np.clip(ci["cr1_lo"], 0, 1), np.clip(ci["cr1_hi"], 0, 1)
            wil = np.clip(ci["wilson_lo"], 0, 1), np.clip(ci["wilson_hi"], 0, 1)
            if label is None:
                cov = np.where(n_r > 0, 1.0, np.nan)  # simple summary: C = 1
            else:
                i_c = np.divide(support, n_segment, out=np.full(n_seg, np.nan),
                                where=n_segment > 0)  # fmt: skip
                cov = np.array([coverage_from_ratio(float(x), st.r1, st.r2) for x in i_c])
            has_rows = n_r > 0
            any_valid = np.zeros(n_seg, dtype=bool)
            for q in QUANTIFIER_ORDER:
                qfn = quants[q]
                truth = np.where(has_rows, qfn(ci["p_hat"]), np.nan)
                v_low = lowest_truth(qfn, ci["lo"], ci["hi"])
                is_valid = np.isfinite(truth) & (truth >= st.beta)
                any_valid |= is_valid
                holds_by = {m: (n_clusters >= 2) & (lowest_truth(qfn, *bounds[m]) >= st.beta)
                            for m in INTERVALS}  # fmt: skip
                # Binding side of the hull: the end with the lower μ_Q; which interval set it.
                low_side = qfn(hull_lo) <= qfn(hull_hi)
                bound = np.where(low_side, hull_lo, hull_hi)
                w_eq = bound == np.where(low_side, wil[0], wil[1])
                c_eq = bound == np.where(low_side, cr1[0], cr1[1])
                for j in np.flatnonzero(is_valid):
                    evidence = bool(n_clusters[j] >= 2 and v_low[j] >= st.beta)
                    reason = "" if evidence else "evidence"
                    binding = ""
                    if not holds_by["wilson_hull"][j]:
                        binding = ("g_lt_2" if n_clusters[j] < 2 else "tie" if w_eq[j] and c_eq[j]
                                   else "wilson" if w_eq[j] else "cr1")  # fmt: skip
                    out_rows.append({
                        "segment_family": family,
                        "segment_key": _key_text(seg_key[j]),
                        "half": seg_half[j],
                        "protoform": "simple" if label is None else "restricted",
                        "restriction_family": r_family,
                        "restriction": label or "",
                        "summarizer": f"{ATTRIBUTE}:{word}",
                        "quantifier": q,
                        "n": int(n_r[j]),
                        "n_segment": int(n_segment[j]),
                        "n_clusters": int(n_clusters[j]),
                        "truth": float(truth[j]),
                        "p_hat": float(ci["p_hat"][j]),
                        "ci_lo": float(ci["lo"][j]),
                        "ci_hi": float(ci["hi"][j]),
                        "v_low": float(v_low[j]),
                        "zero_variation": bool(ci["zero_variation"][j]),
                        "coverage": float(cov[j]),
                        "r_share": float(r_share[j]),
                        "structural": bool(label is not None
                                           and r_share[j] < st.structural_share),
                        "coverage_ok": bool(cov[j] >= st.c_min),
                        "evidence": evidence,
                        "holds": evidence,
                        "fail_reason": reason,
                        "holds_wilson_hull": bool(holds_by["wilson_hull"][j]),
                        "sentence": _sentence(family, seg_key[j], q, word, label),
                        "_key": seg_key[j],
                        "_holds": {m: bool(h[j]) for m, h in holds_by.items()},
                        "_binding": binding,
                    })  # fmt: skip
            # Vocabulary gap: a cell with data where no core quantifier reaches β.
            n_cells += int(has_rows.sum())
            gap_by_word[word] += int((has_rows & ~any_valid).sum())
    r_order = {lab: i for i, (lab, _, _) in enumerate(_restrictions(rows.iloc[:0], ctx))}
    w_order = {w: i for i, w in enumerate(words)}
    out_rows.sort(key=lambda r: (
        r["segment_key"], r["half"], r_order[r["restriction"] or None],
        w_order[r["summarizer"].split(":", 1)[1]], QUANTIFIER_ORDER.index(r["quantifier"]),
    ))  # fmt: skip
    result = {
        "rows": out_rows,
        "n_segments": int(np.count_nonzero(n_segment)),
        "n_keys": len({k for k, n in zip(seg_key, n_segment, strict=True) if n > 0}),
        "n_rows_without_key": n_without_key,
        "n_cells": n_cells,
        "n_gap_by_word": gap_by_word,
        "runtime_s": time.perf_counter() - started,
    }
    LOG.info("H11 %s: %d valid summaries in %.1f s", family, len(out_rows), result["runtime_s"])
    ctx.cache[cache_key] = result
    return result


def _holds(r: dict, interval: str | None) -> bool:
    """Whether summary row `r` holds: under the configured rule, or under `interval`."""
    return r["holds"] if interval is None else r["_holds"][interval]


def _share(rows: list[dict], interval: str | None = None) -> dict[str, Any]:
    n, k = len(rows), sum(_holds(r, interval) for r in rows)
    return {"n_valid": n, "n_hold": k, "point": k / n if n else None}


def cluster_bootstrap(
    valid: np.ndarray, hold: np.ndarray, n_resamples: int, seed: int, alpha: float = 0.05
) -> tuple[float | None, float | None]:
    """Percentile bootstrap CI of Σ hold / Σ valid, resampling clusters (rows) with
    replacement. Inputs: per-cluster counts; returns (ci_low, ci_high), None if no data."""
    valid, hold = np.asarray(valid, np.float64), np.asarray(hold, np.float64)
    if valid.size == 0 or valid.sum() == 0:
        return None, None
    rng = np.random.default_rng(seed)
    stats = np.empty(n_resamples)
    chunk = max(1, 2_000_000 // valid.size)
    for start in range(0, n_resamples, chunk):
        size = min(chunk, n_resamples - start)
        idx = rng.integers(0, valid.size, size=(size, valid.size))
        v, h = valid[idx].sum(axis=1), hold[idx].sum(axis=1)
        stats[start : start + size] = np.divide(h, v, out=np.full(size, np.nan), where=v > 0)
    stats = stats[np.isfinite(stats)]
    if not stats.size:
        return None, None
    lo, hi = np.percentile(stats, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


def _metric(ctx: Context, family: str, interval: str | None = None) -> dict[str, Any]:
    """Share holding (configured rule, or `interval`) with the bootstrap CI over keys."""
    st = _settings(ctx)
    summ = _summaries(ctx, family)
    rows = summ["rows"]
    per_key: dict[tuple, list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        per_key[r["_key"]][0] += 1
        per_key[r["_key"]][1] += int(_holds(r, interval))
    keys = sorted(per_key)
    counts = np.array([per_key[k] for k in keys], dtype=np.float64).reshape(-1, 2)
    ci_low, ci_high = cluster_bootstrap(counts[:, 0], counts[:, 1], st.n_boot, ctx.seed, st.alpha)
    return {**_share(rows, interval), "ci_low": ci_low, "ci_high": ci_high,
            "n_segments": summ["n_segments"], "n_keys": summ["n_keys"]}  # fmt: skip


def _rule_verdict(ctx: Context, point: float | None, ci_low: float | None) -> str:
    """H11's decision rule (eval/hypotheses.yaml) applied to a point and CI. The runner's
    invariant gate is not applied here; it governs the headline verdict only."""
    import yaml

    from urban_computing.evaluation.run import verdict

    path = Path(ctx.config.get("evaluation", {}).get("hypotheses_file", "eval/hypotheses.yaml"))
    specs = yaml.safe_load(path.read_text(encoding="utf-8"))["hypotheses"]
    spec = next(h for h in specs if h["id"] == "H11")
    return verdict(spec, Result(point=point, ci_low=ci_low))


def _registered(ctx: Context) -> dict[str, Any]:
    """The registered Batch E rule (wilson_hull) in the same run (D-032 R2)."""
    m = _metric(ctx, PRIMARY, REGISTERED_INTERVAL)
    return {
        "interval": REGISTERED_INTERVAL,
        "point": m["point"],
        "ci_low": m["ci_low"],
        "ci_high": m["ci_high"],
        "verdict": _rule_verdict(ctx, m["point"], m["ci_low"]),
        "n_valid": m["n_valid"],
        "n_hold": m["n_hold"],
    }


def _example(r: dict) -> dict[str, Any]:
    keys = ("sentence", "segment_key", "half", "restriction", "n", "n_clusters", "truth",
            "ci_lo", "ci_hi", "v_low", "coverage", "coverage_ok", "fail_reason")  # fmt: skip
    return {k: r[k] for k in keys}


def _examples(rows: list[dict], holds: bool) -> list[dict]:
    chosen = [r for r in rows if r["holds"] is holds]
    chosen.sort(key=lambda r: (-r["n"], r["segment_key"], r["half"], r["restriction"],
                               r["summarizer"], r["quantifier"]))  # fmt: skip
    return [_example(r) for r in chosen[:N_EXAMPLES]]


def multi_operator_labels(arrivals: pd.DataFrame) -> list[str]:
    """Bare `line` labels (study halves) that occur under more than one (operator, product)."""
    rows = arrivals.loc[arrivals["half"].isin(HALVES)]
    frame = pd.DataFrame({c: _clean(rows[c]) for c in SEGMENT_FAMILIES["line"]}).dropna()
    n_owners = frame.drop_duplicates().groupby("line").size()
    return sorted(n_owners[n_owners > 1].index.astype(str))


@experiment("H11")
def h11(ctx: Context) -> Result:
    """Share of valid local summaries (line segments, halves pooled) that hold, i.e. stay
    valid over the confidence interval of their fuzzy proportion (train-run clusters).

    Returns the share (unitless) with a cluster-bootstrap CI over line keys; details give
    counts, Hudec coverage within the line (reported, not a gate), the structural bound,
    breakdowns, the vocabulary gap, secondary segment families (operator, canton) and
    example sentences. D-032 (revised 9 Dec 2026), docs/methods.md §4.1.
    """
    st = _settings(ctx)
    main = _metric(ctx, PRIMARY)
    summ = _summaries(ctx, PRIMARY)
    rows = summ["rows"]
    structural = [r for r in rows if r["structural"]]
    arrivals, _, _ = _i4_tables(ctx)

    def by(field: str, values: tuple) -> dict[str, dict]:
        return {v: _share([r for r in rows if r[field] == v]) for v in values}

    def coverage_counts(sub: list[dict]) -> dict[str, Any]:
        hold = [r for r in sub if r["holds"]]
        n_hold_ok = sum(r["coverage_ok"] for r in hold)
        return {
            "n_valid": len(sub),
            "n_valid_coverage_ok": sum(r["coverage_ok"] for r in sub),
            "n_hold": len(hold),
            "n_hold_coverage_ok": n_hold_ok,
            "share_hold_coverage_ok": n_hold_ok / len(hold) if hold else None,
        }

    coverage = coverage_counts(rows)
    gap_by_word = summ["n_gap_by_word"]
    details = {
        "settings": {
            "beta": st.beta,
            "coverage_threshold": st.c_min,
            "coverage_r1": st.r1,
            "coverage_r2": st.r2,
            "evidence_ci_level": st.level,
            "evidence_cluster": list(st.cluster),
            "evidence_interval": st.interval,
            "bootstrap_resamples": st.n_boot,
            "structural_share": st.structural_share,
        },
        "rule": "holds = valid and evidence (coverage reported, not required)",
        "segment_key": list(SEGMENT_FAMILIES[PRIMARY]),
        "n_line_segments": main["n_segments"],
        "n_lines": main["n_keys"],
        "n_valid": main["n_valid"],
        "n_hold": main["n_hold"],
        "n_fail_evidence": main["n_valid"] - main["n_hold"],
        # Hudec coverage within the line: descriptive only (D-032 revision).
        "n_valid_coverage_ok": coverage["n_valid_coverage_ok"],
        "n_hold_coverage_ok": coverage["n_hold_coverage_ok"],
        "share_hold_coverage_ok": coverage["share_hold_coverage_ok"],
        "by_quantifier_coverage": {
            q: coverage_counts([r for r in rows if r["quantifier"] == q]) for q in QUANTIFIER_ORDER
        },
        "n_structural": len(structural),
        "n_structural_hold": sum(r["holds"] for r in structural),
        "by_protoform": by("protoform", ("simple", "restricted")),
        "by_restriction_family": by("restriction_family", ("none", "time_band", "weekday_group")),
        "by_half": by("half", HALVES),
        "by_quantifier": by("quantifier", QUANTIFIER_ORDER),
        # Vocabulary gap: (segment, R, word) cells with data where no core quantifier is valid.
        "n_cells": summ["n_cells"],
        "n_gap_total": sum(gap_by_word.values()),
        "n_gap_by_word": gap_by_word,
        "secondary": {
            family: {k: v for k, v in _metric(ctx, family).items()}
            for family in SEGMENT_FAMILIES
            if family != PRIMARY
        },
        "n_line_labels_multi_operator": len(multi_operator_labels(arrivals)),
        "n_rows_without_line_key": summ["n_rows_without_key"],
        "examples_hold": _examples(rows, True),
        "examples_fail": _examples(rows, False),
        # The registered Batch E rule, computed in the same run (D-032 revision R2).
        "registered_wilson_hull": _registered(ctx),
    }
    return Result(
        point=main["point"], ci_low=main["ci_low"], ci_high=main["ci_high"], details=details
    )


@table("srq1_h11_summaries")
def summaries_table(ctx: Context) -> Table:
    """One row per valid summary of the line segments (H11): key, half, protoform, R, S, Q,
    n, G, truth, p̂, CI, v_low, coverage and coverage_ok (descriptive), |R|/n_segment,
    structural, holds and fail reason ("evidence" or empty)."""
    rows = [{k: v for k, v in r.items() if not k.startswith("_")}
            for r in _summaries(ctx, PRIMARY)["rows"]]  # fmt: skip
    return Table("srq1_h11_summaries", rows)


@table("srq1_h11_interval_diagnostic")
def interval_diagnostic_table(ctx: Context) -> Table:
    """Descriptive, no verdict (D-032 R2): line segments, clusters in {train_runs, days},
    intervals (a) wilson_hull, (b) cr1_z, (c) cr1_t, (d) wilson. Columns: clustering,
    cluster_columns, interval, measure, subset, n, k, value. Measures:
    share_hold (subset all / quantifier; n valid, k holding, value k/n),
    clusters_per_summary (interval ""; subset min / median / max; value G),
    binding_side (wilson_hull; subset in BINDING; n failing, k with that side, value k/n),
    zero_variation_guard (cr1_t; n valid, k using the guard, value k/n; subsets all,
    p_hat_0_or_1 and p_hat_other, UC-078)."""
    out: list[dict[str, Any]] = []

    def add(clustering, cols, interval, measure, subset, n, k, value):
        out.append({"clustering": clustering, "cluster_columns": "+".join(cols),
                    "interval": interval, "measure": measure, "subset": subset,
                    "n": n, "k": k, "value": value})  # fmt: skip

    for name, cols in DIAGNOSTIC_CLUSTERINGS.items():
        rows = _summaries(ctx, PRIMARY, cols)["rows"]
        for interval in DIAGNOSTIC_INTERVALS:
            for subset in ("all", *QUANTIFIER_ORDER):
                sub = [r for r in rows if subset == "all" or r["quantifier"] == subset]
                s = _share(sub, interval)
                add(name, cols, interval, "share_hold", subset, s["n_valid"], s["n_hold"],
                    s["point"])  # fmt: skip
        g = np.array([r["n_clusters"] for r in rows], dtype=np.float64)
        for subset, fn in (("min", np.min), ("median", np.median), ("max", np.max)):
            add(name, cols, "", "clusters_per_summary", subset, len(rows), None,
                float(fn(g)) if g.size else None)  # fmt: skip
        failing = [r for r in rows if not r["_holds"]["wilson_hull"]]
        for side in BINDING:
            k = sum(r["_binding"] == side for r in failing)
            add(name, cols, "wilson_hull", "binding_side", side, len(failing), k,
                k / len(failing) if failing else None)  # fmt: skip
        k = sum(r["zero_variation"] for r in rows)
        add(name, cols, "cr1_t", "zero_variation_guard", "all", len(rows), k,
            k / len(rows) if rows else None)  # fmt: skip
        # UC-078: the zero-SE fallback split by p̂ ∈ {0, 1} vs any other p̂ (sums to "all").
        edge = [r["p_hat"] in (0.0, 1.0) for r in rows]
        for subset, want in (("p_hat_0_or_1", True), ("p_hat_other", False)):
            k = sum(r["zero_variation"] and e == want for r, e in zip(rows, edge, strict=True))
            add(name, cols, "cr1_t", "zero_variation_guard", subset, len(rows), k,
                k / len(rows) if rows else None)  # fmt: skip
    return Table("srq1_h11_interval_diagnostic", out)


@table("srq1_h11_runtime")
def runtime_table(ctx: Context) -> Table:
    """Seconds per segment family (kept out of results.json so it stays deterministic)."""
    return Table(
        "srq1_h11_runtime",
        [{"segment_family": f, "runtime_s": round(_summaries(ctx, f)["runtime_s"], 2)}
         for f in SEGMENT_FAMILIES],
    )  # fmt: skip

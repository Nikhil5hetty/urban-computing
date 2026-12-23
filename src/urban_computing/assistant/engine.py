"""Perception-aware connection-risk decision with faithful explanation (UC-031).

CWW pipeline (docs/methods.md §5, decision D-029):
1. Segment: the question's connections at the hub (UC-014 already matched hub stops by id),
   arriving line (else product), departing line/product if given, time band and weekday
   group. Fewer than `FALLBACK_MIN_CONNECTIONS` rows -> fallback to the arriving line's
   arrivals at the hub (selected by stop id like the crisp baseline, UC-032).
2. Encoder: personal slack s = margin + (actual gap - planned gap) - min transfer time;
   a cancelled departure (`b_cancelled`) is s = -inf (missed; D-023 convention), an
   unknown gap (NaN, e.g. DST window D-025) is dropped. mu = mu_missed(s).
   Fallback: mu = late_for_my_transfer(arrival delay; margin) (D-010).
3. Engine: p_miss = fuzzy proportion of mu (truth engine, §2).
4. Decoder: decision = argmax over the fuzzy decision words on p_miss
   (config/vocabulary.yaml `decision_sets`), ties -> the more cautious word.
5. Explanation: the best core-quantifier sentence on p_miss, plus up to three valid summaries
   (truth >= beta) with the highest Qc, mined with the hub's arrivals as the segment.
`verify_answer` recomputes every number from the data (invariant I4).

`connections.transfer_rule: official` (D-033, UC-076) replaces the fixed 2-minute minimum by
the official HRDF transfer times: only offered pairs with T_pair <= margin are used, slack
subtracts T_pair per row, the fallback uses slack = (margin - T_cell) - arrival delay, and the
answer flags margins below the cell minimum T_cell. Connections must be annotated by
`assistant.transfer.with_official`. The default "fixed" path is unchanged (D-029).
"""

from __future__ import annotations

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from urban_computing.assistant.contract import (
    Answer,
    Decision,
    Evidence,
    Explanation,
    Provenance,
    Question,
)
from urban_computing.assistant.crisp import (
    _WEEKDAY_GROUPS,
    NoArrivalsError,
    crisp_answer,
    hub_stop_keys,
)
from urban_computing.assistant.transfer import cell_minimum, pin_fixed, usable_mask
from urban_computing.data.arrivals import _stop_key
from urban_computing.fuzzy.evidence import DEFAULT_INTERVAL, evidence_interval, passes_evidence
from urban_computing.fuzzy.miner import QUANTIFIER_TEXT, mine
from urban_computing.fuzzy.truth import fuzzy_proportion, truth_restricted, truth_simple
from urban_computing.fuzzy.vocabulary import Trapezoid, Vocabulary

FALLBACK_MIN_CONNECTIONS = 20  # fewer matching connections -> arrivals fallback (D-029)
MAX_SUMMARIES = 3
CAUTION = ("safe", "at_risk", "risky")  # tie-break order: later = more cautious
TIE_TOL = 1e-12  # memberships this close count as a tie (float error at the crossovers)
OWN_CONNECTIONS = "own_connections"  # Explanation.restriction marker of the p_miss sentence
OWN_ARRIVALS = "own_arrivals"  # ... in the arrivals fallback
VOCAB_PATH = Path(__file__).resolve().parents[3] / "config" / "vocabulary.yaml"
_FAMILY_COLUMN = {"operator": "operator_abbr"}
FIXED, OFFICIAL = "fixed", "official"  # connections.transfer_rule (D-009 / D-033)


class NoDataError(ValueError):
    """Neither connections nor arrivals match the question's segment."""


# ---------------------------------------------------------------------------- decision


@lru_cache(maxsize=4)
def _decision_sets_from_file(path: str) -> dict[str, Trapezoid]:
    import yaml

    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")).get("decision_sets") or {}
    return {w: Trapezoid(*v) for w, v in raw.items()}


def decision_sets(config: dict) -> dict[str, Trapezoid]:
    """Fuzzy decision words over p_miss: config["decision_sets"] if given, else the
    `decision_sets` section of config/vocabulary.yaml (or `paths.vocabulary`)."""
    if config.get("decision_sets"):
        return {w: Trapezoid(*v) for w, v in config["decision_sets"].items()}
    path = (config.get("paths") or {}).get("vocabulary") or VOCAB_PATH
    sets = _decision_sets_from_file(str(path))
    if set(sets) != set(CAUTION):
        raise ValueError(f"decision_sets must define {CAUTION}, got {sorted(sets)}")
    return sets


def decide(p_miss: float, sets: dict[str, Trapezoid]) -> Decision:
    """argmax_w mu_w(p_miss); ties (within TIE_TOL) go to the more cautious word
    (risky > at_risk > safe), so p_miss = 0.075 / 0.25 give at_risk / risky like the crisp
    baseline's thresholds (D-026)."""
    mus = {w: float(np.asarray(sets[w](np.asarray(p_miss)))) for w in CAUTION}
    best = max(mus.values())
    return [w for w in CAUTION if mus[w] >= best - TIE_TOL][-1]  # type: ignore[return-value]


# ---------------------------------------------------------------------------- segments


def _in_group(weekday: pd.Series, group: str) -> pd.Series:
    return weekday.isin(_WEEKDAY_GROUPS[group])


def connection_segment(question: Question, connections: pd.DataFrame) -> pd.DataFrame:
    """Rows of CONNECTIONS for the question (hub, lines/products, time band, weekday group)."""
    c = connections
    sel = (c["hub"] == question.hub) & (c["time_band"] == question.time_band)
    sel &= _in_group(c["weekday"], question.weekday_group)
    sel &= (
        (c["arr_line"] == question.arr_line)
        if question.arr_line
        else (c["arr_product"] == question.arr_product)
    )
    if question.dep_line:
        sel &= c["dep_line"] == question.dep_line
    elif question.dep_product:
        sel &= c["dep_product"] == question.dep_product
    return c.loc[sel]


def personal_slack(
    seg: pd.DataFrame, margin_min: float, min_transfer_min: float | np.ndarray
) -> np.ndarray:
    """s = margin + (actual gap - planned gap) - min transfer (minutes); -inf if B cancelled.

    The observed connection tells how delays shift a transfer (actual - planned gap =
    departure delay - arrival delay); the passenger plans `margin_min` minutes (D-029).
    `min_transfer_min` is one value (fixed rule, D-009) or one value per row of `seg`
    (official rule: T_pair, D-033).
    """
    if np.ndim(min_transfer_min):
        min_transfer_min = np.asarray(min_transfer_min, dtype=np.float64)
        if min_transfer_min.shape != (len(seg),):
            raise ValueError("min_transfer_min must be a scalar or one value per row")
    shift = seg["actual_gap_min"].astype("float64") - seg["planned_gap_min"].astype("float64")
    s = np.array((margin_min + shift - min_transfer_min).to_numpy(), dtype=np.float64)  # copy
    s[seg["b_cancelled"].fillna(False).astype(bool).to_numpy()] = -np.inf
    return s


def hub_arrivals(question: Question, arrivals: pd.DataFrame, config: dict) -> pd.DataFrame:
    """All arrivals at the hub's stops (by stop id; exact name only without an id mapping)."""
    keys = hub_stop_keys(question.hub, config)
    if keys is None:
        return arrivals.loc[arrivals["stop_name"] == question.hub]
    return arrivals.loc[_stop_key(arrivals["stop_id"]).isin(keys).fillna(False).astype(bool)]


def own_arrivals(hub_rows: pd.DataFrame, question: Question) -> pd.DataFrame:
    """The arriving line's (else product's) arrivals in the question's time band / weekdays."""
    a = hub_rows
    sel = (a["time_band"] == question.time_band) & _in_group(a["weekday"], question.weekday_group)
    sel &= (
        (a["line"] == question.arr_line)
        if question.arr_line
        else (a["product"] == question.arr_product)
    )
    return a.loc[sel & ~a["cancelled"].astype(bool)]


def _mask(rows: pd.DataFrame, label: str | None) -> np.ndarray:
    """Crisp 0/1 restriction mask over `rows` for a label like 'line=IC1&time_band=midday'."""
    mask = np.ones(len(rows), dtype=bool)
    for part in (label or "").split("&"):
        if not part:
            continue
        family, _, value = part.partition("=")
        if family == "weekday_group":
            mask &= _in_group(rows["weekday"], value).to_numpy()
        else:
            mask &= (rows[_FAMILY_COLUMN.get(family, family)] == value).to_numpy()
    return mask.astype(np.float64)


def _labels(question: Question) -> list[str]:
    parts = [
        f"line={question.arr_line}" if question.arr_line else f"product={question.arr_product}",
        f"time_band={question.time_band}",
    ]
    if question.weekday_group != "all":
        parts.append(f"weekday_group={question.weekday_group}")
    return [*parts, "&".join(sorted(parts))]


# ---------------------------------------------------------------------------- encoder


def _p_miss(
    question: Question,
    connections: pd.DataFrame,
    arrivals: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
) -> tuple[float, int, bool, str, int]:
    """(p_miss, n complete rows, fallback, summarizer, k) for the question.

    k = crisp count of the n rows that were missed: personal slack < 0 (D-023 crisp
    `missed`), or in the fallback arrival delay >= margin (arrives after a punctual
    departure; the region where late_for_my_transfer = 1).
    """
    if transfer_rule(config) == OFFICIAL:
        return _p_miss_official(question, connections, arrivals, vocab, config)
    seg = connection_segment(question, connections)
    if len(seg) >= FALLBACK_MIN_CONNECTIONS:
        min_transfer = float(config["connections"]["min_transfer_minutes_default"])
        s = personal_slack(seg, question.margin_min, min_transfer)
        mu = vocab.summarizers["connection_slack_minutes"]["missed"](s)
        n = int((~np.isnan(s)).sum())
        if n == 0:
            raise NoDataError("no matching connection has a known gap")
        k = int((s[~np.isnan(s)] < 0).sum())
        return fuzzy_proportion(mu), n, False, "connection_slack_minutes:missed", k
    own = own_arrivals(hub_arrivals(question, arrivals, config), question)
    delay = own["delay_min"].astype("float64").to_numpy()
    n = int((~np.isnan(delay)).sum())
    if n == 0:
        raise NoDataError(
            f"fewer than {FALLBACK_MIN_CONNECTIONS} connections and no measured arrivals for "
            f"{question.arr_line or question.arr_product} at {question.hub}"
        )
    mu = vocab.late_for_my_transfer(question.margin_min)(delay)
    k = int((delay[~np.isnan(delay)] >= question.margin_min).sum())
    return fuzzy_proportion(mu), n, True, "arrival_delay_minutes:late_for_my_transfer", k


def transfer_rule(config: dict) -> str:
    """`connections.transfer_rule`: "fixed" (D-009, the default) or "official" (D-033)."""
    rule = (config.get("connections") or {}).get("transfer_rule", FIXED)
    if rule not in (FIXED, OFFICIAL):
        raise ValueError(f"connections.transfer_rule must be fixed or official, got {rule!r}")
    return rule


def official_segment(question: Question, connections: pd.DataFrame) -> pd.DataFrame:
    """Question rows the passenger can use under the official rule (D-033): offered pairs
    (T_pair != 999, T_pair <= planned gap <= 15) with T_pair <= the passenger's margin."""
    if "t_pair" not in connections.columns:
        raise ValueError(
            "transfer_rule official needs connections annotated by "
            "assistant.transfer.with_official (official transfer times)"
        )
    seg = connection_segment(question, connections)
    return seg.loc[usable_mask(seg, question.margin_min)]


def _p_miss_official(
    question: Question,
    connections: pd.DataFrame,
    arrivals: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
) -> tuple[float, int, bool, str, int]:
    """Official rule (D-033). Main path: s = margin + (actual - planned gap) - T_pair over the
    usable offered pairs. Fallback (< 20 such pairs): slack = (margin - T_cell) - arrival
    delay (punctual departure assumed), mu = mu_missed(slack); k = rows with slack < 0."""
    missed = vocab.summarizers["connection_slack_minutes"]["missed"]
    seg = official_segment(question, connections)
    if len(seg) >= FALLBACK_MIN_CONNECTIONS:
        s = personal_slack(seg, question.margin_min, seg["t_pair"].to_numpy(dtype=np.float64))
        n = int((~np.isnan(s)).sum())
        if n == 0:
            raise NoDataError("no usable offered connection has a known gap")
        k = int((s[~np.isnan(s)] < 0).sum())
        return fuzzy_proportion(missed(s)), n, False, "connection_slack_minutes:missed", k
    t_cell, _, _ = cell_minimum(question, config["connections"]["official"])
    own = own_arrivals(hub_arrivals(question, arrivals, config), question)
    delay = own["delay_min"].astype("float64").to_numpy()
    n = int((~np.isnan(delay)).sum())
    if n == 0:
        raise NoDataError(
            f"fewer than {FALLBACK_MIN_CONNECTIONS} usable offered connections and no measured "
            f"arrivals for {question.arr_line or question.arr_product} at {question.hub}"
        )
    slack = (question.margin_min - t_cell) - delay
    k = int((slack[~np.isnan(slack)] < 0).sum())
    return fuzzy_proportion(missed(slack)), n, True, "arrival_slack_minutes:missed", k


def _best_quantifier(p: float, vocab: Vocabulary) -> tuple[str, float]:
    """Core quantifier with the highest truth mu_Q(p) (ties: vocabulary order)."""
    core = vocab.quantifiers["core"]
    scores = [(q, float(np.asarray(fn(np.asarray(p))))) for q, fn in core.items()]
    return max(scores, key=lambda t: t[1])


def _own_sentence(question: Question, q: str, fallback: bool) -> str:
    qt = QUANTIFIER_TEXT[q]
    m = f"{question.margin_min:g}"
    if fallback:
        what = question.arr_line or question.arr_product
        return (
            f"With {m} minutes to change, {qt.lower()} of the {what} arrivals at "
            f"{question.hub} are too late for your transfer."
        )
    where = f"of your connections at {question.hub}"
    return f"With {m} minutes to change, {qt.lower()} {where} are missed."


COUNT = "count"  # Explanation.quantifier of the measured-share sentence (vocabulary gap)


def count_sentence(question: Question, p_miss: float, k: int, n: int, fallback: bool) -> str:
    """Measured share when no core quantifier reaches beta (PM reviews of #56), e.g.
    "With 4 minutes to change, about 30% of your 25 connections at Olten were missed or
    nearly missed (8 clearly missed)."

    The percentage is round(100 * p_miss), the fuzzy share the decision uses, so the sentence
    can never contradict the decision word; "or nearly" names the partial memberships
    (slack in (-0.5, 0), delay in (margin - spread, margin)). k is the crisp count
    (slack < 0, or delay >= margin) of the n complete rows.
    """
    m = f"{question.margin_min:g}"
    pct = f"{round(100 * p_miss)}%"
    if fallback:
        what = question.arr_line or question.arr_product
        return (
            f"With {m} minutes to change, about {pct} of the {n} {what} arrivals at "
            f"{question.hub} were too late or nearly too late for your transfer "
            f"({k} clearly too late)."
        )
    return (
        f"With {m} minutes to change, about {pct} of your {n} connections at {question.hub} "
        f"were missed or nearly missed ({k} clearly missed)."
    )


def _config_hash(config: dict) -> str:
    blob = json.dumps(config, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# ---------------------------------------------------------------------------- explanations

QC, EVIDENCE = "qc", "evidence"  # assistant.explanation_rule (D-029 / D-032 R2, UC-078)
DEFAULT_EVIDENCE_CLUSTER = ("operating_day", "journey_id")  # train runs, as H1.2 (D-032)


def explanation_rule(config: dict) -> str:
    """`assistant.explanation_rule`: "qc" (default; Hudec Qc ranking, D-029) or "evidence"
    (the H1.2 evidence check, D-032 R2; the app's answer view)."""
    rule = (config.get("assistant") or {}).get("explanation_rule", QC)
    if rule not in (QC, EVIDENCE):
        raise ValueError(f"assistant.explanation_rule must be qc or evidence, got {rule!r}")
    return rule


def pin_qc(config: dict) -> dict:
    """Copy of `config` with `assistant.explanation_rule: qc`. SRQ3, the language-model
    prompts, I4 and every experiment use it: the Batch C fuzzy_grounded prompts contained the
    Qc-selected sentences (D-032 R2, UC-078)."""
    return {**config, "assistant": {**(config.get("assistant") or {}), "explanation_rule": QC}}


def with_app_rules(config: dict) -> dict:
    """Copy of an official-rule `config` (`assistant.transfer.with_official`) with the
    explanation rule the app uses: `evidence` (D-032 R2, UC-078). The app (`app_config`) and
    invariant I4 both use it, so I4 checks exactly what the app shows (D-034)."""
    assistant = {**(config.get("assistant") or {}), "explanation_rule": EVIDENCE}
    return {**config, "assistant": assistant}


def pin_preregistered(config: dict) -> dict:
    """Copy of `config` on the pre-registered rules (D-034): the fixed 2-minute transfer rule
    (D-009) and the Qc-selected explanation sentences (D-029). H2a, H2b, H3a-H3c, their
    ablation rows, the Batch C prompts and the old question set (eval/questions.jsonl) use
    it, so they stay reproducible while the defaults are the revised rules."""
    return pin_qc(pin_fixed(config))


def _mined(question: Question, hub_rows: pd.DataFrame, vocab: Vocabulary, config: dict) -> list:
    """Summary candidates: hub arrivals as the segment, restrictions = the question's line
    (else product), time band, weekday group and their combination (methods §5)."""
    masks = {label: _mask(hub_rows, label) for label in _labels(question)}
    return mine(
        {"arrival_delay_minutes": hub_rows["delay_min"].astype("float64").to_numpy()},
        masks,
        vocab,
        float(config["mining"]["beta"]),
        segment=f"hub={question.hub}",
        mining=config["mining"],
        tnorm=str(config["mining"].get("tnorm", "product")),
    )


def summary_evidence(rec, hub_rows: pd.DataFrame, vocab: Vocabulary, config: dict) -> Evidence:
    """H1.2 evidence of one mined summary over the hub arrivals (same function and settings
    as H1.2: `mining.evidence_interval` (cr1_t with the zero-variation guard),
    `mining.evidence_ci_level`, clusters `mining.evidence_cluster`). Rows: the arrivals in
    the record's crisp restriction with a measured delay."""
    mining = config["mining"]
    level = float(mining.get("evidence_ci_level", 0.95))
    method = str(mining.get("evidence_interval", DEFAULT_INTERVAL))
    cluster = list(mining.get("evidence_cluster") or DEFAULT_EVIDENCE_CLUSTER)
    attr, _, word = rec.summarizer.partition(":")
    delays = hub_rows["delay_min"].astype("float64").to_numpy()
    sel = (_mask(hub_rows, rec.restriction) > 0) & ~np.isnan(delays)
    clusters = hub_rows.groupby(cluster, sort=True, dropna=False).ngroup().to_numpy()
    mu = vocab.summarizers[attr][word](delays)
    qfn = vocab.quantifiers["core"][rec.quantifier]
    ev = evidence_interval(mu[sel], clusters[sel], qfn, level, method)
    return Evidence(
        interval=method,
        level=level,
        lo=ev["lo"],
        hi=ev["hi"],
        v_low=ev["v_low"],
        n_clusters=int(ev["n_clusters"]),
        zero_variation=bool(ev["zero_variation"]),
    )


def evidence_selection(
    hub_rows: pd.DataFrame, recs: list, vocab: Vocabulary, config: dict
) -> list[tuple]:
    """`evidence` rule (UC-078): valid candidates (truth >= beta) that pass the H1.2 evidence
    check (G >= 2 and v_low >= beta), ranked by v_low (highest first), then larger n, then the
    sentence; at most MAX_SUMMARIES. Coverage is not a filter. Returns (record, Evidence)."""
    beta = float(config["mining"]["beta"])
    kept = []
    for rec in recs:
        if math.isnan(rec.truth) or rec.truth < beta:
            continue
        ev = summary_evidence(rec, hub_rows, vocab, config)
        if passes_evidence(ev.n_clusters, ev.v_low, beta):
            kept.append((rec, ev))
    kept.sort(key=lambda pair: (-pair[1].v_low, -pair[0].n, pair[0].sentence))
    return kept[:MAX_SUMMARIES]


def _verify_evidence(
    question: Question,
    extras: list[Explanation],
    hub_rows: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
    tol: float,
) -> bool:
    """Evidence answers: the extra sentences are exactly the recomputed selection, in order,
    and each one's interval, v_low, cluster count and pass status recompute (< tol)."""
    if not len(hub_rows):
        return not extras
    expected = evidence_selection(hub_rows, _mined(question, hub_rows, vocab, config), vocab,
                                  config)  # fmt: skip
    if len(expected) != len(extras):
        return False
    beta = float(config["mining"]["beta"])
    for e, (rec, ev) in zip(extras, expected, strict=True):
        got = e.evidence
        if got is None or e.sentence != rec.sentence or abs(e.truth - rec.truth) > tol:
            return False
        if (got.interval, got.level, got.n_clusters, got.zero_variation) != (
            ev.interval, ev.level, ev.n_clusters, ev.zero_variation
        ):  # fmt: skip
            return False
        if any(abs(getattr(got, k) - getattr(ev, k)) > tol for k in ("lo", "hi", "v_low")):
            return False
        if not passes_evidence(got.n_clusters, got.v_low, beta):
            return False
    return True


# ---------------------------------------------------------------------------- public


def answer(
    question: Question,
    connections: pd.DataFrame,
    arrivals: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
) -> Answer:
    """Decision word + explanation from the same truth computation (invariant I4).

    Inputs: the Question, CONNECTIONS and ARRIVALS frames (schemas.py), the vocabulary and
    the study config (`connections.min_transfer_minutes_default`, `mining`, optional
    `connections.hub_stop_ids`, `decision_sets`). Returns an Answer with the fuzzy
    decision, p_miss, explanations (every truth >= beta) and the crisp official view
    (UC-032) when arrivals exist. Raises NoDataError if nothing matches the question.
    """
    beta = float(config["mining"]["beta"])
    p_miss, n, fallback, summarizer, k = _p_miss(question, connections, arrivals, vocab, config)
    decision = decide(p_miss, decision_sets(config))

    # Every answer carries a sentence on the passenger's own connections / arrivals: the
    # best core quantifier if its truth reaches beta, else the measured share (the core
    # quantifiers leave gaps in [0, 1], e.g. p in [0.21, 0.38]; PM review of #56).
    explanations: list[Explanation] = []
    q, truth = _best_quantifier(p_miss, vocab)
    own = OWN_ARRIVALS if fallback else OWN_CONNECTIONS
    if truth < beta:
        explanations.append(
            Explanation(
                sentence=count_sentence(question, p_miss, k, n, fallback),
                quantifier=COUNT,
                summarizer=summarizer,
                restriction=own,
                truth=1.0,  # a crisp, exactly recomputed statement (verify_answer)
                coverage=1.0,
                quality=None,
                n=n,
            )
        )
    else:
        explanations.append(
            Explanation(
                sentence=_own_sentence(question, q, fallback),
                quantifier=q,
                summarizer=summarizer,
                restriction=own,
                truth=truth,
                coverage=1.0,
                quality=truth,
                n=n,
            )
        )

    rule = explanation_rule(config)
    hub_rows = hub_arrivals(question, arrivals, config)
    if len(hub_rows):
        recs = _mined(question, hub_rows, vocab, config)
        if rule == QC:
            valid = [
                r
                for r in recs
                if not math.isnan(r.truth)
                and r.truth >= beta
                and r.quality is not None
                and r.quality > 0
                and not r.small_n
            ]
            valid.sort(key=lambda r: (-(r.quality or 0.0), -r.truth, r.sentence))
            chosen = [(r, None) for r in valid[:MAX_SUMMARIES]]
        else:
            chosen = evidence_selection(hub_rows, recs, vocab, config)
        for r, ev in chosen:
            explanations.append(
                Explanation(
                    sentence=r.sentence,
                    quantifier=r.quantifier,
                    summarizer=r.summarizer,
                    restriction=r.restriction,
                    truth=r.truth,
                    coverage=r.coverage,
                    quality=r.quality,
                    n=r.n,
                    evidence=ev,
                )
            )

    crisp_decision, crisp_sentences = None, []
    try:
        crisp = crisp_answer(question, arrivals, config)
        crisp_decision, crisp_sentences = crisp.crisp_decision, crisp.crisp_sentences
    except NoArrivalsError:
        pass
    official = {}
    if transfer_rule(config) == OFFICIAL:
        t_cell, _, label = cell_minimum(question, config["connections"]["official"])
        official = {
            "below_official_minimum": question.margin_min < t_cell,
            "official_min_transfer_min": t_cell,
            "official_min_label": label,
        }
    period = config["data"]["period"]
    return Answer(
        question=question,
        decision=decision,
        p_miss=p_miss,
        explanations=explanations,
        crisp_decision=crisp_decision,
        crisp_sentences=crisp_sentences,
        provenance=Provenance(
            period=f"{period['start']}..{period['end']}",
            config_hash=_config_hash(config),
            fallback=fallback,
        ),
        explanation_rule=rule,
        **official,
    )


def verify_answer(
    ans: Answer,
    connections: pd.DataFrame,
    arrivals: pd.DataFrame,
    vocab: Vocabulary,
    config: dict,
    tol: float = 1e-9,
) -> bool:
    """Recompute every explanation's truth from the data; True iff all match (I4).

    Also recomputes p_miss and the decision word from it, requires a sentence on the
    passenger's own connections / arrivals, rebuilds a measured-share sentence ("k of n")
    exactly from the data, and checks that no explanation states a truth below beta.
    """
    question, beta = ans.question, float(config["mining"]["beta"])
    p_miss, n, fallback, _, k = _p_miss(question, connections, arrivals, vocab, config)
    if not any(e.restriction in (OWN_CONNECTIONS, OWN_ARRIVALS) for e in ans.explanations):
        return False
    if ans.p_miss is None or abs(p_miss - ans.p_miss) > tol or fallback != ans.provenance.fallback:
        return False
    if decide(p_miss, decision_sets(config)) != ans.decision:
        return False
    hub_rows = hub_arrivals(question, arrivals, config)
    delays = hub_rows["delay_min"].astype("float64").to_numpy()
    tnorm = str(config["mining"].get("tnorm", "product"))
    for e in ans.explanations:
        if e.truth < beta:
            return False
        if e.quantifier == COUNT:
            if e.sentence != count_sentence(question, p_miss, k, n, fallback) or e.n != n:
                return False
            if _best_quantifier(p_miss, vocab)[1] >= beta:  # count only in the vocabulary gap
                return False
            continue
        qfn = vocab.quantifiers["core"][e.quantifier]
        if e.restriction in (OWN_CONNECTIONS, OWN_ARRIVALS):
            truth = float(np.asarray(qfn(np.asarray(p_miss))))
        else:
            attr, _, word = e.summarizer.partition(":")
            mu_s = vocab.summarizers[attr][word](delays)
            truth = (
                truth_simple(mu_s, qfn)
                if e.restriction is None
                else truth_restricted(_mask(hub_rows, e.restriction), mu_s, qfn, tnorm)
            )
        if math.isnan(truth) or abs(truth - e.truth) > tol:
            return False
    extras = [e for e in ans.explanations if e.restriction not in (OWN_CONNECTIONS, OWN_ARRIVALS)]
    if ans.explanation_rule == QC:
        return all(e.evidence is None for e in extras)
    return _verify_evidence(question, extras, hub_rows, vocab, config, tol)

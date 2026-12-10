"""Seeded evaluation questions drawn from observed UC-014 connections."""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from pathlib import Path
from random import Random

import numpy as np
import pandas as pd

from urban_computing.assistant.contract import Question
from urban_computing.assistant.crisp import _WEEKDAY_GROUPS, hub_stop_keys
from urban_computing.assistant.engine import (
    FALLBACK_MIN_CONNECTIONS,
    VOCAB_PATH,
    personal_slack,
)
from urban_computing.assistant.transfer import stop_default, usable_mask
from urban_computing.data.arrivals import _stop_key
from urban_computing.fuzzy.truth import fuzzy_proportion
from urban_computing.fuzzy.vocabulary import load_vocabulary

_MIN_BORDERLINE = 15
_BORDERLINE_DISTANCE = 0.05
_ROUTE_COLUMNS = {"arr_line": "line", "arr_product": "product"}


def _official_cohorts(
    arrivals: pd.DataFrame, config: dict
) -> tuple[set[tuple[str, str, str, str, str]], dict[str, int]]:
    """Index measured crisp cohorts and count arrival rows retained after each filter."""
    settings = config["connections"]
    hub_keys = {}
    for hub in settings["hubs"]:
        keys = hub_stop_keys(hub, config)
        hub_keys[hub] = {hub} if keys is None else keys
    stop_keys = (
        _stop_key(arrivals["stop_id"]) if settings.get("hub_stop_ids") else arrivals["stop_name"]
    )
    study_keys = {key for keys in hub_keys.values() for key in keys}
    counts = {"input": len(arrivals)}
    keep = stop_keys.isin(study_keys)
    counts["at_hubs"] = int(keep.sum())
    keep &= arrivals["time_band"].isin(config["time_bands"])
    counts["in_time_bands"] = int(keep.sum())
    keep &= ~arrivals["cancelled"].astype(bool)
    counts["uncancelled"] = int(keep.sum())
    keep &= arrivals["delay_min"].notna()
    counts["measured"] = int(keep.sum())
    measured = arrivals.loc[keep, ["time_band", "weekday", "line", "product"]].assign(
        stop_key=stop_keys.loc[keep]
    )
    cohorts = set()
    for hub, keys in hub_keys.items():
        at_hub = measured.loc[measured["stop_key"].isin(keys)]
        for group, weekdays in _WEEKDAY_GROUPS.items():
            at_group = at_hub.loc[at_hub["weekday"].isin(weekdays)]
            for field, column in _ROUTE_COLUMNS.items():
                routes = at_group[["time_band", column]].dropna().drop_duplicates()
                cohorts.update(
                    (hub, band, group, field, route)
                    for band, route in routes.itertuples(index=False, name=None)
                )
    return cohorts, counts


def _margin_options(config: dict, rule: str) -> dict[str, list[tuple[float, float]]]:
    """Hub -> [(stratum key, margin)]. Fixed rule: the configured passenger margins (key =
    margin, D-010). Official rule (D-033): margin = T_cell + b for each buffer b (key = b);
    sampled questions name only the arriving line, so T_cell is the stop default."""
    settings = config["connections"]
    if rule == "fixed":
        margins = sorted(set(settings["user_margins_minutes"]))
        return {hub: [(m, m) for m in margins] for hub in settings["hubs"]}
    official = settings["official"]["hubs"]
    buffers = sorted(set(settings["official_buffers_minutes"]))
    return {
        hub: [(b, stop_default(official[hub]) + b) for b in buffers] for hub in settings["hubs"]
    }


def _question_set(
    connections: pd.DataFrame,
    config: dict,
    seed: int,
    *,
    arrivals: pd.DataFrame | None = None,
    rule: str = "fixed",
) -> tuple[list[Question], dict]:
    """Sample eligible questions and report input filters and pre-margin segments.

    `rule` "fixed" (D-029, eval/questions.jsonl) or "official" (D-033: segments of offered
    pairs from `assistant.transfer.with_official`, margins T_cell + buffer, slack with
    T_pair over the pairs with T_pair <= margin; eval/questions_official.jsonl).
    """
    if rule not in ("fixed", "official"):
        raise ValueError(f"rule must be fixed or official, got {rule!r}")
    if rule == "fixed":  # eval/questions.jsonl stays on the pre-registered rules (D-034)
        from urban_computing.assistant.engine import pin_preregistered

        config = pin_preregistered(config)
    settings = config["connections"]
    options = _margin_options(config, rule)
    margin_of = {(hub, key): margin for hub, pairs in options.items() for key, margin in pairs}
    bands = config["time_bands"]
    vocab = load_vocabulary(Path(config.get("paths", {}).get("vocabulary", VOCAB_PATH)))
    missed = vocab.summarizers["connection_slack_minutes"]["missed"]
    # D-026: the crisp decision thresholds are the fuzzy word crossovers (methods §5).
    boundaries = config["crisp_baseline"]["decision_thresholds"].values()
    measured = connections.loc[
        connections["b_cancelled"].fillna(False)
        | (connections["actual_gap_min"].notna() & connections["planned_gap_min"].notna())
    ]
    if rule == "official":
        measured = measured.loc[measured["offered"].astype(bool)]
    retained = measured.loc[
        measured["hub"].isin(settings["hubs"]) & measured["time_band"].isin(bands)
    ]
    official, arrival_counts = None, None
    if arrivals is not None:
        official, arrival_counts = _official_cohorts(arrivals, config)
    excluded = {"missing_route": 0, "insufficient_connections": 0, "no_official_cohort": 0}
    eligible = 0
    strata = defaultdict(list)
    for (hub, band), at_time in retained.groupby(["hub", "time_band"], sort=True, observed=True):
        for group, weekdays in _WEEKDAY_GROUPS.items():
            at_group = at_time.loc[at_time["weekday"].isin(weekdays)]
            # Product questions remain eligible when a band has enough observations
            # across lines but too few on any individual line.
            for field in _ROUTE_COLUMNS:
                for route, segment in at_group.groupby(
                    field, sort=True, dropna=False, observed=True
                ):
                    if pd.isna(route) or not route:
                        excluded["missing_route"] += 1
                        continue
                    if len(segment) < FALLBACK_MIN_CONNECTIONS:
                        excluded["insufficient_connections"] += 1
                        continue
                    # Official eligibility is independent of the fuzzy connection rows.
                    if official is not None and (hub, band, group, field, route) not in official:
                        excluded["no_official_cohort"] += 1
                        continue
                    eligible += 1
                    for margin_key, margin in options[hub]:
                        if rule == "fixed":
                            slack = personal_slack(
                                segment, margin, settings["min_transfer_minutes_default"]
                            )
                        else:
                            usable = segment.loc[usable_mask(segment, margin)]
                            slack = personal_slack(
                                usable, margin, usable["t_pair"].to_numpy(dtype=np.float64)
                            )
                        if len(slack):
                            p_miss = fuzzy_proportion(np.sort(missed(slack)))
                            borderline = any(
                                abs(p_miss - boundary) <= _BORDERLINE_DISTANCE + 1e-12
                                for boundary in boundaries
                            )
                        else:
                            borderline = False
                        strata[hub, band, group, margin_key].append(
                            (field, route, len(segment), bool(borderline))
                        )

    missing_hubs = set(settings["hubs"]) - {key[0] for key in strata}
    missing_margins = {k for pairs in options.values() for k, _ in pairs} - {
        key[3] for key in strata
    }
    eligible_bands = retained.groupby("time_band", observed=True).size()
    missing_bands = {
        band for band in bands if eligible_bands.get(band, 0) >= FALLBACK_MIN_CONNECTIONS
    } - {key[1] for key in strata}
    if missing_hubs or missing_bands or missing_margins:
        raise ValueError(
            "Insufficient eligible segments for configured coverage: "
            f"hubs={sorted(missing_hubs)}, bands={sorted(missing_bands)}, "
            f"margins={sorted(missing_margins)}"
        )

    rng = Random(seed)
    keys = sorted(strata)
    rng.shuffle(keys)
    queues = {}
    for key in keys:
        rng.shuffle(strata[key])
        queues[key] = deque(strata[key])

    selected = [(key, queues[key].popleft()) for key in keys]
    n_borderline = sum(candidate[3] for _, candidate in selected)
    if n_borderline < _MIN_BORDERLINE:
        for key in keys:
            remaining = deque()
            for candidate in queues[key]:
                if candidate[3] and n_borderline < _MIN_BORDERLINE:
                    selected.append((key, candidate))
                    n_borderline += 1
                else:
                    remaining.append(candidate)
            queues[key] = remaining
            if n_borderline == _MIN_BORDERLINE:
                break
        if n_borderline < _MIN_BORDERLINE:
            raise ValueError(f"Need {_MIN_BORDERLINE} borderline questions, found {n_borderline}")

    target = max(120, config["evaluation"]["n_questions"])
    while len(selected) < target:
        before = len(selected)
        for key in keys:
            if queues[key]:
                selected.append((key, queues[key].popleft()))
            if len(selected) == target:
                break
        if len(selected) == before:
            raise ValueError(f"Need {target} eligible questions, found {before}")

    questions = []
    segments = {}
    counts = Counter()
    for index, (key, (field, route, n, borderline)) in enumerate(selected, start=1):
        hub, band, group, margin_key = key
        margin = margin_of[hub, margin_key]
        question_id = f"q{index:04d}"
        questions.append(
            Question.model_validate(
                {
                    "hub": hub,
                    "time_band": band,
                    "weekday_group": group,
                    "margin_min": margin,
                    field: route,
                    "question_id": question_id,
                },
                context={"study_config": config},
            )
        )
        segments[question_id] = {"n": n, "borderline": borderline}
        counts[key] += 1
    manifest = {
        "seed": seed,
        "n_questions": len(questions),
        "n_borderline": sum(segment["borderline"] for segment in segments.values()),
        "connection_counts": {
            "input": len(connections),
            "measured": len(measured),
            "retained": len(retained),  # measured rows in configured hubs and bands
        },
        "candidate_segments": {
            # Count each hub, band, weekday group and line or product before adding margins.
            "input": eligible + sum(excluded.values()),
            "eligible": eligible,
            "excluded": excluded,  # first failed eligibility check per segment
        },
        "strata_counts": [
            {"hub": hub, "time_band": band, "weekday_group": group, "margin_min": margin, "n": n}
            if rule == "fixed"
            else {
                "hub": hub,
                "time_band": band,
                "weekday_group": group,
                "buffer_min": margin,
                "margin_min": margin_of[hub, margin],
                "n": n,
            }  # fmt: skip
            for (hub, band, group, margin), n in sorted(counts.items())
        ],
        "segments": segments,
        "versions": {"numpy": np.__version__, "pandas": pd.__version__},
    }
    if arrival_counts is not None:
        manifest["arrival_counts"] = arrival_counts
    if rule == "official":
        manifest["transfer_rule"] = "official"
        manifest["margins_by_hub"] = {hub: dict(pairs) for hub, pairs in options.items()}
    return questions, manifest


def make_questions(connections: pd.DataFrame, config: dict, seed: int) -> list[Question]:
    """Return at least 120 seeded Questions from the UC-014 table and study config.

    Uses complete segments of at least 20 observations and transfer margins in minutes.
    Raises ValueError when coverage, the minimum set size or the borderline quota is infeasible.
    """
    questions, _ = _question_set(connections, config, seed)
    return questions


def write_questions(questions: list[Question], path: Path) -> None:
    """Write the supplied Questions in order as UTF-8 JSON Lines at path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes("".join(f"{question.model_dump_json()}\n" for question in questions).encode())


# ---------------------------------------------------------------------------- D-034 (UC-080)


def buffers_from_manifest(questions: list[Question], manifest: dict) -> list[float]:
    """Buffer above the official minimum of each official question, from the manifest of
    eval/questions_official.jsonl (`strata_counts`: hub, margin_min -> buffer_min). Needs no
    data; raises ValueError if a (hub, margin) has no or more than one buffer."""
    by_cell: dict[tuple[str, float], set[float]] = defaultdict(set)
    for row in manifest.get("strata_counts", []):
        by_cell[(row["hub"], float(row["margin_min"]))].add(float(row["buffer_min"]))
    out = []
    for q in questions:
        values = by_cell.get((q.hub, float(q.margin_min)), set())
        if len(values) != 1:
            raise ValueError(f"no unique buffer for {q.hub} at {q.margin_min:g} min: {values}")
        out.append(next(iter(values)))
    return out


def llm_questions(
    questions: list[Question],
    buffers: list[float],
    examples: list[Question],
    n: int,
    seed: int,
) -> tuple[list[Question], dict]:
    """The revised language-model question set (D-034, `make questions-llm`): `n` questions
    drawn from the official question set, stratified by (hub, buffer) with equal allocation
    (the remainder goes to the first strata in sorted order; a stratum with fewer questions
    gives all of them and its shortfall goes to the next), seeded with `seed`, plus the
    example questions unchanged. Returns (questions, manifest). Pure: no data needed."""
    if len(questions) != len(buffers):
        raise ValueError("one buffer per question is required")
    strata: dict[tuple[str, float], list[Question]] = defaultdict(list)
    for q, b in zip(questions, buffers, strict=True):
        strata[(q.hub, float(b))].append(q)
    keys = sorted(strata)
    quota = dict.fromkeys(keys, 0)
    remaining = min(n, len(questions))
    while remaining:
        open_keys = [k for k in keys if quota[k] < len(strata[k])]
        share, extra = divmod(remaining, len(open_keys))
        for i, k in enumerate(open_keys):
            take = min(share + (i < extra), len(strata[k]) - quota[k])
            quota[k] += take
            remaining -= take
    rng = Random(seed)
    chosen: list[Question] = []
    for k in keys:
        pool = sorted(strata[k], key=lambda q: q.question_id or "")
        chosen += sorted(rng.sample(pool, quota[k]), key=lambda q: q.question_id or "")
    ids = [q.question_id for q in chosen] + [q.question_id for q in examples]
    if None in ids or len(set(ids)) != len(ids):
        raise ValueError("question ids must be present and unique (sample + examples)")
    manifest = {
        "seed": seed,
        "n_requested": n,
        "n_sampled": len(chosen),
        "n_examples": len(examples),
        "n_questions": len(chosen) + len(examples),
        "examples": [q.question_id for q in examples],
        "strata": [
            {
                "hub": hub,
                "buffer_min": b,
                "n_available": len(strata[(hub, b)]),
                "n": quota[(hub, b)],
            }
            for hub, b in keys
        ],  # fmt: skip
    }
    return chosen + list(examples), manifest

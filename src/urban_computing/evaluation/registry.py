"""Experiment and invariant registry between the experiment modules and the runner.

An experiment module registers functions at import time:

    from urban_computing.evaluation.registry import Context, Result, experiment

    @experiment("H21")
    def h21(ctx: Context) -> Result:
        ...
        return Result(point=0.04, ci_low=0.04, ci_high=0.04)

The runner imports the modules listed in EXPERIMENT_MODULES and evaluates every hypothesis
of eval/hypotheses.yaml; it supplies I1–I3 itself and loads evaluation.invariants for I4
and I5.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

EXPERIMENT_MODULES = (
    "urban_computing.evaluation.invariants",  # I4, I5
    "urban_computing.evaluation.baseline",  # Pincay et al. configuration (table only)
    "urban_computing.evaluation.srq1",  # H1.2 masking
    "urban_computing.evaluation.srq1_evidence",  # H1.2 evidence check
    "urban_computing.evaluation.srq2",  # H2.1, H2.2 change rule
    "urban_computing.evaluation.srq2_checks",  # descriptive checks next to SRQ2 (tables only)
)


@dataclass
class Context:
    """Study configuration, sample flag, input/output paths and reproducibility seed.

    Resolve file inputs through `paths` and share loaded tables through `cache`.
    In sample mode, `raw_dir` and `ground_truth` point to the checked-in fixture.
    Derived data paths are temporary and isolated from the real-data run.
    """

    config: dict
    sample: bool  # True for `make eval-sample` (synthetic fixture)
    paths: dict[str, str]
    seed: int
    cache: dict[str, Any] = field(default_factory=dict)


@dataclass
class Result:
    """Fields match the expressions allowed in eval/hypotheses.yaml decision rules."""

    point: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    p: float | None = None
    value: float | None = None  # counts (e.g. H1b)
    details: dict[str, Any] = field(default_factory=dict)  # tables, examples, n


@dataclass
class InvariantResult:
    passed: bool
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class Table:
    """Non-hypothesis outputs (baseline, ablations) written to results/tables/<name>.csv."""

    name: str
    rows: list[dict[str, Any]]


EXPERIMENTS: dict[str, Callable[[Context], Result]] = {}
INVARIANTS: dict[str, Callable[[Context], InvariantResult]] = {}
TABLES: dict[str, Callable[[Context], Table]] = {}


def _register(store: dict, key: str) -> Callable:
    def deco(fn: Callable) -> Callable:
        if key in store and store[key] is not fn:
            raise ValueError(f"{key} registered twice ({store[key].__module__}, {fn.__module__})")
        store[key] = fn
        return fn

    return deco


def experiment(hypothesis_id: str) -> Callable:
    """Register a function computing one hypothesis (id as in eval/hypotheses.yaml)."""
    return _register(EXPERIMENTS, hypothesis_id)


def invariant(invariant_id: str) -> Callable:
    """Register a correctness gate I1..I6."""
    return _register(INVARIANTS, invariant_id)


def table(name: str) -> Callable:
    """Register a table producer (baseline, ablations, srq examples)."""
    return _register(TABLES, name)

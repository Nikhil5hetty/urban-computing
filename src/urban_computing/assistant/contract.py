"""Question/Answer contract (fields are the frozen INTERFACE; UC-030 adds validators,
`to_text()` and tests). Every component exchanges these objects.

Validation of `Question.hub` / `Question.time_band` uses `config/study.yaml`
(`connections.hubs`, `time_bands`). Pass another study config with
`Question.model_validate(data, context={"study_config": cfg})`.
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator, model_validator

STUDY_CONFIG = Path(__file__).resolve().parents[3] / "config" / "study.yaml"


@lru_cache(maxsize=1)
def _default_study_config() -> dict[str, Any]:
    import yaml

    return yaml.safe_load(STUDY_CONFIG.read_text(encoding="utf-8"))


def _study_config(info: ValidationInfo) -> dict[str, Any]:
    ctx = info.context or {}
    return ctx.get("study_config") or _default_study_config()


Decision = Literal["safe", "at_risk", "risky"]
WeekdayGroup = Literal["weekday", "monday", "friday", "weekend", "all"]


class Question(BaseModel):
    hub: str
    arr_line: str | None = None
    arr_product: str | None = None
    dep_line: str | None = None
    dep_product: str | None = None
    time_band: str
    weekday_group: WeekdayGroup = "weekday"
    margin_min: float = Field(description="passenger's planned transfer time, minutes")
    question_id: str | None = None

    @field_validator("margin_min")
    @classmethod
    def _margin_positive(cls, v: float) -> float:
        if not math.isfinite(v) or v <= 0:
            raise ValueError("margin_min must be a finite number of minutes > 0")
        return v

    @field_validator("hub")
    @classmethod
    def _known_hub(cls, v: str, info: ValidationInfo) -> str:
        hubs = (_study_config(info).get("connections") or {}).get("hubs") or []
        if v not in hubs:
            raise ValueError(f"hub {v!r} is not a study hub {hubs}")
        return v

    @field_validator("time_band")
    @classmethod
    def _known_time_band(cls, v: str, info: ValidationInfo) -> str:
        bands = list((_study_config(info).get("time_bands") or {}).keys())
        if v not in bands:
            raise ValueError(f"time_band {v!r} is not one of {bands}")
        return v

    @model_validator(mode="after")
    def _needs_arrival(self) -> Question:
        if not self.arr_line and not self.arr_product:
            raise ValueError("give arr_line or arr_product (the arriving train)")
        return self


class Evidence(BaseModel):
    """H1.2 evidence check of one extra explanation sentence (D-032 R2, UC-078): the
    confidence interval [lo, hi] of its fuzzy proportion (`interval` at `level`, clusters =
    train runs), the lowest truth v_low over it, the number of clusters and whether the
    zero-variation guard was used. The sentence is shown only if n_clusters >= 2 and
    v_low >= beta."""

    interval: str
    level: float
    lo: float
    hi: float
    v_low: float
    n_clusters: int
    zero_variation: bool = False


class Explanation(BaseModel):
    sentence: str
    quantifier: str
    summarizer: str
    restriction: str | None = None
    truth: float
    coverage: float | None = None
    quality: float | None = None
    n: int
    evidence: Evidence | None = None  # set by `assistant.explanation_rule: evidence` (UC-078)


class Provenance(BaseModel):
    period: str  # e.g. "2026-10-01..2026-10-28"
    config_hash: str
    git_sha: str | None = None
    fallback: bool = False  # True if the engine used arrivals instead of connections


class Answer(BaseModel):
    question: Question
    decision: Decision
    p_miss: float | None = None  # fuzzy proportion behind the decision (UC-031)
    explanations: list[Explanation] = Field(default_factory=list)
    crisp_decision: Decision | None = None
    crisp_sentences: list[str] = Field(default_factory=list)
    provenance: Provenance
    # Official transfer rule only (D-033, UC-076): the cell's official minimum transfer time
    # (minutes), the line pair it belongs to if a line / operator rule sets it ("S2 to S14"),
    # and whether the passenger's margin lies below it (the timetable does not offer this).
    below_official_minimum: bool = False
    official_min_transfer_min: float | None = None
    official_min_label: str | None = None
    # How the extra explanation sentences were chosen (UC-078): "qc" (Hudec quality, D-029;
    # the baseline) or "evidence" (the H1.2 evidence check, D-032 R2; the app).
    explanation_rule: Literal["qc", "evidence"] = "qc"

    def official_note(self) -> str | None:
        """Sentence for a margin below the official minimum, else None (D-033)."""
        if not self.below_official_minimum or self.official_min_transfer_min is None:
            return None
        rule = f" for {self.official_min_label}" if self.official_min_label else ""
        return (
            f"The timetable's minimum transfer time for this change at {self.question.hub}"
            f"{rule} is {self.official_min_transfer_min:g} min; this connection is not offered."
        )

    def to_text(self) -> str:
        """Citizen-facing paragraph (English) rendered only from this Answer's fields.

        Lines: the question and decision; "Why:" with each explanation sentence, its truth
        (2 decimals) and n; the crisp (official punctuality) view if present; a note when
        the engine fell back to arrivals; the official-minimum note (D-033); the data
        period. Adds no fact that is not a field; internal fields (p_miss, coverage,
        quality, hashes, ids) are not rendered.
        """
        q = self.question
        route = q.arr_line or q.arr_product
        dep = q.dep_line or q.dep_product
        if dep:
            route = f"{route} to {dep}"
        lines = [
            f"Your connection at {q.hub} from {route} in the {_words(q.time_band)} "
            f"{_WEEKDAY_TEXT[q.weekday_group]}, with {q.margin_min:g} minutes to change: "
            f"{_words(self.decision)}."
        ]
        if self.explanations:
            why = " ".join(
                f"{e.sentence} (truth {e.truth:.2f}, based on {e.n} observations)"
                for e in self.explanations
            )
            lines.append(f"Why: {why}")
        if self.crisp_decision is not None or self.crisp_sentences:
            crisp = " ".join(self.crisp_sentences)
            head = (
                f"Official punctuality view: {_words(self.crisp_decision)}."
                if self.crisp_decision is not None
                else "Official punctuality view:"
            )
            lines.append(f"{head} {crisp}".rstrip())
        if self.provenance.fallback:
            lines.append(
                "Note: this is based on arrival delays only, because too few matching "
                "connections were found."
            )
        if (note := self.official_note()) is not None:
            lines.append(f"Note: {note}")
        lines.append(f"Data period: {self.provenance.period}.")
        return "\n".join(lines)


_WEEKDAY_TEXT: dict[str, str] = {
    "weekday": "on weekdays",
    "monday": "on Mondays",
    "friday": "on Fridays",
    "weekend": "at weekends",
    "all": "on all days",
}


def _words(key: str) -> str:
    """Config/enum key -> plain words ("morning_peak" -> "morning peak")."""
    return key.replace("_", " ")

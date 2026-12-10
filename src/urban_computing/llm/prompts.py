"""Deterministic prompt templates for SRQ3 (UC-040)."""

from __future__ import annotations

import json

from urban_computing.assistant.contract import Answer, Question


def _prompt_evidence(evidence) -> str:
    """The evidence range as the Batch G prompts showed it: "holds over 95 % range 3–9 %",
    level and both bounds rounded to integer percent. Frozen, so the revised prompts stay
    byte-identical to the ones Batch G answered; the app's display format
    (`render.evidence_text`, one decimal below 1 %, UC-083) is not used here."""
    return (
        f"holds over {100 * evidence.level:.0f} % range "
        f"{100 * evidence.lo:.0f}–{100 * evidence.hi:.0f} %"
    )


STUDY_CONDITIONS = ("stats_only", "fuzzy_grounded")
CONDITIONS = (*STUDY_CONDITIONS, "query_tool")

_QUESTION = """\
You are writing for a passenger using Swiss public transport.
Question: How reliable is my transfer at {hub} from {route} with {margin:g} minutes to change?
Time band: {band}. Days: {days}.
"""
_DAYS = {
    "monday": "Mondays",
    "friday": "Fridays",
    "weekday": "weekdays",
    "weekend": "weekends",
    "all": "all days",
}
_STATS = "Segment statistics (delays in minutes, shares from 0 to 1):\n{stats}"
# D-034 (UC-080), revised prompts only: the official minimum transfer time of the change and
# the passenger's buffer above it. Taken from the Answer (official rule) or from the stats
# keys below, so the Batch C (preregistered) prompts, which have neither, are unchanged.
_OFFICIAL = (
    "Official minimum transfer time for this change at {hub}: {minimum:g} minutes "
    "(Swiss timetable 2026); your buffer above it: {buffer:g} minutes.\n"
)
_NOT_OFFERED = (
    "Official minimum transfer time for this change at {hub}: {minimum:g} minutes "
    "(Swiss timetable 2026); with {margin:g} minutes this connection is not offered.\n"
)
OFFICIAL_STATS_KEYS = ("official_min_transfer_min", "buffer_min")
_GROUNDED = "Assistant decision: {decision}.\nSupported explanations (truth from 0 to 1):"
_INSTRUCTIONS = """\
Write a citizen answer of at most three sentences.
Use only these quantifiers: few, about half, most.
Use only these outcome words: on time, slightly late, late, very late, missed, tight, comfortable.
Use only claims supported by the evidence and keep their scope.
If the evidence cannot support a claim in this vocabulary, leave it out.
Return one JSON object followed by the same citizen answer as plain text:
{"claims": [{"quantifier": "...", "summarizer": "...", "restriction": null}], "text": "..."}
Use null for the question's own segment, or name the narrower restriction in words.
Include one entry per quantified claim in the text. Use an empty claims list if there are none."""


def render_prompt(
    condition: str, question: Question, stats: dict | None = None, answer: Answer | None = None
) -> str:
    """Render one prompt using segment stats (minutes and shares) or a fuzzy Answer."""
    route = question.arr_line or question.arr_product
    departure = question.dep_line or question.dep_product
    if departure:
        route = f"{route} to {departure}"
    context = _QUESTION.format(
        hub=question.hub,
        route=route,
        margin=question.margin_min,
        band=question.time_band.replace("_", " "),
        days=_DAYS[question.weekday_group],
    )
    minimum = None
    if stats is not None and stats.get("official_min_transfer_min") is not None:
        minimum = float(stats["official_min_transfer_min"])
    elif answer is not None and answer.official_min_transfer_min is not None:
        minimum = float(answer.official_min_transfer_min)
    if minimum is not None:
        template = _NOT_OFFERED if question.margin_min < minimum else _OFFICIAL
        context += template.format(hub=question.hub, minimum=minimum, margin=question.margin_min,
                                   buffer=question.margin_min - minimum)  # fmt: skip
    if condition == "stats_only":
        if stats is None:
            raise ValueError("stats_only requires segment statistics")
        shown = {k: v for k, v in stats.items() if k not in OFFICIAL_STATS_KEYS}
        evidence = _STATS.format(stats=json.dumps(shown, sort_keys=True, allow_nan=False))
    elif condition == "fuzzy_grounded":
        if answer is None:
            raise ValueError("fuzzy_grounded requires an assistant Answer")
        if answer.question != question:
            raise ValueError("fuzzy_grounded Answer must match the question")
        lines = [_GROUNDED.format(decision=answer.decision.replace("_", " "))]
        lines.extend(
            f"- {e.sentence} (truth {e.truth}, n={e.n})"
            if e.evidence is None  # Batch C: Qc-selected sentences, no evidence range
            else f"- {e.sentence} (truth {e.truth}, n={e.n}, {_prompt_evidence(e.evidence)})"
            for e in answer.explanations
        )
        if answer.provenance.fallback:
            lines.append(
                "The assistant used arrival delays because too few matching connections "
                "were available."
            )
        evidence = "\n".join(lines)
    else:
        raise ValueError(f"Unsupported prompt condition: {condition!r}")
    return f"{context}{evidence}\n\n{_INSTRUCTIONS}"

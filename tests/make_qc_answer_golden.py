"""Write the golden `qc` answers for UC-078 (explanation rule `qc` must not change).

    uv run python -m tests.make_qc_answer_golden

Answers a fixed set of questions on deterministic factory data (enough rows for mined,
not small_n summaries) with the study config (`assistant.explanation_rule` qc, the default)
and stores, per question, the decision, p_miss, `to_text()` and every explanation field. The
golden was written on main at 9c8e07d, before any UC-078 edit;
tests/test_explanation_evidence.py compares fresh answers with it (floats with tolerance).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml

from tests import factories
from tests.factories import preregistered_period

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "regression" / "qc_answers_before_uc078.json"
EXPLANATION_FIELDS = ("sentence", "quantifier", "summarizer", "restriction", "truth",
                      "coverage", "quality", "n")  # fmt: skip


def tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(arrivals, connections) at Olten: two lines over two weekdays and two bands."""
    arrivals, connections = [], []
    pattern = [0.0, 0.5, 1.0, 2.0, 4.0, 0.0, 3.5, 7.0, 0.0, 1.5]
    for line, shift in (("IC1", 0.0), ("S3", 2.0)):
        for day in (factories.DEFAULT_DAY, factories.DEFAULT_DAY.replace(day=6)):
            for band, start in (("morning_peak", "06:00"), ("midday", "10:00")):
                delays = [d + shift for d in pattern * 3]
                arrivals.append(
                    factories.arrivals(
                        delays,
                        start=start,
                        every_min=5,
                        line=line,
                        time_band=band,
                        operating_day=day,
                    ).assign(  # fmt: skip
                        journey_id=lambda f, d=day, b=band, ln=line: [
                            f"{ln}-{d}-{b}-{i}" for i in range(len(f))
                        ]
                    )  # fmt: skip
                )
                connections.append(
                    factories.connections(
                        [4.0 - x for x in pattern * 3],
                        arr_line=line,
                        time_band=band,
                        operating_day=day,
                    )  # fmt: skip
                )
    return pd.concat(arrivals, ignore_index=True), pd.concat(connections, ignore_index=True)


def questions() -> list:
    q = factories.sample_question
    out = []
    for line in ("IC1", "S3"):
        for band in ("morning_peak", "midday"):
            for margin in (3.0, 5.0, 8.0):
                out.append(q(arr_line=line, dep_line=None, time_band=band, weekday_group="all",
                             margin_min=margin))  # fmt: skip
    out.append(q(arr_line="IC1", dep_line=None, time_band="morning_peak", weekday_group="monday"))
    return out


def answers(config: dict | None = None) -> list[dict]:
    """Golden fields of every answer (decision, p_miss, text, explanations)."""
    from urban_computing.assistant.engine import answer, pin_preregistered
    from urban_computing.fuzzy.vocabulary import load_vocabulary

    # the golden is the qc answer on the fixed 2-min rule (the defaults before D-034)
    config = config or pin_preregistered(
        preregistered_period(  # recorded on October (D-041)
            yaml.safe_load((ROOT / "config" / "study.yaml").read_text())
        )
    )
    vocab = load_vocabulary(ROOT / "config" / "vocabulary.yaml")
    arrivals, connections = tables()
    out = []
    for q in questions():
        ans = answer(q, connections, arrivals, vocab, config)
        out.append(
            {
                "question": q.model_dump(),
                "decision": ans.decision,
                "crisp_decision": ans.crisp_decision,
                "p_miss": ans.p_miss,
                "fallback": ans.provenance.fallback,
                "text": ans.to_text(),
                "explanations": [
                    {k: getattr(e, k) for k in EXPLANATION_FIELDS} for e in ans.explanations
                ],
            }
        )
    return out


def main() -> None:
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN.write_text(json.dumps(answers(), indent=1, ensure_ascii=False) + "\n", "utf-8")
    print(f"Wrote {GOLDEN} ({GOLDEN.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

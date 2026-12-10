#!/usr/bin/env python3
"""The app's answers to the paper's example questions (UC-079), read-only.

    make example-answers                    # real data -> results/tables/example_answers.json
    python3 scripts/example_answers.py --sample --out /tmp/x.json   # synthetic fixture

The questions are defined once in eval/examples.jsonl (`example_main`: Bern, IR35, evening
peak, all days, 7 min = official minimum 6 + 1-min buffer; `example_flag`: the same with
4 min, below the official minimum). Each is answered exactly as the app answers it: the
tables of `app.data.load` and the config of `app.data.app_config` (official transfer rule,
`evidence` explanation rule). The script prints the badge, the official-view verdict, the
official minimum and the "not offered" flag, the fallback, and every explanation sentence
with its truth, n and evidence range, and writes the same as JSON to `--out`.

The JSON carries `"sample"` and `results_fingerprint` (git_sha, config_hash and timestamp from
the `meta` of the results.json it belongs to). In a real build `scripts/export_paper_numbers.py`
refuses a sample file or one whose fingerprint differs from the results, so run this after
`make eval` on the same results. Real mode refuses to run without real results. Nothing but
`--out` is written; the data are only read.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXAMPLES = ROOT / "eval" / "examples.jsonl"
RESULTS = ROOT / "results" / "results.json"
OUT = ROOT / "results" / "tables" / "example_answers.json"
MANIFEST = ROOT / "data" / "MANIFEST.json"
FINGERPRINT_KEYS = ("git_sha", "config_hash", "timestamp")


def results_fingerprint(results_path: Path) -> dict[str, Any] | None:
    """git_sha, config_hash, timestamp and sample of results.json's meta; None if missing."""
    if not results_path.exists():
        return None
    meta = json.loads(results_path.read_text(encoding="utf-8")).get("meta") or {}
    return {**{k: meta.get(k) for k in FINGERPRINT_KEYS}, "sample": bool(meta.get("sample"))}


def _sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def load_examples(path: Path = EXAMPLES, config: dict | None = None) -> list:
    """The example questions (Question objects, in file order)."""
    from urban_computing.assistant.contract import Question

    context = {"study_config": config} if config else None
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Question.model_validate_json(x, context=context) for x in lines if x.strip()]


def describe(ans) -> dict[str, Any]:
    """JSON-ready description of one Answer: what the app's views show."""
    from urban_computing.assistant.render import DECISION_LABEL, answer_view_model

    vm = answer_view_model(ans)
    explanations = []
    for e, view in zip(ans.explanations, vm["explanations"], strict=True):
        ev = e.evidence
        explanations.append({
            "sentence": e.sentence,
            "quantifier": e.quantifier,
            "restriction": e.restriction,
            "truth": e.truth,
            "n": e.n,
            "coverage": e.coverage,
            "evidence": None if ev is None else ev.model_dump(),
            "evidence_text": view["evidence_text"],
        })  # fmt: skip
    return {
        "question_id": ans.question.question_id,
        "question": ans.question.model_dump(mode="json"),
        "decision": ans.decision,
        "decision_label": DECISION_LABEL[ans.decision],
        "p_miss": ans.p_miss,
        "official_decision": ans.crisp_decision,
        "official_label": (vm["official"] or {}).get("label"),
        "official_sentences": list(ans.crisp_sentences),
        "official_min_transfer_min": ans.official_min_transfer_min,
        "official_min_label": ans.official_min_label,
        "below_official_minimum": ans.below_official_minimum,
        "official_note": vm["official_note"],
        "fallback": bool(ans.provenance.fallback),
        "explanation_rule": ans.explanation_rule,
        "evidence_note": vm["evidence_note"],
        "explanations": explanations,
    }


def build(
    sample: bool,
    examples: Path = EXAMPLES,
    results_path: Path = RESULTS,
    manifest: Path = MANIFEST,
) -> dict[str, Any]:
    """Answer every example question as the app does. Raises RuntimeError in real mode when
    results.json is missing or a sample (the fingerprint would not match a real build)."""
    from app.data import app_config, load
    from urban_computing.assistant.engine import NoDataError, answer

    fingerprint = results_fingerprint(results_path)
    if not sample and (fingerprint is None or fingerprint["sample"]):
        raise RuntimeError(
            f"real mode needs the real results this file belongs to ({results_path}); "
            "run `make eval` first"
        )
    data = load(sample=sample)
    connections, config = app_config(data)
    answers = []
    for q in load_examples(examples, config):
        try:
            answers.append(describe(answer(q, connections, data.arrivals, data.vocab, config)))
        except NoDataError as err:
            answers.append({"question_id": q.question_id, "error": str(err)})
    return {
        "sample": sample,
        "results_fingerprint": None
        if fingerprint is None
        else {k: fingerprint[k] for k in FINGERPRINT_KEYS},  # fmt: skip
        "data_manifest_sha256": None if sample else _sha256(manifest),
        "transfer_rule": config["connections"].get("transfer_rule", "fixed"),
        "official_problem": data.official_problem,
        "answers": answers,
    }


def _print(report: dict[str, Any]) -> None:
    print(f"sample: {report['sample']}  transfer_rule: {report['transfer_rule']}")
    if report["official_problem"]:
        print(f"WARNING: {report['official_problem']}")
    for a in report["answers"]:
        print(f"\n== {a['question_id']}")
        if "error" in a:
            print(f"  error: {a['error']}")
            continue
        q = a["question"]
        print(f"  {q['hub']} {q['arr_line']} {q['time_band']} {q['weekday_group']} "
              f"{q['margin_min']:g} min")  # fmt: skip
        print(f"  badge: {a['decision_label']} (p_miss {a['p_miss']})")
        print(f"  official view: {a['official_label']}")
        print(f"  official minimum: {a['official_min_transfer_min']} ({a['official_min_label']})"
              f"; below minimum (not offered): {a['below_official_minimum']}")  # fmt: skip
        if a["official_note"]:
            print(f"  note: {a['official_note']}")
        print(f"  fallback: {a['fallback']}  explanation rule: {a['explanation_rule']}")
        for e in a["explanations"]:
            ev = e["evidence"]
            extra = "" if ev is None else (
                f"; {e['evidence_text']} (lo {ev['lo']:.4f}, hi {ev['hi']:.4f}, "
                f"v_low {ev['v_low']:.3f}, G {ev['n_clusters']})")  # fmt: skip
            print(f"  - {e['sentence']} [truth {e['truth']:.3f}, n {e['n']}{extra}]")
        for s in a["official_sentences"]:
            print(f"  official: {s}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--sample", action="store_true", help="synthetic fixture instead of data/")
    ap.add_argument("--examples", type=Path, default=EXAMPLES)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    try:
        report = build(args.sample, args.examples, args.results)
    except RuntimeError as err:
        print(f"not written: {err}", file=sys.stderr)
        return 2
    _print(report)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

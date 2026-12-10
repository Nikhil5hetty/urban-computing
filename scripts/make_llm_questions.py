#!/usr/bin/env python3
"""Build the revised language-model question set (D-034, UC-080), without any data.

    make questions-llm      # eval/questions_llm_revised.jsonl + _manifest.json

`llm.n_questions` questions drawn with the study seed from eval/questions_official.jsonl,
stratified by hub and buffer above the official minimum (the buffer of each question comes
from eval/questions_official_manifest.json), plus the example questions of
eval/examples.jsonl unchanged. Deterministic: the same inputs give the same bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from urban_computing.assistant.contract import Question
from urban_computing.evaluation.questions import (
    buffers_from_manifest,
    llm_questions,
    write_questions,
)


def _read(path: Path, config: dict) -> list[Question]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Question.model_validate_json(x, context={"study_config": config}) for x in lines
            if x.strip()]  # fmt: skip


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/study.yaml"))
    parser.add_argument("--official", type=Path, default=Path("eval/questions_official.jsonl"))
    parser.add_argument("--manifest", type=Path,
                        default=Path("eval/questions_official_manifest.json"))  # fmt: skip
    parser.add_argument("--examples", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    evaluation = config["evaluation"]
    examples_path = args.examples or Path(evaluation.get("examples_file", "eval/examples.jsonl"))
    output = args.output or Path(
        evaluation.get("questions_llm_file", "eval/questions_llm_revised.jsonl")
    )
    official = _read(args.official, config)
    buffers = buffers_from_manifest(official, json.loads(args.manifest.read_text("utf-8")))
    questions, manifest = llm_questions(
        official, buffers, _read(examples_path, config), int(config["llm"]["n_questions"]),
        int(config["study"]["seed"]),
    )  # fmt: skip
    manifest["sources"] = {
        str(args.official): _sha256(args.official),
        str(args.manifest): _sha256(args.manifest),
        str(examples_path): _sha256(examples_path),
    }
    write_questions(questions, output)
    manifest_path = output.with_name(f"{output.stem}_manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")  # fmt: skip
    print(f"Wrote {len(questions)} questions to {output} and {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
